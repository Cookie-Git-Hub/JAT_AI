import json
import sys
from pathlib import Path
from typing import Type

from crewai.tools import BaseTool
from pydantic import BaseModel

# CrewAI loads tool files by path, so the project root has to be on sys.path
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from job_market import analysis
from job_market.config import GAP_FILE, QUALITY_FILE, STATS_FILE, settings


class NoInput(BaseModel):
    pass


class ReadMarketStatsTool(BaseTool):
    name: str = "read_market_stats"
    description: str = (
        "Returns every source a report may cite: the market statistics (stats.json), the data-quality "
        "report of the extraction step and, if available, the CV skill-gap analysis. Use it to verify "
        "every number in a report. Takes no arguments."
    )
    args_schema: Type[BaseModel] = NoInput

    def _run(self) -> str:
        work = settings.ensure_work_dir()
        if not (work / STATS_FILE).exists():
            return "ERROR: stats.json not found."
        out = {"stats": json.loads((work / STATS_FILE).read_text(encoding="utf-8"))}
        if (work / QUALITY_FILE).exists():
            out["data_quality"] = json.loads((work / QUALITY_FILE).read_text(encoding="utf-8"))
        if (work / GAP_FILE).exists():
            out["skill_gap"] = json.loads((work / GAP_FILE).read_text(encoding="utf-8"))
        return analysis.compact_json(out)
