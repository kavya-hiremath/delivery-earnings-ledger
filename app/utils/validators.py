"""Pure server-side input validation and safe CSV output helpers."""

import re
from decimal import Decimal
from typing import Optional

from app.utils.money import ZERO, to_decimal

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^[0-9+\-\s()]{7,20}$")
USERNAME_REGEX = re.compile(r"^[A-Za-z0-9_.\-]{3,40}$")
FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def validate_username(username: str) -> str:
    """Validate and normalize a username."""
    clean = (username or "").strip().lower()
    if not USERNAME_REGEX.match(clean):
        raise ValueError(
            "Username must be 3-40 characters using letters, numbers, '.', '_', or '-'."
        )
    return clean


def validate_email(email: str) -> str:
    """Validate and normalize an email address."""
    clean = (email or "").strip().lower()
    if not clean or len(clean) > 120 or not EMAIL_REGEX.match(clean):
        raise ValueError("Please enter a valid email address.")
    return clean


def validate_phone(phone: str) -> str:
    """Validate phone number characters and length."""
    clean = (phone or "").strip()
    if not PHONE_REGEX.match(clean):
        raise ValueError("Please enter a valid phone number (7-20 digits/symbols).")
    return clean


def validate_password_strength(password: str) -> None:
    """Ensure passwords meet reasonable academic/business minimum security."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise ValueError("Password must contain at least one letter and one number.")


def validate_positive_amount(raw: str, field_label: str = "Amount") -> Decimal:
    """Parse and require a strictly positive (> 0.00) Decimal amount."""
    amount = to_decimal(raw)
    if amount <= ZERO:
        raise ValueError(f"{field_label} must be greater than ₹0.00.")
    if amount > Decimal("99999999.99"):
        raise ValueError(f"{field_label} exceeds maximum allowed limit.")
    return amount


def validate_non_negative_amount(raw: str, field_label: str = "Amount") -> Decimal:
    """Parse and require a non-negative (>= 0.00) Decimal amount."""
    amount = to_decimal(raw)
    if amount < ZERO:
        raise ValueError(f"{field_label} cannot be negative.")
    if amount > Decimal("99999999.99"):
        raise ValueError(f"{field_label} exceeds maximum allowed limit.")
    return amount


def validate_positive_int(raw: str, field_label: str = "Count") -> int:
    """Parse and require a strictly positive whole integer."""
    text = str(raw or "").strip()
    if not text.isdigit():
        raise ValueError(f"{field_label} must be a positive whole number.")
    value = int(text)
    if value <= 0:
        raise ValueError(f"{field_label} must be greater than zero.")
    if value > 100000:
        raise ValueError(f"{field_label} looks unreasonably large (max 100,000).")
    return value


def validate_required_text(raw: Optional[str], field_label: str, max_len: int = 255) -> str:
    """Require non-empty trimmed text within max_len."""
    clean = (raw or "").strip()
    if not clean:
        raise ValueError(f"{field_label} is required.")
    if len(clean) > max_len:
        raise ValueError(f"{field_label} cannot exceed {max_len} characters.")
    return clean


def sanitize_csv_cell(value: object) -> str:
    """Defend CSV exports against spreadsheet formula injection."""
    text = "" if value is None else str(value)
    if text.startswith(FORMULA_PREFIXES):
        return "'" + text
    return text
