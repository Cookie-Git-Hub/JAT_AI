from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from .config import settings
from .normalize import detect_level, detect_work_mode, parse_salary
from .skills_taxonomy import SKILL_CATEGORY, extract_skills

LEVEL_ORDER = ["intern", "junior", "mid", "senior", "lead", "unspecified"]


# Extraction
def structure_postings(postings: list[dict]) -> tuple[pd.DataFrame, dict]:
    """Turn raw postings into a clean DataFrame plus a data-quality report."""
    rows = []
    for p in postings:
        salary = parse_salary(p.get("salary_text"), contract_hint=p.get("contract", "") + " " + p.get("description", ""))
        text = f"{p.get('title', '')}\n{p.get('description', '')}"
        rows.append(
            {
                "id": p["id"],
                "title": p["title"],
                "company": p["company"],
                "location": p["location"],
                "level": p.get("level") or detect_level(p["title"], p.get("description", "")),
                "work_mode": p.get("work_mode") or detect_work_mode(p.get("location", ""), p.get("description", "")),
                "contract": salary.contract,
                "net_gross": salary.net_gross,
                "salary_text": p.get("salary_text", ""),
                "salary_parsed": salary.parsed,
                "salary_min_pln": salary.min_pln,
                "salary_max_pln": salary.max_pln,
                "salary_mid_pln": salary.mid_pln,
                "salary_period_original": salary.period,
                "salary_note": salary.note,
                "skills": extract_skills(text),
                "source": p.get("source", ""),
                "url": p.get("url", ""),
            }
        )
    df = pd.DataFrame(rows)
    if df.empty:
        return df, {"n_postings": 0}

    df["level"] = df["level"].str.lower().where(df["level"].str.lower().isin(LEVEL_ORDER), "unspecified")
    has_text = df["salary_text"].str.strip() != ""
    unparsed = df[has_text & ~df["salary_parsed"]]
    no_skills = df[df["skills"].str.len() == 0]
    report = {
        "n_postings": int(len(df)),
        "salary_present": int(has_text.sum()),
        "salary_parsed": int(df["salary_parsed"].sum()),
        "salary_unparsed_examples": unparsed["salary_text"].head(5).tolist(),
        "salary_inferred_period": int((df["salary_note"].str.startswith("period inferred")).sum()),
        "contract_unknown": int((df["contract"] == "unknown").sum()),
        "level_unspecified": int((df["level"] == "unspecified").sum()),
        "postings_without_skills": int(len(no_skills)),
        "postings_without_skills_titles": no_skills["title"].head(5).tolist(),
        "avg_skills_per_posting": round(float(df["skills"].str.len().mean()), 2),
        "sample": df[["title", "level", "contract", "salary_min_pln", "salary_max_pln", "skills"]]
        .head(3)
        .to_dict(orient="records"),
    }
    return df, report


def save_clean(df: pd.DataFrame, path: Path) -> None:
    out = df.copy()
    out["skills"] = out["skills"].apply(lambda s: "|".join(s))
    out.to_csv(path, index=False)


def load_clean(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, keep_default_na=True)
    df["skills"] = df["skills"].fillna("").apply(lambda s: [x for x in str(s).split("|") if x])
    for col in ("company", "location", "salary_text", "salary_note"):
        df[col] = df[col].fillna("")
    return df


# Statistics
def _pct(part: int, whole: int) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def _salary_block(sub: pd.DataFrame) -> dict:
    s = sub.dropna(subset=["salary_mid_pln"])
    n = int(len(s))
    if n < settings.min_group_size:
        return {"n": n, "status": "insufficient data"}
    return {
        "n": n,
        "median_min_pln": round(float(s["salary_min_pln"].median()), -2),
        "median_max_pln": round(float(s["salary_max_pln"].median()), -2),
        "median_mid_pln": round(float(s["salary_mid_pln"].median()), -2),
        "p25_mid_pln": round(float(s["salary_mid_pln"].quantile(0.25)), -2),
        "p75_mid_pln": round(float(s["salary_mid_pln"].quantile(0.75)), -2),
    }


