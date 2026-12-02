from __future__ import annotations

import csv
import re
from pathlib import Path

from .config import settings

FIELDS = (
    "id", "title", "company", "location", "level", "work_mode", "contract",
    "salary_text", "description", "posted_at", "url", "source",
)


def _blank(posting: dict) -> dict:
    return {f: str(posting.get(f, "") or "") for f in FIELDS}


# Synthetic CSV (scripts/generate_sample_data.py)
def load_csv(path: Path | str) -> list[dict]:
    path = Path(path)
    with path.open(encoding="utf-8") as fh:
        rows = [_blank(r) for r in csv.DictReader(fh)]
    for r in rows:
        r["source"] = r["source"] or path.name
    return rows


_LEVEL_WORDS = {"intern": "intern", "junior": "junior", "mid": "mid", "regular": "mid", "senior": "senior", "lead": "lead"}


def _first_level(text: str) -> str:
    """'Junior / Mid' -> 'junior'"""
    for word in re.findall(r"[a-z]+", text.lower()):
        if word in _LEVEL_WORDS:
            return _LEVEL_WORDS[word]
    return ""


def _first_work_mode(text: str) -> str:
    """'remote (negotiable: hybrid)' -> 'remote'"""
    m = re.match(r"\s*(remote|hybrid|office)", text.lower())
    return m.group(1) if m else ""


def load_manual_md(path: Path | str) -> list[dict]:
    """Only Requirements + Nice to have become the description (same rules as the answer key).
    For postings that offer both contracts, the B2B salary is used as the salary text."""
    text = Path(path).read_text(encoding="utf-8")
    blocks = re.split(r"^=== POSTING (\d+) ===\s*$", text, flags=re.MULTILINE)
    postings = []
    for number, body in zip(blocks[1::2], blocks[2::2]):
        head, _, rest = body.partition("Requirements:")
        requirements, _, nice = rest.partition("Nice to have:")
        fields: dict[str, str] = {}
        for line in head.splitlines():
            key, sep, value = line.partition(":")
            if sep:
                fields[key.strip().lower()] = value.strip()

        def val(key: str) -> str:
            v = fields.get(key, "")
            return "" if v in {"-", "not collected", "not specified"} else v

        nice_clean = "\n".join(l for l in nice.strip().splitlines() if l.strip() not in {"-", ""})
        postings.append(
            _blank(
                {
                    "id": f"manual-{number}",
                    "title": val("title"),
                    "company": val("company"),
                    "location": val("city"),
                    "level": _first_level(val("level")),
                    "work_mode": _first_work_mode(val("work mode")),
                    "contract": val("contract"),
                    "salary_text": val("salary (b2b)") or val("salary (uop)"),
                    "description": f"Requirements:\n{requirements.strip()}\n\nNice to have:\n{nice_clean}",
                    "posted_at": val("collected"),
                    "url": val("url"),
                    "source": val("source") or "manual",
                }
            )
        )
    return postings


# Filtering
def matches_role(posting: dict, role: str) -> bool:
    """'Data Analyst, Analityk danych' -> any alias whose words all appear in the title."""
    title = posting["title"].lower()
    for alias in (a.strip().lower() for a in role.split(",") if a.strip()):
        tokens = re.findall(r"\w+", alias)
        if tokens and all(re.search(rf"\b{re.escape(t)}", title) for t in tokens):
            return True
    return False


def matches_location(posting: dict, location: str) -> bool:
    if not location or location.lower() in {"any", "poland", "polska", "all"}:
        return True
    wanted = [l.strip().lower() for l in location.split(",") if l.strip()]
    haystack = f"{posting['location']} {posting['work_mode']}".lower()
    return any(w in haystack for w in wanted)


def deduplicate(postings: list[dict]) -> list[dict]:
    seen: set[tuple[str, str, str]] = set()
    unique = []
    for p in postings:
        key = (p["title"].lower().strip(), p["company"].lower().strip(), p["location"].lower().strip())
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def collect(role: str, location: str = "any", source: str = "synthetic") -> tuple[list[dict], dict]:
    """source = 'manual' or 'synthetic'"""
    source = source.strip().lower()
    if source == "manual":
        raw = load_manual_md(settings.manual_dataset)
        by_role = raw  # curated by hand, no title filter
        dataset = settings.manual_dataset.name
    elif source == "synthetic":
        raw = load_csv(settings.synthetic_dataset)
        by_role = [p for p in raw if matches_role(p, role)]
        dataset = settings.synthetic_dataset.name
    else:
        raise ValueError(f"Unknown data source '{source}'. Use 'manual' or 'synthetic'.")

    by_location = [p for p in by_role if matches_location(p, location)]
    unique = deduplicate(by_location)
    meta = {
        "source": source,
        "dataset": dataset,
        "role_query": role,
        "location_query": location or "any",
        "total_loaded": len(raw),
        "after_role_filter": len(by_role),
        "after_location_filter": len(by_location),
        "duplicates_removed": len(by_location) - len(unique),
        "collected": len(unique),
    }
    return unique, meta
