import json
import sys
from pathlib import Path
from typing import Type

from crewai.tools import BaseTool
from pydantic import BaseModel, Field

# CrewAI loads tool files by path, so the project root has to be on sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from job_market import analysis, sources
from job_market.config import CLEAN_FILE, GAP_FILE, QUALITY_FILE, RAW_FILE, STATS_FILE, settings


class CollectInput(BaseModel):
    role: str = Field(..., description="Job title aliases exactly as given in the task, e.g. 'Data Analyst, Analityk danych'")
    location: str = Field("any", description="City or 'any'")
    source: str = Field("synthetic", description="'manual' (12 real postings) or 'synthetic' (generated dataset)")


class CollectJobPostingsTool(BaseTool):
    name: str = "collect_job_postings"
    description: str = (
        "Loads job postings for a role and location from the chosen data source, removes duplicates "
        "and saves them for the next agents. Returns collection statistics and example titles."
    )
    args_schema: Type[BaseModel] = CollectInput

    def _run(self, role: str, location: str = "any", source: str = "synthetic") -> str:
        work = settings.ensure_work_dir()
        # A new run starts here: remove intermediate files of the previous run so that
        # later agents can never read stale statistics or an old CV gap analysis.
        for name in (RAW_FILE, CLEAN_FILE, QUALITY_FILE, STATS_FILE, GAP_FILE):
            (work / name).unlink(missing_ok=True)
        for chart in (work / "charts").glob("*.png"):
            chart.unlink()
        try:
            postings, meta = sources.collect(role, location, source)
        except (ValueError, FileNotFoundError) as e:
            return f"ERROR: {e}"
        (work / RAW_FILE).write_text(json.dumps({"meta": meta, "postings": postings}, ensure_ascii=False, indent=1), encoding="utf-8")
        meta["example_titles"] = sorted({p["title"] for p in postings})[:10]
        meta["companies"] = len({p["company"] for p in postings})
        return analysis.compact_json(meta)
