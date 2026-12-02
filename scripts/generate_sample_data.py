from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

ROLES = {
    "Data Analyst": {
        "core": ["SQL", "Excel", "Power BI"],
        "optional": ["Python", "Tableau", "Looker", "statistics", "pandas", "DAX", "A/B testing", "BigQuery", "VBA", "Jira", "R"],
        "base": 9000,
    },
    "Data Scientist": {
        "core": ["Python", "SQL", "machine learning"],
        "optional": ["scikit-learn", "pandas", "PyTorch", "TensorFlow", "statistics", "NLP", "LLM", "AWS", "Docker", "Spark", "A/B testing", "Git", "R"],
        "base": 12500,
    },
    "Data Engineer": {
        "core": ["Python", "SQL", "ETL"],
        "optional": ["Spark", "Airflow", "dbt", "Kafka", "Snowflake", "Databricks", "AWS", "Azure", "GCP", "Docker", "Kubernetes", "Scala", "Git", "CI/CD"],
        "base": 13500,
    },
    "BI Developer": {
        "core": ["SQL", "Power BI"],
        "optional": ["DAX", "Tableau", "ETL", "Azure", "Excel", "Snowflake", "Python", "Jira"],
        "base": 10500,
    },
    "Machine Learning Engineer": {
        "core": ["Python", "machine learning", "Docker"],
        "optional": ["PyTorch", "TensorFlow", "Kubernetes", "AWS", "GCP", "LLM", "NLP", "FastAPI", "CI/CD", "Linux", "Git"],
        "base": 15000,
    },
}
POLISH_TITLES = {"Data Analyst": "Analityk danych", "BI Developer": "Specjalista BI"}

LEVELS = [("intern", 0.05, 0.45), ("junior", 0.30, 0.65), ("mid", 0.35, 1.0), ("senior", 0.24, 1.45), ("lead", 0.06, 1.75)]
CITIES = ["Warszawa", "Kraków", "Wrocław", "Gdańsk", "Poznań", "Łódź", "Katowice"]
COMPANIES = [
    "Nordlicht Analytics", "Vistula Data Labs", "Baltic Retail Group", "PixelBank", "Orbit Logistics",
    "Mazovia Insurance", "GreenGrid Energy", "Kraków Software House", "MedTrack", "Sigma Consulting",
    "Amber Fintech", "Polar Commerce", "Tatra Telecom", "Odra Mobility", "Wawel Games",
]
LEVEL_WORDS = {"intern": "Intern", "junior": "Junior", "mid": "Regular", "senior": "Senior", "lead": "Lead"}


def salary_text(rng: random.Random, monthly: int, contract: str) -> str:
    low = round(monthly * rng.uniform(0.85, 0.95), -2)
    high = round(monthly * rng.uniform(1.1, 1.3), -2)
    fmt = rng.random()
    if contract == "B2B":
        if fmt < 0.25:
            h_low, h_high = round(low / 168), round(high / 168)
            return f"{h_low}-{h_high} PLN/h B2B"
        if fmt < 0.35:
            return f"{low / 4.3:,.0f} - {high / 4.3:,.0f} EUR / month (B2B)".replace(",", " ")
        if fmt < 0.5:
            return f"{low / 1000:g}k-{high / 1000:g}k PLN netto + VAT"
        return f"{low:,.0f} - {high:,.0f} PLN netto (+VAT) / mies.".replace(",", " ")
    if contract == "UoP":
        if fmt < 0.2:
            return f"od {low:,.0f} zł brutto".replace(",", " ")
        if fmt < 0.3:
            return f"{low * 12:,.0f} - {high * 12:,.0f} PLN brutto rocznie".replace(",", " ")
        return f"{low:.0f}–{high:.0f} zł brutto / mies."
    return f"{round(low / 168)} - {round(high / 168)} zł/godz. brutto"


