"""Names, dates and amounts as they appear in the letter."""
import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

NBSP = "\u00a0"
_DATE_FORMATS = ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y")


def full_name(value):
    """'  JANA  nováková-malá ' -> 'Jana Nováková-Malá'"""
    return " ".join("-".join(part.capitalize() for part in word.split("-")) for word in str(value or "").split())


def folder_name(value):
    """'Jana Ukázková' -> 'Ukázková Jana'; never more than one path part."""
    words = full_name(re.sub(r"[^\w\s-]", " ", str(value or ""))).split()
    return " ".join(words[-1:] + words[:-1]) or "Bez jména"


def parse_date(value):
    compact = re.sub(r"\s", "", str(value or ""))
    for pattern in _DATE_FORMATS:
        try:
            return datetime.strptime(compact, pattern).date()
        except ValueError:
            continue
    return None


def czech_date(value):
    """'23. 6. 2025' with spaces that never wrap, or "" for an invalid date."""
    parsed = value if isinstance(value, date) else parse_date(value)
    return f"{parsed.day}.{NBSP}{parsed.month}.{NBSP}{parsed.year}" if parsed else ""


def parse_amount(value):
    """A non-negative Decimal, or None. '12 340', '12340.50' and '12340,50' are all fine."""
    text = re.sub(r"\s|Kč", "", str(value if value is not None else "")).replace(",", ".")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    return amount if amount.is_finite() and amount >= 0 else None


def czech_amount(value):
    """'12 340,00', or "" for something that is not an amount."""
    amount = parse_amount(value)
    return "" if amount is None else f"{amount:,.2f}".replace(",", NBSP).replace(".", ",")
