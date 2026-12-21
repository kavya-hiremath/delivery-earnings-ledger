"""Date parsing and Indian DD-MM-YYYY formatting utilities."""

from datetime import date, datetime
from typing import Optional, Union


def format_date_in(value: Union[date, datetime, str, None]) -> str:
    """Format a date/datetime as DD-MM-YYYY."""
    if value is None or value == "":
        return "-"
    if isinstance(value, str):
        parsed = parse_date_input(value)
        return parsed.strftime("%d-%m-%Y") if parsed else "-"
    return value.strftime("%d-%m-%Y")


def format_datetime_in(value: Union[datetime, None]) -> str:
    """Format a datetime as DD-MM-YYYY HH:MM."""
    if value is None:
        return "-"
    return value.strftime("%d-%m-%Y %H:%M")


def parse_date_input(raw: Optional[str]) -> Optional[date]:
    """Parse YYYY-MM-DD (HTML date input) or DD-MM-YYYY cleanly."""
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Invalid date format '{raw}'. Use YYYY-MM-DD or DD-MM-YYYY.")


def month_bounds(year: int, month: int) -> tuple[date, date]:
    """Return inclusive (first_day, last_day) for a calendar month."""
    start = date(year, month, 1)
    if month == 12:
        end = date(year + 1, 1, 1)
    else:
        end = date(year, month + 1, 1)
    return start, date.fromordinal(end.toordinal() - 1)
