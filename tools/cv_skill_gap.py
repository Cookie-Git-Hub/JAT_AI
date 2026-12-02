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
from job_market.config import GAP_FILE, STATS_FILE, settings


class GapInput(BaseModel):
    cv_path: str = Field("none", description="Path to the CV file given in the task, or 'none'")


class CvSkillGapTool(BaseTool):
    name: str = "cv_skill_gap"
    description: str = (
        "Compares the candidate's CV with market demand: covered in-demand skills, missing skills ordered "
        "by demand and a demand-weighted coverage score. Returns 'NO_CV' if there is no CV."
    )
    args_schema: Type[BaseModel] = GapInput

    def _run(self, cv_path: str = "none") -> str:
        work = settings.ensure_work_dir()
        if not cv_path or cv_path.strip().lower() in {"none", "no", "-", ""}:
            (work / GAP_FILE).unlink(missing_ok=True)  # no CV in this run: no gap analysis anywhere
            return "NO_CV"
        cv = Path(cv_path)
        cv = cv if cv.is_absolute() else ROOT / cv
        if not cv.exists():
            return f"ERROR: CV file not found: {cv_path}"
        if not (work / STATS_FILE).exists():
            return "ERROR: stats.json not found. Market statistics must be computed first."
        gap = analysis.skill_gap(cv.read_text(encoding="utf-8", errors="ignore"), json.loads((work / STATS_FILE).read_text(encoding="utf-8")))
        (work / GAP_FILE).write_text(json.dumps(gap, ensure_ascii=False, indent=1), encoding="utf-8")
        return analysis.compact_json(gap)
