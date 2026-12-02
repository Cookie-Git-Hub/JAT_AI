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

from job_market import analysis
from job_market.config import CLEAN_FILE, RAW_FILE, STATS_FILE, settings


class StatsInput(BaseModel):
    focus_level: str = Field("any", description="Seniority level to focus on: intern, junior, mid, senior, lead or 'any'")


class ComputeMarketStatsTool(BaseTool):
    name: str = "compute_market_stats"
    description: str = (
        "Computes market statistics from the structured postings: top skills with % of postings, salary "
        "medians and quartiles by contract type and level (monthly PLN), work-mode and contract shares, "
        "English requirement, top employers. Also renders charts. Returns the statistics as JSON."
    )
    args_schema: Type[BaseModel] = StatsInput

    def _run(self, focus_level: str = "any") -> str:
        work = settings.ensure_work_dir()
        clean = work / CLEAN_FILE
        if not clean.exists():
            return "ERROR: no structured data found. The extraction step must run first."
        df = analysis.load_clean(clean)
        meta = json.loads((work / RAW_FILE).read_text(encoding="utf-8")).get("meta", {}) if (work / RAW_FILE).exists() else {}
        stats = analysis.compute_stats(df, focus_level=focus_level, meta=meta)
        charts = analysis.make_charts(df, stats, work / "charts")
        stats["charts"] = [f"charts/{Path(c).name}" for c in charts]
        (work / STATS_FILE).write_text(json.dumps(stats, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        return analysis.compact_json(stats)
