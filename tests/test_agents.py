import re
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(autouse=True)
def fake_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-used")


def test_crews_load_with_tools_and_quality_controls():
    from crewai.project import load_crew

    crew, inputs = load_crew(ROOT / "crew.jsonc")
    assert [a.role for a in crew.agents] == [
        "Job Market Scout", "Data Extraction Specialist", "Labour Market Analyst", "Career Advisor", "Quality Reviewer"]
    assert [len(a.tools) for a in crew.agents] == [1, 1, 1, 2, 1]
    assert crew.tasks[3].guardrail is not None and crew.tasks[4].output_pydantic.__name__ == "ReviewResult"
    text = " ".join(t.description + t.expected_output for t in crew.tasks)
    assert set(re.findall(r"\{(\w+)\}", text)) <= set(inputs)  # every placeholder has a default
    revise, _ = load_crew(ROOT / "revise_crew.jsonc")
    assert len(revise.tasks) == 2


def test_guardrail():
    from job_market.quality import REQUIRED_HEADINGS, report_structure

    good = "\n".join(REQUIRED_HEADINGS) + "\n![s](charts/top_skills.png)"
    assert report_structure(SimpleNamespace(raw=good))[0]
    ok, msg = report_structure(SimpleNamespace(raw="## Podsumowanie"))
    assert not ok and "## Wynagrodzenia" in msg


def test_review_loop(monkeypatch, tmp_path):
    import flow
    from job_market.quality import REQUIRED_HEADINGS, ReviewIssue, ReviewResult

    report = "\n".join(REQUIRED_HEADINGS)
    wrong = ReviewIssue(location="Wynagrodzenia", report_says="mediana 7900 PLN", source_says="7400",
                        category="number", blocking=True)
    verdicts = [ReviewResult(issues=[wrong], score=4), ReviewResult(score=9)]
    calls = []

    class FakeCrew:
        def kickoff(self, inputs):
            calls.append(inputs)
            v = verdicts.pop(0)
            return SimpleNamespace(
                tasks_output=[SimpleNamespace(raw=report), SimpleNamespace(raw=v.model_dump_json(), pydantic=v)],
                token_usage=SimpleNamespace(total_tokens=100))

    monkeypatch.setattr(flow, "load_crew", lambda path: (FakeCrew(), {"job_title": "Data Analyst"}))
    monkeypatch.setattr(flow, "OUTPUT", tmp_path)
    result = flow.run({"level": "junior"})
    assert result.state.approved and result.state.review_round == 1 and result.state.tokens == 200
    assert "7900" in calls[1]["issues"] and calls[1]["job_title"] == "Data Analyst"
    final = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "zatwierdzony przez recenzenta" in final and "7900" not in final  # notes stay out of the report
    assert (tmp_path / "run_summary.json").exists()


def test_approval_is_decided_by_code():
    from job_market.quality import ReviewIssue, ReviewResult

    def issue(report, source, blocking=True, category="number"):
        return ReviewIssue(location="x", report_says=report, source_says=source, category=category, blocking=blocking)

    assert ReviewResult(score=10).approved
    # the problem seen in practice: "issues" that confirm the numbers are correct
    assert ReviewResult(issues=[issue("Looker 31 (43.7%)", "31 (43,7%)")], score=1).approved
    assert ReviewResult(issues=[issue("7 400,0 PLN", "7400")], score=3).approved
    assert ReviewResult(issues=[issue("Excel is a cloud tool", "-", blocking=False, category="contradiction")], score=8).approved
    # real errors block approval
    assert not ReviewResult(issues=[issue("mediana 7900 PLN", "7400")], score=6).approved
    assert not ReviewResult(issues=[issue("B2B 14600 vs UoP 9200 as equal", "different bases", category="contract_mixing")], score=6).approved
    assert ReviewResult(issues=[issue("mediana 7900", "7400")], score=6).model_dump()["approved"] is False


def test_code_matches_answer_key():
    import importlib.util

    spec = importlib.util.spec_from_file_location("ca", ROOT / "experiments" / "counting_accuracy.py")
    ca = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ca)
    from job_market.sources import load_manual_md

    key, _ = ca.read_table(ROOT / "data" / "answer_key.md")
    result = ca.score(ca.count_with_code(load_manual_md(ROOT / "data" / "postings_manual.md")), {}, key)
    assert result["correct"] == 108, result["mismatches"]