def _top_skills(sub: pd.DataFrame, n: int) -> list[dict]:
    counts = Counter(skill for skills in sub["skills"] for skill in skills)
    total = len(sub)
    return [
        {"skill": k, "category": SKILL_CATEGORY.get(k, "other"), "postings": v, "share_pct": _pct(v, total)}
        for k, v in counts.most_common(n)
    ]


def compute_stats(df: pd.DataFrame, focus_level: str = "", meta: dict | None = None) -> dict:
    n = int(len(df))
    if n == 0:
        return {"n_postings": 0, "warning": "No postings matched the query."}

    stats: dict = {
        "query": meta or {},
        "n_postings": n,
        "n_companies": int(df["company"].replace("", pd.NA).nunique()),
        "salary_disclosed_pct": _pct(int(df["salary_mid_pln"].notna().sum()), n),
        "salary_note": "Monthly PLN. B2B amounts are net (+VAT); UoP amounts are usually gross. "
        "Do not compare them as if they were the same.",
        "levels": {lvl: int(c) for lvl, c in df["level"].value_counts().reindex(LEVEL_ORDER).dropna().items()},
        "work_mode_pct": {k: _pct(int(v), n) for k, v in df["work_mode"].value_counts().items()},
        "contract_pct": {k: _pct(int(v), n) for k, v in df["contract"].value_counts().items()},
        "top_skills": _top_skills(df, settings.top_n_skills),
        "english_required_pct": _pct(int(df["skills"].apply(lambda s: "English" in s).sum()), n),
        "top_companies": [
            {"company": c, "postings": int(v)}
            for c, v in df["company"].replace("", pd.NA).dropna().value_counts().head(5).items()
        ],
        "salary_by_contract": {c: _salary_block(df[df["contract"] == c]) for c in ("B2B", "UoP", "UZ")},
        "salary_by_level_and_contract": {
            lvl: {c: _salary_block(df[(df["level"] == lvl) & (df["contract"] == c)]) for c in ("B2B", "UoP")}
            for lvl in LEVEL_ORDER
            if (df["level"] == lvl).any()
        },
        "top_skills_by_level": {
            lvl: [s["skill"] for s in _top_skills(df[df["level"] == lvl], 5)]
            for lvl in LEVEL_ORDER
            if (df["level"] == lvl).sum() >= settings.min_group_size
        },
    }

    focus = focus_level.lower().strip()
    if focus and focus not in {"any", "all"}:
        sub = df[df["level"] == focus]
        stats["focus_level"] = {
            "level": focus,
            "n_postings": int(len(sub)),
            "top_skills": _top_skills(sub, settings.top_n_skills) if len(sub) else [],
            "salary_by_contract": {c: _salary_block(sub[sub["contract"] == c]) for c in ("B2B", "UoP")},
            "work_mode_pct": {k: _pct(int(v), len(sub)) for k, v in sub["work_mode"].value_counts().items()},
        }
    return stats


# Skill gap (CV vs market)
def skill_gap(cv_text: str, stats: dict) -> dict:
    cv_skills = set(extract_skills(cv_text))
    market = stats.get("focus_level", {}).get("top_skills") or stats.get("top_skills", [])
    have = [s for s in market if s["skill"] in cv_skills]
    missing = [s for s in market if s["skill"] not in cv_skills]
    total_weight = sum(s["share_pct"] for s in market) or 1
    return {
        "cv_skills_detected": sorted(cv_skills),
        "market_skills_covered": [s["skill"] for s in have],
        "missing_skills_by_demand": [{"skill": s["skill"], "share_pct": s["share_pct"]} for s in missing],
        "demand_weighted_coverage_pct": round(100 * sum(s["share_pct"] for s in have) / total_weight, 1),
        "cv_skills_not_in_top_list": sorted(cv_skills - {s["skill"] for s in market}),
    }


# Charts
ACCENT = "#2563eb"
SECOND = "#f59e0b"
INK = "#1f2937"
MUTED = "#6b7280"


def _style(ax, title: str) -> None:
    ax.set_title(title, loc="left", fontsize=13, color=INK, fontweight="bold", pad=12)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.spines["left"].set_color("#d1d5db")
    ax.spines["bottom"].set_color("#d1d5db")
    ax.tick_params(colors=MUTED, labelsize=10)


