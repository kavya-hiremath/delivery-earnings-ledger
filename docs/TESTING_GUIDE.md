# Automated Testing Guide

## Honest Distinction: Offline Checks vs. Live MySQL Integration Tests

Because the ZIP was generated in an environment with **Python 3.11** (but **without** `pip`, Flask, PyMySQL, or a running MySQL server), tests are clearly separated into two tiers:

### Tier 1: Standalone Pure-Logic Unit Tests (Executable Anywhere with Python 3.11 Stdlib)
Runs `tests/test_pure_logic.py` with zero external packages:
```bat
python -m unittest tests/test_pure_logic.py -v
```
Covers:
- `Decimal` delivery earnings calculation (`ROUND_HALF_UP`, rejecting floats/booleans/negatives)
- Net earnings & outstanding balance equations
- Ledger running balance updates (`previous + credit - debit`)
- Indian Rupee (`₹1,25,000.00`) and `DD-MM-YYYY` formatting
- Username, email, phone, password-strength, amount, and integer validation
- CSV spreadsheet formula-injection neutralization

### Tier 2: Full Flask + MySQL Integration & E2E Tests (`pytest` — Run Locally Against MySQL)

1. Confirm `delivery_ledger_test_db` exists (`database/01_create_database.sql`).
2. Confirm `TEST_DB_*` variables in `.env` point to `delivery_ledger_test_db` (**never** your real database).
3. Run the complete automated suite:
   ```bat
   call venv\Scripts\activate.bat
   pytest
   ```

Test modules included:
- `tests/test_db_and_migrations.py` — Table creation, Alembic `upgrade`/`downgrade`, `CHECK` and `UNIQUE` constraints, `is_demo` isolation, and safe `clear-demo`.
- `tests/test_auth_and_security.py` — Valid/invalid logins, salted `scrypt` hash verification, session expiry, CSRF enforcement, brute-force throttling, and verifying no public admin registration exists.
- `tests/test_partner_isolation.py` — Explicit **URL-tampering tests** where Partner A tries to access Partner B's dashboard, deliveries, incentives, deductions, payments, printable receipts, ledger, and admin JSON APIs by altering URL IDs and query strings.
- `tests/test_finance_and_ledger.py` — Backend `Decimal` calculations, ignoring tampered frontend totals, rate-history immutability, pending/rejected exclusion, duplicate approval blocking, idempotency token protection, overpayment blocking, payment & delivery reversals, audit log checks, and balance reconciliation.
- `tests/test_reports_and_exports.py` — All 8 reports matching ledger balances, CSV download, and PDF download (ReportLab).
- `tests/test_end_to_end_workflow.py` — Single continuous flow: admin login → partner creation → delivery record & approval → earnings calculation → incentive → deduction → payment recording → ledger running balance → partner login verifying exact numbers → CSV & PDF report generation.
