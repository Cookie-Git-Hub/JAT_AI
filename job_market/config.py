from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


@dataclass
class Settings:
    manual_dataset: Path = ROOT_DIR / "data" / "postings_manual.md"  # 12 real postings
    synthetic_dataset: Path = ROOT_DIR / "data" / "sample_jobs.csv"  # generated dataset

    # Where tools write intermediate files and charts
    work_dir: Path = ROOT_DIR / "output"

    # Conversion of all salaries to monthly PLN
    eur_pln: float = 4.30
    usd_pln: float = 3.95
    hours_per_month: float = 168
    days_per_month: float = 21

    # Groups smaller than this are reported as "insufficient data"
    min_group_size: int = 3
    top_n_skills: int = 15

    def ensure_work_dir(self) -> Path:
        (self.work_dir / "charts").mkdir(parents=True, exist_ok=True)
        return self.work_dir


settings = Settings()

# Files passed between tools (agents never see the full data, only summaries)
RAW_FILE = "jobs_raw.json"
CLEAN_FILE = "jobs_clean.csv"
QUALITY_FILE = "extraction_report.json"
STATS_FILE = "stats.json"
GAP_FILE = "skill_gap.json"
