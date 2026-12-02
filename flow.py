from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from crewai.flow.flow import Flow, listen, or_, router, start
from crewai.project import load_crew
from pydantic import BaseModel, Field

from job_market.quality import ReviewIssue, ReviewResult, strip_fences

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"
MAX_REVIEW_ROUNDS = 2


class ReportState(BaseModel):
    inputs: dict = Field(default_factory=dict)
    report: str = ""
    approved: bool = False
    issues: list[str] = Field(default_factory=list)
    review_round: int = 0
    history: list[dict] = Field(default_factory=list)
    tokens: int = 0


def _verdict(task_output) -> ReviewResult:
    if isinstance(task_output.pydantic, ReviewResult):
        return task_output.pydantic
    try:
        return ReviewResult.model_validate_json(task_output.raw)
    except Exception:
        return ReviewResult(
            issues=[ReviewIssue(location="?", report_says=task_output.raw[:500], source_says="unparseable verdict",
                                category="contradiction", blocking=True)],
            score=5,
        )


class ReviewLoopFlow(Flow[ReportState]):
    def _record(self, result) -> None:
        verdict = _verdict(result.tasks_output[-1])
        self.state.report = strip_fences(result.tasks_output[-2].raw)
        self.state.approved = verdict.approved
        self.state.issues = [i.short() for i in verdict.real_issues]  # only real errors go to the advisor
        self.state.history.append({"round": self.state.review_round, **verdict.model_dump()})
        usage = getattr(result, "token_usage", None)
        self.state.tokens += getattr(usage, "total_tokens", 0) or 0
        (OUTPUT / f"report_round_{self.state.review_round}.md").write_text(self.state.report, encoding="utf-8")

    @start()
    def analyze(self) -> None:
        crew, defaults = load_crew(ROOT / "crew.jsonc")
        self.state.inputs = {**defaults, **self.state.inputs}
        self._record(crew.kickoff(inputs=self.state.inputs))

    @router(or_(analyze, "revise"))
    def decide(self) -> str:
        if self.state.approved:
            return "approved"
        if self.state.review_round >= MAX_REVIEW_ROUNDS:
            return "max_rounds"
        return "needs_revision"

    @listen("needs_revision")
    def revise(self) -> None:
        self.state.review_round += 1
        crew, _ = load_crew(ROOT / "revise_crew.jsonc")
        issues = "\n".join(f"- {i}" for i in self.state.issues)
        self._record(crew.kickoff(inputs={**self.state.inputs, "report": self.state.report, "issues": issues}))

    @listen(or_("approved", "max_rounds"))
    def save(self) -> str:
        # Reviewer notes are kept in review_history.json, not pasted into the report
        if self.state.approved:
            status = f"Raport zatwierdzony przez recenzenta (poprawki: {self.state.review_round})."
        else:
            status = (f"Raport niezatwierdzony: {len(self.state.issues)} uwag(i) recenzenta po "
                      f"{self.state.review_round} poprawkach, szczegóły w review_history.json.")
        report = f"{self.state.report}\n\n---\n_{status}_\n"
        (OUTPUT / "report.md").write_text(report, encoding="utf-8")
        (OUTPUT / "review_history.json").write_text(json.dumps(self.state.history, ensure_ascii=False, indent=1), encoding="utf-8")
        return str(OUTPUT / "report.md")


def run(inputs: dict | None = None) -> ReviewLoopFlow:
    OUTPUT.mkdir(exist_ok=True)
    started = time.time()
    flow = ReviewLoopFlow()
    flow.kickoff(inputs={"inputs": inputs or {}})
    summary = {
        "approved": flow.state.approved,
        "review_rounds": flow.state.review_round,
        "final_score": flow.state.history[-1]["score"] if flow.state.history else None,
        "seconds": round(time.time() - started, 1),
        "total_tokens": flow.state.tokens,
        "inputs": flow.state.inputs,
    }
    (OUTPUT / "run_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return flow


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--job-title")
    ap.add_argument("--location")
    ap.add_argument("--level")
    ap.add_argument("--data-source", choices=["synthetic", "manual"])
    ap.add_argument("--cv", dest="cv_path")
    args = {k: v for k, v in vars(ap.parse_args()).items() if v is not None}
    run(args)
