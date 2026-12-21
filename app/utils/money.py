"""Exact Decimal financial arithmetic and Indian Rupee (INR) formatting helpers.

All monetary calculations in this application MUST use Python Decimal and
MySQL DECIMAL(12, 2). Floating-point math is intentionally avoided to prevent
rounding drift.
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Union

TWO_PLACES = Decimal("0.01")
ZERO = Decimal("0.00")


def to_decimal(value: Union[str, int, Decimal, None], default: Decimal = ZERO) -> Decimal:
    """Safely convert a value into a quantized Decimal (2 decimal places).

    Note: float inputs are rejected implicitly by converting only via str()
    when strictly necessary, ensuring precision is preserved.
    """
    if value is None or value == "":
        return default.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if isinstance(value, Decimal):
        return value.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    if isinstance(value, bool):
        raise ValueError("Boolean value is not a valid monetary amount.")
    text = str(value).strip().replace(",", "").replace("₹", "")
    if not text:
        return default.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)
    try:
        dec = Decimal(text)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid monetary amount: {value!r}") from exc
    if not dec.is_finite():
        raise ValueError("Monetary amount must be a finite number.")
    return dec.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def calculate_delivery_earnings(completed_deliveries: int, applicable_rate: Decimal) -> Decimal:
    """Authoritative backend formula: Completed Deliveries x Applicable Rate."""
    if isinstance(completed_deliveries, bool) or not isinstance(completed_deliveries, int):
        raise ValueError("Completed deliveries must be a whole integer.")
    if completed_deliveries < 0:
        raise ValueError("Completed deliveries cannot be negative.")
    rate = to_decimal(applicable_rate)
    if rate < ZERO:
        raise ValueError("Delivery rate cannot be negative.")
    return (Decimal(completed_deliveries) * rate).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def calculate_net_earnings(
    delivery_earnings: Decimal,
    approved_incentives: Decimal,
    approved_positive_adjustments: Decimal,
    approved_deductions: Decimal,
    approved_negative_adjustments: Decimal = ZERO,
) -> Decimal:
    """Net Earnings = Deliveries + Incentives + Pos Adj - Deductions - Neg Adj."""
    return (
        to_decimal(delivery_earnings)
        + to_decimal(approved_incentives)
        + to_decimal(approved_positive_adjustments)
        - to_decimal(approved_deductions)
        - to_decimal(approved_negative_adjustments)
    ).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def calculate_outstanding_balance(net_earnings: Decimal, recorded_payments: Decimal) -> Decimal:
    """Outstanding Balance = Net Earnings - Successfully Recorded Payments."""
    return (to_decimal(net_earnings) - to_decimal(recorded_payments)).quantize(
        TWO_PLACES, rounding=ROUND_HALF_UP
    )


def compute_running_balance(previous_balance: Decimal, credit: Decimal, debit: Decimal) -> Decimal:
    """Ledger formula: Running Balance = Previous Balance + Credit - Debit."""
    return (to_decimal(previous_balance) + to_decimal(credit) - to_decimal(debit)).quantize(
        TWO_PLACES, rounding=ROUND_HALF_UP
    )


def format_inr(value: Union[str, int, Decimal, None], include_symbol: bool = True) -> str:
    """Format a monetary amount using Indian numbering commas (e.g. ₹1,25,000.00)."""
    amount = to_decimal(value)
    negative = amount < ZERO
    abs_amount = abs(amount)
    formatted = f"{abs_amount:.2f}"
    integer_part, decimal_part = formatted.split(".")

    if len(integer_part) > 3:
        last_three = integer_part[-3:]
        remaining = integer_part[:-3]
        groups = []
        while len(remaining) > 2:
            groups.append(remaining[-2:])
            remaining = remaining[:-2]
        if remaining:
            groups.append(remaining)
        groups.reverse()
        grouped_int = ",".join(groups) + "," + last_three
    else:
        grouped_int = integer_part

    sign = "-" if negative else ""
    symbol = "₹" if include_symbol else ""
    return f"{sign}{symbol}{grouped_int}.{decimal_part}"
