from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    name: str
    category: str
    patterns: tuple[str, ...]
    case_sensitive: bool = False


SKILLS: tuple[Skill, ...] = (
    # Languages
    Skill("Python", "language", (r"\bpython\b",)),
    Skill("SQL", "language", (r"\bsql\b", r"\bt-sql\b", r"\bpl/sql\b", r"\bmssql\b", r"\bpostgresql\b", r"\bmysql\b")),
    Skill("R", "language", (r"(?<![\w/&])R(?![\w+#/&-])",), case_sensitive=True),
    Skill("Java", "language", (r"\bjava\b(?!\s*script)",)),
    Skill("Scala", "language", (r"\bscala\b",)),
    Skill("JavaScript", "language", (r"\bjavascript\b", r"\bjs\b")),
    Skill("TypeScript", "language", (r"\btypescript\b",)),
    Skill("C#", "language", (r"(?<!\w)c#(?!\w)",)),
    Skill("Go", "language", (r"\b[Gg]olang\b", r"(?<![\w-])Go(?![\w-])"), case_sensitive=True),
    Skill("VBA", "language", (r"\bvba\b",)),
    # BI & analytics
    Skill("Excel", "bi", (r"\bexcel\b", r"\bms excel\b")),
    Skill("Power BI", "bi", (r"\bpower\s?bi\b",)),
    Skill("Tableau", "bi", (r"\btableau\b",)),
    Skill("Looker", "bi", (r"\blooker\b",)),
    Skill("DAX", "bi", (r"\bdax\b",)),
    Skill("Statistics", "analytics", (r"\bstatistic(s|al)?\b", r"\bstatystyk\w*")),
    Skill("A/B testing", "analytics", (r"\ba/b\s?test\w*", r"\bexperimentation\b")),
    # Data & ML libraries
    Skill("pandas", "library", (r"\bpandas\b",)),
    Skill("NumPy", "library", (r"\bnumpy\b",)),
    Skill("scikit-learn", "library", (r"\bscikit[- ]learn\b", r"\bsklearn\b")),
    Skill("PyTorch", "library", (r"\bpytorch\b",)),
    Skill("TensorFlow", "library", (r"\btensorflow\b", r"\bkeras\b")),
    Skill("Machine Learning", "ml", (r"\bmachine learning\b", r"\buczeni\w* maszynow\w*", r"\bML\b")),
    Skill("Deep Learning", "ml", (r"\bdeep learning\b",)),
    Skill("NLP", "ml", (r"\bnlp\b", r"\bnatural language processing\b")),
    Skill("LLM", "ml", (r"\bllms?\b", r"\blarge language models?\b", r"\bgenai\b", r"\bgenerative ai\b")),
    # Data engineering
    Skill("Spark", "data_eng", (r"\bspark\b", r"\bpyspark\b")),
    Skill("Airflow", "data_eng", (r"\bairflow\b",)),
    Skill("dbt", "data_eng", (r"\bdbt\b",)),
    Skill("Kafka", "data_eng", (r"\bkafka\b",)),
    Skill("ETL", "data_eng", (r"\betl\b", r"\belt\b")),
    Skill("Snowflake", "data_eng", (r"\bsnowflake\b",)),
    Skill("BigQuery", "data_eng", (r"\bbigquery\b",)),
    Skill("Databricks", "data_eng", (r"\bdatabricks\b",)),
    Skill("PostgreSQL", "database", (r"\bpostgres(ql)?\b",)),
    Skill("MongoDB", "database", (r"\bmongo(db)?\b",)),
    # Cloud & DevOps
    Skill("AWS", "cloud", (r"\baws\b", r"\bamazon web services\b")),
    Skill("Azure", "cloud", (r"\bazure\b",)),
    Skill("GCP", "cloud", (r"\bgcp\b", r"\bgoogle cloud\b")),
    Skill("Docker", "devops", (r"\bdocker\b",)),
    Skill("Kubernetes", "devops", (r"\bkubernetes\b", r"\bk8s\b")),
    Skill("Git", "devops", (r"\bgit\b", r"\bgithub\b", r"\bgitlab\b")),
    Skill("Linux", "devops", (r"\blinux\b",)),
    Skill("CI/CD", "devops", (r"\bci/cd\b",)),
    # Web
    Skill("React", "web", (r"\breact\b",)),
    Skill("Django", "web", (r"\bdjango\b",)),
    Skill("FastAPI", "web", (r"\bfastapi\b",)),
    Skill("REST API", "web", (r"\brest(ful)?\s?api\b",)),
    # Languages (human)
    Skill("English", "spoken", (r"\benglish\b", r"\bangielsk\w*")),
    Skill("German", "spoken", (r"\bgerman\b", r"\bniemieck\w*")),
    # Ways of working
    Skill("Jira", "tools", (r"\bjira\b",)),
    Skill("Agile/Scrum", "tools", (r"\bagile\b", r"\bscrum\b")),
)

_COMPILED: tuple[tuple[Skill, tuple[re.Pattern[str], ...]], ...] = tuple(
    (
        skill,
        tuple(
            re.compile(p, 0 if skill.case_sensitive else re.IGNORECASE)
            for p in skill.patterns
        ),
    )
    for skill in SKILLS
)

SKILL_CATEGORY: dict[str, str] = {s.name: s.category for s in SKILLS}


def extract_skills(text: str) -> list[str]:
    """Return canonical skill names (sorted, unique)."""
    if not text:
        return []
    found = {
        skill.name
        for skill, patterns in _COMPILED
        if any(p.search(text) for p in patterns)
    }
    return sorted(found)
