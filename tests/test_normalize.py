import pytest

from job_market.normalize import detect_level, detect_work_mode, parse_salary
from job_market.skills_taxonomy import extract_skills


@pytest.mark.parametrize(
    "text, lo, hi, contract, net_gross, period",
    [
        ("12 000 - 18 000 PLN netto (+VAT) / mies. B2B", 12000, 18000, "B2B", "net", "month"),
        ("8000–11000 zł brutto, umowa o pracę", 8000, 11000, "UoP", "gross", "month"),
        ("100-130 PLN/h B2B", 16800, 21840, "B2B", "net", "hour"),
        ("15k-20k PLN", 15000, 20000, "unknown", "unknown", "month"),
        ("15-20k PLN", 15000, 20000, "unknown", "unknown", "month"),
        ("12,5k - 14k PLN", 12500, 14000, "unknown", "unknown", "month"),
        ("144 000 - 180 000 PLN brutto rocznie", 12000, 15000, "unknown", "gross", "year"),
        ("60 - 75 zł/godz. brutto", 10080, 12600, "unknown", "gross", "hour"),
        ("4 000 - 5 000 EUR / month (B2B)", 17200, 21500, "B2B", "net", "month"),
    ],
)
def test_parse_salary_formats(text, lo, hi, contract, net_gross, period):
    s = parse_salary(text)
    assert s.parsed
    assert s.min_pln == pytest.approx(lo)
    assert s.max_pln == pytest.approx(hi)
    assert s.contract == contract
    assert s.net_gross == net_gross
    assert s.period == period


def test_open_ended_salary():
    s = parse_salary("od 9 000 zł brutto")
    assert (s.min_pln, s.max_pln, s.mid_pln) == (9000, None, 9000)


def test_b2b_token_is_not_a_number():
    s = parse_salary("Undisclosed, B2B")
    assert not s.parsed and s.contract == "B2B"


def test_hourly_period_is_inferred_for_small_amounts():
    s = parse_salary("90 - 120 PLN")
    assert s.period == "hour" and "inferred" in s.note


def test_contract_hint_from_description():
    s = parse_salary("9000 - 11000 PLN", contract_hint="Oferujemy umowę o pracę")
    assert s.contract == "UoP"


def test_missing_salary():
    assert parse_salary("").note == "missing"
    assert parse_salary(None).parsed is False


@pytest.mark.parametrize(
    "title, expected",
    [
        ("Junior Data Analyst", "junior"),
        ("Młodszy analityk danych", "junior"),
        ("Senior Data Engineer (Azure)", "senior"),
        ("Regular Data Scientist", "mid"),
        ("Data Team Lead", "lead"),
        ("Data Analyst Intern", "intern"),
        ("Data Analyst", "unspecified"),
    ],
)
def test_detect_level(title, expected):
    assert detect_level(title) == expected


def test_detect_work_mode():
    assert detect_work_mode("Praca w 100% zdalna.") == "remote"
    assert detect_work_mode("Hybrid: 2 days per week in the office.") == "hybrid"
    assert detect_work_mode("Praca stacjonarna") == "office"


def test_skill_extraction_avoids_false_positives():
    text = "Contract: B2B. JavaScript and TypeScript. Let's go to market. Experience with R and Golang."
    skills = extract_skills(text)
    assert "JavaScript" in skills and "TypeScript" in skills
    assert "Java" not in skills
    assert "R" in skills and "Go" in skills
    assert extract_skills("Contract: B2B, R&D department") == []


def test_skill_extraction_polish_aliases():
    skills = extract_skills("Wymagania: znajomość języka angielskiego, statystyka, uczenie maszynowe")
    assert {"English", "Statistics", "Machine Learning"} <= set(skills)
