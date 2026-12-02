from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from job_market.skills_taxonomy import extract_skills
from job_market.sources import load_manual_md

COLUMNS = ["SQL", "Excel", "Power BI", "Python", "Tableau", "English", "B2B", "UoP", "Salary given"]
SKILL_COLUMNS = COLUMNS[:6]


def read_table(path: Path) -> tuple[dict[int, dict[str, int]], dict[str, int]]:
    """Markdown table -> ({posting: {column: 0/1}}, {column: Total row value})."""
    rows: dict[int, dict[str, int]] = {}
    total: dict[str, int] = {}
    header: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("## ") and rows:
            break  # only the first table (the answer key file has more tables below)
        if not line.startswith("|"):
            continue
        cells = [c.strip().strip("*") for c in line.strip().strip("|").split("|")]
        if cells[0] == "#":
            header = cells[1:]
        elif header and cells[0].isdigit():
            rows[int(cells[0])] = {h: int(v) for h, v in zip(header, cells[1:]) if h in COLUMNS}
        elif header and cells[0].lower() == "total":
            total = {h: int(v) for h, v in zip(header, cells[1:]) if h in COLUMNS}
    return rows, total


def count_with_code(postings: list[dict]) -> dict[int, dict[str, int]]:
    out = {}
    for p in postings:
        skills = set(extract_skills(p["description"]))
        contract = p["contract"].lower()
        row = {c: int(c in skills) for c in SKILL_COLUMNS}
        row["B2B"] = int("b2b" in contract)
        row["UoP"] = int(bool(re.search(r"\buop\b", contract)))
        row["Salary given"] = int(bool(p["salary_text"]))
        out[int(p["id"].split("-")[-1])] = row
    return out


def score(pred: dict, total: dict, key: dict) -> dict:
    mismatches = [
        f"#{n} {c}: expected {key[n][c]}, got {pred.get(n, {}).get(c)}"
        for n in key for c in COLUMNS if pred.get(n, {}).get(c) != key[n][c]
    ]
    sums = {c: sum(r[c] for r in pred.values()) for c in COLUMNS}
    sum_errors = [f"{c}: wrote {total[c]}, rows sum to {sums[c]}" for c in COLUMNS if c in total and total[c] != sums[c]]
    cells = len(key) * len(COLUMNS)
    return {"correct": cells - len(mismatches), "cells": cells, "mismatches": mismatches, "sum_errors": sum_errors}


def main() -> None:
    key, _ = read_table(ROOT / "data" / "answer_key.md")
    results = {"Code (Python)": score(count_with_code(load_manual_md(ROOT / "data" / "postings_manual.md")), {}, key)}
    for path in sorted((ROOT / "output" / "stage1_5").glob("run*_agent1_output.md")):
        rows, total = read_table(path)
        results[f"Agent {path.name.split('_')[0]}"] = score(rows, total, key)

    lines = ["# Counting accuracy: agent vs code", "",
             "| Method | Correct cells | Wrong cells | Errors in Total row |", "|---|---|---|---|"]
    for name, r in results.items():
        total_info = "–" if name.startswith("Code") else str(len(r["sum_errors"]))
        lines.append(f"| {name} | {r['correct']}/{r['cells']} | {len(r['mismatches'])} | {total_info} |")
    for name, r in results.items():
        details = r["mismatches"] + r["sum_errors"]
        if details:
            lines += ["", f"**{name}**"] + [f"- {d}" for d in details]
    report = "\n".join(lines) + "\n"

    out = ROOT / "output" / "experiments"
    out.mkdir(parents=True, exist_ok=True)
    (out / "counting_accuracy.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