def make_charts(df: pd.DataFrame, stats: dict, out_dir: Path) -> list[str]:
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[str] = []

    # 1. Top skills (horizontal bar, share of postings)
    top = stats.get("top_skills", [])[:12]
    if top:
        fig, ax = plt.subplots(figsize=(8, 5))
        names = [s["skill"] for s in top][::-1]
        vals = [s["share_pct"] for s in top][::-1]
        bars = ax.barh(names, vals, color=ACCENT, height=0.65)
        ax.bar_label(bars, labels=[f"{v:.0f}%" for v in vals], padding=4, color=INK, fontsize=9)
        ax.set_xlabel("% of postings mentioning the skill", color=MUTED)
        ax.set_xlim(0, max(vals) * 1.15)
        _style(ax, f"Most requested skills (n = {stats['n_postings']} postings)")
        fig.tight_layout()
        p = out_dir / "top_skills.png"
        fig.savefig(p, dpi=150)
        plt.close(fig)
        paths.append(str(p))

    # 2. Median monthly salary by level, B2B vs UoP (grouped bars, only n >= min)
    by_level = stats.get("salary_by_level_and_contract", {})
    levels = [
        l for l in LEVEL_ORDER
        if l in by_level and any(by_level[l][c].get("median_mid_pln") for c in ("B2B", "UoP"))
    ]
    series = {c: [by_level[l][c].get("median_mid_pln") for l in levels] for c in ("B2B", "UoP")}
    if any(v for vals in series.values() for v in vals if v):
        fig, ax = plt.subplots(figsize=(8, 4.8))
        width = 0.38
        xs = range(len(levels))
        for i, (contract, color) in enumerate((("B2B", ACCENT), ("UoP", SECOND))):
            vals = [v or 0 for v in series[contract]]
            pos = [x + (i - 0.5) * width for x in xs]
            bars = ax.bar(pos, vals, width=width, color=color, label=f"{contract} ({'net' if contract == 'B2B' else 'gross'})")
            ax.bar_label(
                bars,
                labels=[f"{v / 1000:.1f}k" if v else "n<%d" % settings.min_group_size for v in vals],
                padding=3,
                fontsize=8,
                color=INK,
            )
        ax.set_xticks(list(xs), [l.capitalize() for l in levels])
        ax.set_ylabel("Median monthly PLN (midpoint of range)", color=MUTED)
        ax.legend(frameon=False, fontsize=9)
        _style(ax, "Median salary by level and contract type")
        fig.tight_layout()
        p = out_dir / "salary_by_level.png"
        fig.savefig(p, dpi=150)
        plt.close(fig)
        paths.append(str(p))

    # 3. Work mode split
    wm = stats.get("work_mode_pct", {})
    if wm:
        order = [k for k in ("remote", "hybrid", "office", "unspecified") if k in wm]
        fig, ax = plt.subplots(figsize=(8, 2.4))
        left = 0.0
        colors = {"remote": ACCENT, "hybrid": "#60a5fa", "office": SECOND, "unspecified": "#d1d5db"}
        for k in order:
            ax.barh([0], [wm[k]], left=left, color=colors[k], height=0.5)
            if wm[k] >= 6:
                ax.text(left + wm[k] / 2, 0, f"{k}\n{wm[k]:.0f}%", ha="center", va="center", fontsize=9,
                        color="white" if k in ("remote", "office") else INK)
            left += wm[k]
        ax.set_xlim(0, 100)
        ax.set_yticks([])
        ax.set_xlabel("% of postings", color=MUTED)
        _style(ax, "Work mode")
        fig.tight_layout()
        p = out_dir / "work_mode.png"
        fig.savefig(p, dpi=150)
        plt.close(fig)
        paths.append(str(p))

    return paths


def compact_json(data: dict) -> str:
    """JSON for LLM context: no indentation, no NaN."""
    return json.dumps(data, ensure_ascii=False, default=str, separators=(",", ":")).replace("NaN", "null")

