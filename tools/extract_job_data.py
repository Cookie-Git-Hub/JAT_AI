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
from job_market.config import CLEAN_FILE, QUALITY_FILE, RAW_FILE, settings


class NoInput(BaseModel):
    pass


class ExtractJobDataTool(BaseTool):
    name: str = "extract_job_data"
    description: str = (
        "Converts the collected postings into structured records: level, work mode, contract type, "
        "salary normalised to monthly PLN and skills from a fixed taxonomy. Returns a data-quality "
        "report and three sample records. Takes no arguments."
    )
    args_schema: Type[BaseModel] = NoInput

    def _run(self) -> str:
        work = settings.ensure_work_dir()
        raw = work / RAW_FILE
        if not raw.exists():
            return "ERROR: no collected postings found. The collection step must run first."
        df, report = analysis.structure_postings(json.loads(raw.read_text(encoding="utf-8"))["postings"])
        if df.empty:
            return "ERROR: 0 postings to extract. The query matched nothing."
        analysis.save_clean(df, work / CLEAN_FILE)
        (work / QUALITY_FILE).write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        return analysis.compact_json(report)
