"""Standalone stdlib unit tests for pure financial math, date formatting, and validators.

Can be executed in ANY Python 3.11+ environment (zero Flask or MySQL required):
    python3 -m unittest tests/test_pure_logic.py -v
"""

import importlib.util
import pathlib
import sys
import types
import unittest
from datetime import date
from decimal import Decimal

_ROOT = pathlib.Path(__file__).resolve().parent.parent
_UTILS_DIR = _ROOT / "app" / "utils"


def _load_pure_module(module_name: str, filename: str):
    spec = importlib.util.spec_from_file_location(module_name, _UTILS_DIR / filename)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = mod
    spec.loader.exec_module(mod)
    return mod


if "app" not in sys.modules:
    _app_pkg = types.ModuleType("app")
    _app_pkg.__path__ = [str(_ROOT / "app")]
    sys.modules["app"] = _app_pkg
if "app.utils" not in sys.modules:
    _utils_pkg = types.ModuleType("app.utils")
    _utils_pkg.__path__ = [str(_UTILS_DIR)]
    sys.modules["app.utils"] = _utils_pkg

_money = _load_pure_module("app.utils.money", "money.py")
_dates = _load_pure_module("app.utils.dates", "dates.py")
_validators = _load_pure_module("app.utils.validators", "validators.py")

format_date_in = _dates.format_date_in
month_bounds = _dates.month_bounds
parse_date_input = _dates.parse_date_input
calculate_delivery_earnings = _money.calculate_delivery_earnings
calculate_net_earnings = _money.calculate_net_earnings
calculate_outstanding_balance = _money.calculate_outstanding_balance
compute_running_balance = _money.compute_running_balance
format_inr = _money.format_inr
to_decimal = _money.to_decimal
sanitize_csv_cell = _validators.sanitize_csv_cell
validate_email = _validators.validate_email
validate_password_strength = _validators.validate_password_strength
validate_phone = _validators.validate_phone
validate_positive_amount = _validators.validate_positive_amount
validate_positive_int = _validators.validate_positive_int
validate_username = _validators.validate_username


class TestPureFinancialMath(unittest.TestCase):
    def test_delivery_earnings_exact_decimal(self):
        self.assertEqual(calculate_delivery_earnings(100, Decimal("30.00")), Decimal("3000.00"))
        self.assertEqual(calculate_delivery_earnings(33, Decimal("12.345")), Decimal("407.55"))

    def test_rejects_negative_and_bool_inputs(self):
        with self.assertRaises(ValueError):
            calculate_delivery_earnings(-5, Decimal("30.00"))
        with self.assertRaises(ValueError):
            calculate_delivery_earnings(10, Decimal("-1.00"))
        with self.assertRaises(ValueError):
            calculate_delivery_earnings(True, Decimal("30.00"))
        with self.assertRaises(ValueError):
            to_decimal(True)

    def test_net_earnings_and_outstanding_balance(self):
        net = calculate_net_earnings(
            delivery_earnings=Decimal("3000.00"),
            approved_incentives=Decimal("500.00"),
            approved_positive_adjustments=Decimal("100.00"),
            approved_deductions=Decimal("250.00"),
            approved_negative_adjustments=Decimal("50.00"),
        )
        self.assertEqual(net, Decimal("3300.00"))
        self.assertEqual(calculate_outstanding_balance(net, Decimal("1500.00")), Decimal("1800.00"))

    def test_ledger_running_balance(self):
        b1 = compute_running_balance(Decimal("0.00"), Decimal("3000.00"), Decimal("0.00"))
        b2 = compute_running_balance(b1, Decimal("500.00"), Decimal("0.00"))
        b3 = compute_running_balance(b2, Decimal("0.00"), Decimal("200.00"))
        b4 = compute_running_balance(b3, Decimal("0.00"), Decimal("1500.00"))
        self.assertEqual(b4, Decimal("1800.00"))

    def test_indian_currency_formatting(self):
        self.assertEqual(format_inr(Decimal("0")), "₹0.00")
        self.assertEqual(format_inr(Decimal("999.5")), "₹999.50")
        self.assertEqual(format_inr(Decimal("125000")), "₹1,25,000.00")
        self.assertEqual(format_inr(Decimal("-1234567.89")), "-₹12,34,567.89")


class TestDatesAndValidators(unittest.TestCase):
    def test_date_parsing_and_indian_format(self):
        d = parse_date_input("2026-12-21")
        self.assertEqual(d, date(2026, 12, 21))
        self.assertEqual(format_date_in(d), "21-12-2026")
        self.assertEqual(parse_date_input("21-12-2026"), date(2026, 12, 21))
        self.assertEqual(month_bounds(2026, 12), (date(2026, 12, 1), date(2026, 12, 31)))

    def test_validators(self):
        self.assertEqual(validate_username("Partner_01"), "partner_01")
        self.assertEqual(validate_email("Rider@Example.com"), "rider@example.com")
        self.assertEqual(validate_phone("+91 98765-43210"), "+91 98765-43210")
        validate_password_strength("Secure123")
        with self.assertRaises(ValueError):
            validate_password_strength("short1")
        with self.assertRaises(ValueError):
            validate_positive_amount("0.00")
        with self.assertRaises(ValueError):
            validate_positive_int("0")

    def test_csv_formula_injection_defense(self):
        self.assertEqual(sanitize_csv_cell("=SUM(A1:A2)"), "'=SUM(A1:A2)")
        self.assertEqual(sanitize_csv_cell("+cmd"), "'+cmd")
        self.assertEqual(sanitize_csv_cell("Ravi Kumar"), "Ravi Kumar")


if __name__ == "__main__":
    unittest.main()
