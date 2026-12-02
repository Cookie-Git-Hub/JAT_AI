import importlib.util
import json
from pathlib import Path

import pytest

from job_market import analysis, sources
from job_market.config import settings

ROOT = Path(__file__).resolve().parent.parent


def load_tool(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    from crewai.tools import BaseTool
    classes = [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, BaseTool) and v is not BaseTool]
    assert len(classes) == 1, "CrewAI loads exactly one BaseTool class per tools/<name>.py"
    return classes[0]()


@pytest.fixture
def work_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "work_dir", tmp_path)
    return tmp_path


def test_manual_postings_are_parsed():
    postings = sources.load_manual_md(settings.manual_dataset)
    assert len(postings) == 12
    assert postings[0]["salary_text"].startswith("18 000")  # B2B preferred when both contracts exist
    assert {p["level"] for p in postings} <= {"junior", "mid", "senior"}


def test_synthetic_source_filters_by_role():
    if not settings.synthetic_dataset.exists():
        pytest.skip("run scripts/generate_sample_data.py first")
    postings, meta = sources.collect("Data Analyst, Analityk danych", "any", "synthetic")
    assert meta["after_role_filter"] < meta["total_loaded"]
    assert all("analy" in p["title"].lower() or "analityk" in p["title"].lower() for p in postings)


def test_stats_on_real_postings():
    df, quality = analysis.structure_postings(sources.load_manual_md(settings.manual_dataset))
    stats = analysis.compute_stats(df, focus_level="junior")
    top = {s["skill"]: s["postings"] for s in stats["top_skills"]}
    assert top["SQL"] == 9 and top["Python"] == 6 and top["Power BI"] == 4  # same as the answer key
    assert quality["salary_parsed"] == 11
    assert stats["salary_by_contract"]["UoP"]["status"] == "insufficient data"


def test_tools_end_to_end(work_dir):
    meta = json.loads(load_tool("collect_job_postings")._run(role="x", location="any", source="manual"))
    assert meta["collected"] == 12
    assert json.loads(load_tool("extract_job_data")._run())["salary_parsed"] == 11
    stats = json.loads(load_tool("compute_market_stats")._run(focus_level="junior"))
    assert stats["n_postings"] == 12 and len(stats["charts"]) == 3
    gap = json.loads(load_tool("cv_skill_gap")._run(cv_path="data/sample_cv.md"))
    assert "SQL" in gap["market_skills_covered"]
    assert "skill_gap" in json.loads(load_tool("read_market_stats")._run())
    assert load_tool("cv_skill_gap")._run(cv_path="none") == "NO_CV"


def test_tools_report_missing_steps(work_dir):
    assert load_tool("extract_job_data")._run().startswith("ERROR")
    assert load_tool("compute_market_stats")._run().startswith("ERROR")
    assert load_tool("collect_job_postings")._run(role="x", source="adzuna").startswith("ERROR")


def test_new_run_does_not_reuse_previous_results(work_dir):
    load_tool("collect_job_postings")._run(role="x", source="manual")
    load_tool("extract_job_data")._run()
    load_tool("compute_market_stats")._run()
    load_tool("cv_skill_gap")._run(cv_path="data/sample_cv.md")
    assert (work_dir / "skill_gap.json").exists()

    load_tool("collect_job_postings")._run(role="x", source="manual")  # next run starts
    assert not (work_dir / "stats.json").exists() and not (work_dir / "skill_gap.json").exists()
    load_tool("extract_job_data")._run()
    load_tool("compute_market_stats")._run()
    assert load_tool("cv_skill_gap")._run(cv_path="none") == "NO_CV"
    assert "skill_gap" not in json.loads(load_tool("read_market_stats")._run())
