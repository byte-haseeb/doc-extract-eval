"""Pull fields out of invoice text, check the numbers in plain code, and
measure field-level accuracy against a labelled set.

Two ideas from real document pipelines, kept small:

1. The extractor is swappable. Here it is a rule-based baseline, but anything
   that turns text into an ``Invoice`` (an LLM call, a vision model) plugs in.
2. Never trust the extractor's arithmetic. Totals are checked and, where
   possible, derived in plain code, and anything that doesn't reconcile is
   sent to a person instead of being passed downstream.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Callable, Iterable, Optional

CENT = Decimal("0.01")
FIELDS = ("invoice_number", "invoice_date", "supplier", "currency", "subtotal", "tax", "total")
REQUIRED = ("invoice_number", "invoice_date", "total")


@dataclass
class LineItem:
    description: str
    quantity: Decimal
    unit_price: Decimal
    amount: Decimal


@dataclass
class Invoice:
    invoice_number: Optional[str] = None
    invoice_date: Optional[date] = None
    supplier: Optional[str] = None
    currency: Optional[str] = None
    subtotal: Optional[Decimal] = None
    tax: Optional[Decimal] = None
    total: Optional[Decimal] = None
    line_items: list[LineItem] = field(default_factory=list)
    derived: list[str] = field(default_factory=list)


Extractor = Callable[[str], Invoice]


# ---------------------------------------------------------------- parsing

_NUMBER = re.compile(r"-?\d[\d.,]*")


def parse_amount(text: str) -> Optional[Decimal]:
    """Return the last number in ``text`` as a Decimal rounded to cents.

    Handles "1,250.00", "1.250,00", "509,20", "$2,430.00" and labels that
    contain other numbers, such as "VAT (20%): 166.00".
    """
    matches = _NUMBER.findall(text.replace(" ", ""))
    if not matches:
        return None
    s = matches[-1].rstrip(".,")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):  # 1.250,00
            s = s.replace(".", "").replace(",", ".")
        else:  # 1,250.00
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        if len(tail) == 2 and s.count(",") == 1:  # 509,20
            s = head + "." + tail
        else:  # 130,000
            s = s.replace(",", "")
    try:
        return Decimal(s).quantize(CENT)
    except InvalidOperation:
        return None


_ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_NUMERIC_DATE = re.compile(r"\b(\d{1,2})[/.](\d{1,2})[/.](\d{4})\b")
_NAMED_DATES = [
    (re.compile(r"[A-Za-z]{3,9}\.? \d{1,2},? \d{4}"), ("%B %d, %Y", "%b %d, %Y", "%B %d %Y", "%b %d %Y")),
    (re.compile(r"\d{1,2} [A-Za-z]{3,9}\.? \d{4}"), ("%d %B %Y", "%d %b %Y")),
]
_ORDINAL = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)\b", re.IGNORECASE)


def _numeric_date(a: int, b: int, year: int, day_first: bool) -> Optional[date]:
    """Pick day and month for "a/b/year".

    If one side is above 12 it has to be the day, so "03/14/2026" and
    "14/03/2026" both give 14 March. Only when both could be a month does
    ``day_first`` decide.
    """
    if a > 12 >= b:
        day, month = a, b
    elif b > 12 >= a:
        day, month = b, a
    elif day_first:
        day, month = a, b
    else:
        day, month = b, a
    try:
        return date(year, month, day)
    except ValueError:  # 31/02, 13/13 and so on
        return None


def parse_date(text: str, day_first: bool = True) -> Optional[date]:
    """Parse the first date in ``text``.

    Handles ISO dates, numeric dates with / or . separators, month names and
    ordinals ("14th March 2026", "March 22nd, 2026"). An ambiguous numeric
    date such as 03/04/2026 is read day-first unless ``day_first`` is False.
    """
    text = _ORDINAL.sub(r"\1", text)

    m = _ISO_DATE.search(text)
    if m:
        try:
            return datetime.strptime(m.group(0), "%Y-%m-%d").date()
        except ValueError:
            pass

    m = _NUMERIC_DATE.search(text)
    if m:
        found = _numeric_date(int(m.group(1)), int(m.group(2)), int(m.group(3)), day_first)
        if found is not None:
            return found

    for pattern, formats in _NAMED_DATES:
        m = pattern.search(text)
        if not m:
            continue
        raw = m.group(0).replace(".", "")
        for fmt in formats:
            try:
                return datetime.strptime(raw, fmt).date()
            except ValueError:
                pass
    return None


# ------------------------------------------------------------- extraction

def _label(words: str) -> re.Pattern[str]:
    return re.compile(r"^\s*(?:" + words + r")(?![A-Za-z])", re.IGNORECASE)


# Checked in this order; a line is used for at most one field.
_LABELS = [
    ("invoice_number", _label(r"invoice\s*(?:no\.?|number|#)|inv\.?\s*(?:no\.?|#)|bill\s*no\.?")),
    ("invoice_date", _label(r"invoice\s*date|date\s*of\s*issue|issue\s*date|dated|date")),
    ("supplier", _label(r"from|supplier|vendor|seller|billed\s*by")),
    ("subtotal", _label(r"sub\s*-?\s*total|net\s*total|net\s*amount")),
    ("total", _label(r"grand\s*total|total\s*due|amount\s*due|balance\s*due|total")),
    ("tax", _label(r"vat|gst|sales\s*tax|tax")),
]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-/]*")
_CURRENCY_CODE = re.compile(r"\b(USD|EUR|GBP|PKR|AED|SAR|INR|CAD|AUD)\b")
_CURRENCY_SYMBOL = {"$": "USD", "€": "EUR", "£": "GBP"}
_COLUMNS = re.compile(r"\s{2,}|\s*\|\s*")
_QUANTITY = re.compile(r"^\d+(?:\.\d+)?$")


def _currency(text: str) -> Optional[str]:
    m = _CURRENCY_CODE.search(text)
    if m:
        return m.group(1)
    for symbol, code in _CURRENCY_SYMBOL.items():
        if symbol in text:
            return code
    return None


def _line_item(line: str) -> Optional[LineItem]:
    parts = [p for p in _COLUMNS.split(line.strip()) if p]
    if len(parts) != 4 or not _QUANTITY.match(parts[1]):
        return None
    price, amount = parse_amount(parts[2]), parse_amount(parts[3])
    if price is None or amount is None:
        return None
    return LineItem(parts[0], Decimal(parts[1]), price, amount)


class RegexExtractor:
    """Rule-based baseline: labelled lines, a simple table reader, currency hints.

    Pass ``day_first=False`` for suppliers known to write US-style dates, so
    an ambiguous 03/04/2026 reads as 4 March instead of 3 April.
    """

    def __init__(self, day_first: bool = True):
        self.day_first = day_first

    def __call__(self, text: str) -> Invoice:
        inv = Invoice()
        total_line = ""
        lines = text.splitlines()

        for line in lines:
            item = _line_item(line)
            if item is not None:
                inv.line_items.append(item)
                continue
            for name, pattern in _LABELS:
                m = pattern.match(line)
                if not m:
                    continue
                if getattr(inv, name) is None:
                    rest = line[m.end():]
                    value = self._value(name, rest)
                    if value is not None:
                        setattr(inv, name, value)
                        if name == "total":
                            total_line = line
                break

        if inv.supplier is None:
            inv.supplier = self._first_heading(lines)
        inv.currency = _currency(total_line) or _currency(text)
        return inv

    def _value(self, name: str, rest: str):
        if name == "invoice_number":
            m = _ID.match(rest.lstrip(" \t:#.-"))
            return m.group(0) if m else None
        if name == "invoice_date":
            return parse_date(rest, self.day_first)
        if name == "supplier":
            value = rest.strip(" \t:-")
            return value or None
        return parse_amount(rest)

    @staticmethod
    def _first_heading(lines: Iterable[str]) -> Optional[str]:
        for line in lines:
            s = line.strip()
            if not s or "invoice" in s.lower():
                continue
            if any(p.match(s) for _, p in _LABELS):
                continue
            return s
        return None


# ------------------------------------------------- arithmetic and checks

def fill_derivable(inv: Invoice) -> list[str]:
    """Fill missing money fields that plain arithmetic can recover.

    Returns the names of the fields it filled (also kept in ``inv.derived``).
    """
    filled = []
    if inv.subtotal is None and inv.line_items:
        inv.subtotal = sum((li.amount for li in inv.line_items), Decimal("0")).quantize(CENT)
        filled.append("subtotal")
    if inv.total is None and inv.subtotal is not None and inv.tax is not None:
        inv.total = (inv.subtotal + inv.tax).quantize(CENT)
        filled.append("total")
    if inv.tax is None and inv.subtotal is not None and inv.total is not None:
        inv.tax = (inv.total - inv.subtotal).quantize(CENT)
        filled.append("tax")
    if inv.subtotal is None and inv.total is not None and inv.tax is not None:
        inv.subtotal = (inv.total - inv.tax).quantize(CENT)
        filled.append("subtotal")
    inv.derived.extend(filled)
    return filled


def validate(inv: Invoice, tolerance: Decimal = CENT) -> list[str]:
    """Return human-readable problems. An empty list means it reconciles."""
    issues = [f"missing {name}" for name in REQUIRED if getattr(inv, name) is None]
    for i, li in enumerate(inv.line_items, start=1):
        expected = li.quantity * li.unit_price
        if abs(expected - li.amount) > tolerance:
            issues.append(f"line {i}: {li.quantity} x {li.unit_price} = {expected.quantize(CENT)}, document says {li.amount}")
    if inv.line_items and inv.subtotal is not None:
        lines_sum = sum((li.amount for li in inv.line_items), Decimal("0"))
        if abs(lines_sum - inv.subtotal) > tolerance:
            issues.append(f"line items add up to {lines_sum}, subtotal says {inv.subtotal}")
    if inv.subtotal is not None and inv.tax is not None and inv.total is not None:
        if abs(inv.subtotal + inv.tax - inv.total) > tolerance:
            issues.append(f"{inv.subtotal} + {inv.tax} != total {inv.total}")
    return issues


# ------------------------------------------------------------- evaluation

def _normalise(name: str, value):
    if value is None:
        return None
    if name in ("subtotal", "tax", "total"):
        return Decimal(str(value)).quantize(CENT)
    if name == "invoice_date":
        return value if isinstance(value, date) else date.fromisoformat(str(value))
    return " ".join(str(value).split()).casefold()


def score(predicted: Invoice, expected: dict) -> dict[str, bool]:
    """Field-by-field comparison against the labelled answer."""
    return {
        name: _normalise(name, getattr(predicted, name)) == _normalise(name, expected.get(name))
        for name in FIELDS
    }


@dataclass
class Report:
    documents: int
    field_accuracy: dict[str, float]
    overall: float
    needs_review: int
    misses: list[str]


def evaluate(extractor: Extractor, samples: list[dict], derive: bool = True) -> Report:
    correct = {name: 0 for name in FIELDS}
    review = 0
    misses = []
    for sample in samples:
        inv = extractor(sample["text"])
        if derive:
            fill_derivable(inv)
        if validate(inv):
            review += 1
        for name, ok in score(inv, sample["expected"]).items():
            if ok:
                correct[name] += 1
            else:
                misses.append(f"{sample['id']}.{name}")
    n = len(samples)
    per_field = {name: correct[name] / n for name in FIELDS}
    overall = sum(correct.values()) / (n * len(FIELDS))
    return Report(n, per_field, overall, review, misses)
