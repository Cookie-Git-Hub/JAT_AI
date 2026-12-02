"""Web interface. Run: uv run streamlit run app.py"""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pandas as pd
import streamlit as st
from crewai.tools import BaseTool

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "output"

st.set_page_config(page_title="JAT_AI - analityk rynku pracy", layout="wide")
st.title("JAT_AI - wieloagentowy analityk rynku pracy")
st.caption("Pięciu agentów CrewAI: zbieranie, ekstrakcja, analiza, raport i recenzja. Liczby liczy kod, agenci je interpretują.")


def run_tools_without_llm(job_title: str, location: str, level: str, source: str, cv: str) -> None:
    """Same tools the agents use, called directly: data, statistics and charts without any LLM cost."""
    def tool(name: str):
        spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        cls = next(v for v in vars(module).values() if isinstance(v, type) and issubclass(v, BaseTool) and v is not BaseTool)
        return cls()

    tool("collect_job_postings")._run(role=job_title, location=location, source=source)
    tool("extract_job_data")._run()
    tool("compute_market_stats")._run(focus_level=level)
    tool("cv_skill_gap")._run(cv_path=cv)


with st.sidebar:
    st.header("Parametry")
    job_title = st.text_input("Stanowisko (aliasy po przecinku)", "Data Analyst, Analityk danych")
    location = st.text_input("Lokalizacja", "any")
    level = st.selectbox("Poziom", ["junior", "mid", "senior", "any"])
    source = st.selectbox("Dane", ["synthetic", "manual"],
                          format_func=lambda s: {"synthetic": "syntetyczne (225 ofert)", "manual": "rzeczywiste (12 ofert)"}[s])
    cv = st.text_input("CV (ścieżka lub 'none')", "data/sample_cv.md")
    offline = st.toggle("Bez LLM (tylko kod: dane, statystyki, wykresy)", value=False)
    run = st.button("Uruchom", type="primary", width="stretch")

if run:
    inputs = {"job_title": job_title, "location": location, "level": level, "data_source": source, "cv_path": cv}
    if offline:
        with st.spinner("Liczę statystyki..."):
            run_tools_without_llm(job_title, location, level, source, cv)
        (OUTPUT / "report.md").unlink(missing_ok=True)
    else:
        import flow

        with st.status("Agenci pracują...", expanded=True) as status:
            st.write("Scout, Extractor, Analyst, Career Advisor, Reviewer")
            result = flow.run(inputs)
            label = "zatwierdzony" if result.state.approved else "niezatwierdzony"
            status.update(label=f"Gotowe: raport {label} po {result.state.review_round} poprawkach", state="complete")
    st.session_state["done"] = True

stats_file = OUTPUT / "stats.json"
if st.session_state.get("done") and stats_file.exists():
    stats = json.loads(stats_file.read_text(encoding="utf-8"))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Oferty", stats["n_postings"])
    c2.metric("Firmy", stats["n_companies"])
    c3.metric("Z podanym wynagrodzeniem", f"{stats['salary_disclosed_pct']}%")
    c4.metric("Wymagany angielski", f"{stats['english_required_pct']}%")

    tab_report, tab_charts, tab_data = st.tabs(["Raport", "Wykresy", "Dane i recenzja"])
    with tab_report:
        report_file = OUTPUT / "report.md"
        if report_file.exists():
            report = report_file.read_text(encoding="utf-8")
            st.markdown(re.sub(r"!\[[^\]]*\]\([^)]*\)", "", report))  # charts are shown in their own tab
            st.download_button("Pobierz report.md", report, file_name="report.md")
        else:
            st.info("Tryb bez LLM: raport tekstowy pisze agent. Zobacz wykresy i dane.")
    with tab_charts:
        for chart in sorted((OUTPUT / "charts").glob("*.png")):
            st.image(str(chart), width="stretch")
    with tab_data:
        st.subheader("Najczęściej wymagane umiejętności")
        st.dataframe(pd.DataFrame(stats["top_skills"]), width="stretch")
        history = OUTPUT / "review_history.json"
        if history.exists() and not offline:
            st.subheader("Werdykty recenzenta")
            st.json(json.loads(history.read_text(encoding="utf-8")))
else:
    st.info("Ustaw parametry po lewej i kliknij **Uruchom**.")
