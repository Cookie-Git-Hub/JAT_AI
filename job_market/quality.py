from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, computed_field

REQUIRED_HEADINGS = (
    "## Podsumowanie",
    "## Najczęściej wymagane umiejętności",
    "## Wynagrodzenia",
    "## Tryb pracy",
    "## Rekomendacje",
    "## Dane i ograniczenia",
)


def _numbers(text: str) -> set[str]:
    """'7 400,0 PLN' -> {'7400'}: numbers normalised for comparison."""
    found = re.findall(r"\d[\d\s\u00a0]*(?:[.,]\d+)?", text or "")
    out = set()
    for n in found:
        n = re.sub(r"[\s\u00a0]", "", n).replace(",", ".")
        n = n.rstrip("0").rstrip(".") if "." in n else n
        if n:
            out.add(n)
    return out


class ReviewIssue(BaseModel):
    location: str = Field(..., description="Report section, e.g. 'Wynagrodzenia'")
    report_says: str = Field(..., description="Exact quote of the wrong text or number from the report")
    source_says: str = Field(..., description="The correct value from the sources, or 'not found'")
    category: Literal["number", "contract_mixing", "small_group", "contradiction"]
    blocking: bool = Field(..., description="True only if the report is factually wrong")

    @property
    def is_real(self) -> bool:
        """Blocking AND a real discrepancy: the same numbers on both sides is not an error."""
        if not self.blocking:
            return False
        if self.category == "number":
            report_nums, source_nums = _numbers(self.report_says), _numbers(self.source_says)
            if report_nums and report_nums == source_nums:
                return False
        return True

    def short(self) -> str:
        return f"[{self.location}] w raporcie: {self.report_says} | w źródle: {self.source_says}"


class ReviewResult(BaseModel):
    issues: list[ReviewIssue] = Field(default_factory=list, description="Only real errors; empty if the report is correct")
    score: int = Field(..., ge=1, le=10, description="Overall quality score 1-10")

    @computed_field
    @property
    def approved(self) -> bool:
        """Decided by code: approved when there is no real blocking issue."""
        return not self.real_issues

    @property
    def real_issues(self) -> list[ReviewIssue]:
        return [i for i in self.issues if i.is_real]


def strip_fences(text: str) -> str:
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`").removeprefix("markdown").strip()
    return t


def report_structure(output):  # no type hints: CrewAI validates the guardrail signature
    """Guardrail: every required heading and the skills chart must be present.
    On failure CrewAI sends the message back to the agent and retries the task."""
    text = strip_fences(output.raw)
    missing = [h for h in REQUIRED_HEADINGS if h.lower() not in text.lower()]
    if missing:
        return False, f"The report is missing these required headings: {', '.join(missing)}. Return the full report."
    if "charts/top_skills.png" not in text:
        return False, "Include the chart image link charts/top_skills.png in the report."
    return True, text