def description(rng: random.Random, role: str, skills: list[str], level: str, mode: str, contract: str) -> str:
    polish = rng.random() < 0.35
    english = rng.random() < (0.85 if level in ("mid", "senior", "lead") else 0.6)
    mode_txt = {
        "remote": "Praca w 100% zdalna." if polish else "Fully remote role.",
        "hybrid": "Model hybrydowy: 2 dni w biurze." if polish else "Hybrid: 2 days per week in the office.",
        "office": "Praca stacjonarna w biurze." if polish else "On-site work in our office.",
    }[mode]
    contract_txt = {
        "B2B": "Forma współpracy: B2B." if polish else "Contract: B2B.",
        "UoP": "Umowa o pracę." if polish else "Employment contract (UoP).",
        "UZ": "Umowa zlecenie." if polish else "Mandate contract (umowa zlecenie).",
    }[contract]
    if polish:
        parts = [
            f"Szukamy osoby na stanowisko {role}.",
            f"Wymagania: {', '.join(skills)}.",
            "Wymagany język angielski na poziomie B2." if english else "",
            mode_txt,
            contract_txt,
        ]
    else:
        parts = [
            f"We are looking for a {level if level != 'mid' else 'regular'} {role} to join our team.",
            f"Must have: {', '.join(skills[:3])}. Nice to have: {', '.join(skills[3:]) or 'curiosity'}.",
            "Good English (B2+) is required." if english else "",
            mode_txt,
            contract_txt,
        ]
    return " ".join(p for p in parts if p)


def generate(n: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    rows = []
    start = date(2026, 7, 1)
    for i in range(n):
        role = rng.choices(list(ROLES), weights=[30, 20, 22, 14, 14])[0]
        spec = ROLES[role]
        level = rng.choices([l[0] for l in LEVELS], weights=[l[1] for l in LEVELS])[0]
        mult = dict((l[0], l[2]) for l in LEVELS)[level]
        k = {"intern": 1, "junior": 2, "mid": 3, "senior": 4, "lead": 4}[level]
        skills = spec["core"] + rng.sample(spec["optional"], k=min(len(spec["optional"]), k + rng.randint(0, 2)))
        mode = rng.choices(["remote", "hybrid", "office"], weights=[30, 50, 20])[0]
        contract = "UZ" if level == "intern" and rng.random() < 0.6 else rng.choices(["B2B", "UoP"], weights=[55, 45])[0]
        city = rng.choice(CITIES)
        location = "Remote" if mode == "remote" and rng.random() < 0.5 else city

        monthly = spec["base"] * mult * (1.18 if contract == "B2B" else 1.0) * rng.uniform(0.85, 1.15)
        sal = salary_text(rng, int(monthly), contract) if rng.random() < 0.78 else ""

        base_title = POLISH_TITLES.get(role) if rng.random() < 0.15 and role in POLISH_TITLES else role
        title_level = "" if rng.random() < 0.08 else LEVEL_WORDS[level]
        title = f"{title_level} {base_title}".strip()
        if rng.random() < 0.1:
            title += f" ({rng.choice(['Python', 'Azure', 'e-commerce', 'Finance'])})"

        rows.append(
            {
                "id": f"syn-{i:04d}",
                "title": title,
                "company": rng.choice(COMPANIES),
                "location": location,
                "level": "",  # left empty on purpose: the pipeline detects it from the title
                "work_mode": "",
                "contract": "",
                "salary_text": sal,
                "description": description(rng, role, skills, level, mode, contract),
                "posted_at": str(start + timedelta(days=rng.randint(0, 100))),
                "url": "",
                "source": "synthetic",
            }
        )
    # a few exact duplicates (same offer re-posted) to exercise deduplication
    for j in rng.sample(range(len(rows)), k=max(1, n // 40)):
        dup = dict(rows[j])
        dup["id"] = dup["id"] + "-dup"
        rows.append(dup)
    rng.shuffle(rows)
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=220)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "data" / "sample_jobs.csv"))
    args = ap.parse_args()
    rows = generate(args.n, args.seed)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} synthetic postings to {out}")


if __name__ == "__main__":
    main()
