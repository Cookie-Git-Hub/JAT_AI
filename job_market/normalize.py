from __future__ import annotations

import re
from dataclasses import dataclass

from .config import settings

_DASH = r"(?:-|–|—|do|to)"
_NUM = r"(\d[\d  .,]*\d|\d)\s*(k\b)?"
_RANGE_RE = re.compile(_NUM + r"\s*" + _DASH + r"\s*" + _NUM, re.IGNORECASE)
_FROM_RE = re.compile(r"\b(?:od|from|min\.?)\s*" + _NUM, re.IGNORECASE)
_UPTO_RE = re.compile(r"\b(?:do|up to|max\.?)\s*" + _NUM, re.IGNORECASE)
_SINGLE_RE = re.compile(_NUM, re.IGNORECASE)


@dataclass
class Salary:
    min_pln: float | None = None
    max_pln: float | None = None
    currency: str | None = None
    period: str | None = None  # hour | day | month | year
    contract: str = "unknown"  # B2B | UoP | UZ | unknown
    net_gross: str = "unknown"  # net | gross | unknown
    parsed: bool = False
    note: str = ""

    @property
    def mid_pln(self) -> float | None:
        values = [v for v in (self.min_pln, self.max_pln) if v is not None]
        return sum(values) / len(values) if values else None


def _to_number(raw: str, k_suffix: str | None) -> float:
    s = raw.replace(" ", " ").strip()
    s = s.replace(" ", "")
    # "12.000" / "12,000" -> thousands separator; "12,5" -> decimal
    if re.fullmatch(r"\d{1,3}([.,]\d{3})+", s):
        s = re.sub(r"[.,]", "", s)
    else:
        s = s.replace(",", ".")
    value = float(s)
    if k_suffix:
        value *= 1000
    return value


def _detect_currency(text: str) -> str:
    t = text.lower()
    if "eur" in t or "€" in t:
        return "EUR"
    if "usd" in t or "$" in t:
        return "USD"
    return "PLN"


def _detect_period(text: str) -> str | None:
    t = text.lower()
    if re.search(r"/\s*hr?\b|\bper hr\b|/\s*godz|\bgodz\w*|\bhour\w*|\bper h\b|\bhourly\b|\bh\.?$", t):
        return "hour"
    if re.search(r"/\s*d(ay|zień)?\b|\bdaily\b|\bdzienn\w*|\bper day\b", t):
        return "day"
    if re.search(r"\byear\w*|\brok\w*|\brocznie\b|\bannual\w*|/\s*y\b|\bp\.?a\.?\b", t):
        return "year"
    if re.search(r"\bmonth\w*|\bmies\w*|/\s*m\b|/\s*mth\b|\bmonthly\b", t):
        return "month"
    return None


def detect_contract(text: str) -> str:
    t = (text or "").lower()
    if "b2b" in t:
        return "B2B"
    if re.search(r"\buop\b|umowa o prac|umowę o prac|employment contract|\bpermanent\b", t):
        return "UoP"
    if re.search(r"\buz\b|umowa zlecen|mandate contract", t):
        return "UZ"
    return "unknown"


def _detect_net_gross(text: str) -> str:
    t = text.lower()
    if re.search(r"\bnetto\b|\bnet\b|\+\s*vat", t):
        return "net"
    if re.search(r"\bbrutto\b|\bgross\b", t):
        return "gross"
    return "unknown"


def _to_monthly_pln(value: float, period: str, currency: str) -> float:
    rate = {"PLN": 1.0, "EUR": settings.eur_pln, "USD": settings.usd_pln}[currency]
    factor = {
        "hour": settings.hours_per_month,
        "day": settings.days_per_month,
        "month": 1.0,
        "year": 1 / 12,
    }[period]
    return round(value * factor * rate, 2)


def parse_salary(text: str | None, contract_hint: str = "") -> Salary:
    """Parse a free-text salary into a :class:`Salary` (monthly PLN)."""
    if not text or not str(text).strip():
        return Salary(contract=detect_contract(contract_hint), note="missing")

    text = str(text)
    combined = f"{text} {contract_hint}"
    currency = _detect_currency(text)
    period = _detect_period(text)
    contract = detect_contract(combined)
    net_gross = _detect_net_gross(text)
    if net_gross == "unknown" and contract == "B2B":
        net_gross = "net"  # B2B rates are quoted net (+VAT) by convention

    # remove tokens that contain digits but are not amounts ("B2B", "100% remote")
    num_text = re.sub(r"b2b|\d+\s*%|24/7", " ", text, flags=re.IGNORECASE)

    low = high = None
    if m := _RANGE_RE.search(num_text):
        low = _to_number(m.group(1), m.group(2))
        high = _to_number(m.group(3), m.group(4) or m.group(2))
    elif m := _FROM_RE.search(num_text):
        low = _to_number(m.group(1), m.group(2))
    elif m := _UPTO_RE.search(num_text):
        high = _to_number(m.group(1), m.group(2))
    elif m := _SINGLE_RE.search(num_text):
        low = high = _to_number(m.group(1), m.group(2))
    else:
        return Salary(contract=contract, net_gross=net_gross, note="no number found")

    # "15-20k" -> both ends are thousands
    if low is not None and high is not None and high >= 1000 > low:
        low *= 1000

    note = ""
    if period is None:
        ref = high or low or 0
        if currency == "PLN" and ref < 500:
            period, note = "hour", "period inferred: hour"
        elif ref > 100_000 / (1 if currency == "PLN" else 4):
            period, note = "year", "period inferred: year"
        else:
            period = "month"

    if low is not None and high is not None and low > high:
        low, high = high, low

    return Salary(
        min_pln=_to_monthly_pln(low, period, currency) if low is not None else None,
        max_pln=_to_monthly_pln(high, period, currency) if high is not None else None,
        currency=currency,
        period=period,
        contract=contract,
        net_gross=net_gross,
        parsed=True,
        note=note,
    )


_LEVELS = (
    ("intern", r"\bintern\w*|\bstaż\w*|\bstażyst\w*|\btrainee\b"),
    ("junior", r"\bjunior\b|\bjr\.?\b|\bmłodsz\w*"),
    ("lead", r"\blead\b|\bprincipal\b|\bhead of\b|\bmanager\b|\bkierownik\b"),
    ("senior", r"\bsenior\b|\bsr\.?\b|\bstarsz\w*|\bexpert\b"),
    ("mid", r"\bmid\b|\bregular\b|\bmid-level\b|\bspecjalist\w*"),
)


def detect_level(*texts: str) -> str:
    joined = " ".join(t for t in texts if t).lower()
    for level, pattern in _LEVELS:
        if re.search(pattern, joined):
            return level
    return "unspecified"


def detect_work_mode(*texts: str) -> str:
    joined = " ".join(t for t in texts if t).lower()
    if re.search(r"\bhybrid\w*|\bhybrydow\w*", joined):
        return "hybrid"
    if re.search(r"\bremote\b|\bzdaln\w*|\bfully remote\b|\b100% remote\b", joined):
        return "remote"
    if re.search(r"\bonsite\b|\bon-site\b|\boffice\b|\bstacjonarn\w*|\bbiuro\b", joined):
        return "office"
    return "unspecified"
