# Delivery Earnings and Payment Ledger System

> **Subtitle:** A Unified Digital Ledger for Delivery Earnings and Payment (Academic BCA Mini-Project)

A complete, modular, full-stack web application built strictly with:

- **Frontend:** HTML5, CSS3, Bootstrap 5, Vanilla JavaScript, Chart.js
- **Backend:** Python 3.11+, Flask, Flask Blueprints, Flask-SQLAlchemy, Flask-Migrate, Flask-WTF
- **Database:** MySQL 8.0.16+ (primary official target, InnoDB, `utf8mb4`); SQL syntax also prepared for XAMPP MariaDB 10.4+ (see `docs/DATABASE_COMPATIBILITY.md`)

---

## Key Modules Included

1. **Authentication & Security:** Username/email login, salted `scrypt` password hashes, show/hide toggle, session expiry, login attempt throttling, CSRF tokens, strict backend RBAC (`admin` and `partner`). No hardcoded passwords and no public admin registration.
2. **Admin Dashboard:** 8 live MySQL KPI cards, Chart.js daily delivery activity and monthly earnings vs. payments charts, date/scope filters, pending approval queues, and recent transactions.
3. **Delivery Partner Management:** Unique `DP-1001` IDs, login credentials, edit/search/filter, profile summary, and safe deactivation (never deleting partners with financial history).
4. **Delivery Rate Management:** Default and partner-specific rates with effective dates and immutable history.
5. **Delivery Records:** Backend-only `Decimal` calculation (`Deliveries × Frozen Rate`), pending/approved/rejected/voided workflow, rejection reason, and controlled reversal voiding.
6. **Earnings, Incentives, Deductions & Adjustments:** Full approval lifecycle; only approved items affect Net Earnings and partner balances.
7. **Payments & Printable Receipts:** Cash/UPI/Bank Transfer/Other recording (no real money transfer), idempotency token, row-level locking (`SELECT ... FOR UPDATE`), overpayment blocking, traceable reversals, and printable receipts.
8. **Individual Financial Ledger & Reconciliation:** Authoritative credit/debit running balance linked to source records, unique posting constraint, and automated reconciliation check.
9. **Reports & Exports:** 8 real-data reports with filters, print view, formula-safe **CSV download**, and ReportLab **PDF download**.
10. **Isolated Partner Portal:** Strict server-side `partner_id` isolation preventing URL-tampering access to any other partner's data.
11. **Optional Isolated Demo Data:** Run `flask seed-demo` (`is_demo=True` across all tables) and remove cleanly anytime with `flask clear-demo`.

---

## Officially Targeted Database Version

- **Primary Official Target:** **MySQL 8.0.16+** (`InnoDB`, `utf8mb4_unicode_ci`)
- **Compatible Option:** **XAMPP MariaDB 10.4+** (uses compatible InnoDB / `DECIMAL(12,2)` / `CHECK` syntax)
- **Honest Verification Notice:** This package was authored inside a cloud workspace without a running MySQL 8 or MariaDB server. Before using in production or submitting your final viva demo, execute `flask test-db`, `flask db upgrade`, and `pytest` on your chosen database server (see `docs/DATABASE_COMPATIBILITY.md`).

---

## Quick Start on Windows

1. Extract this ZIP to a folder such as `C:\delivery_ledger`.
2. Start **MySQL 8.0** (or click **Start** beside MySQL in **XAMPP Control Panel**).
3. Run `database/01_create_database.sql` in phpMyAdmin or MySQL Workbench.
4. Double-click **`setup.bat`** (creates `venv`, installs `requirements.txt`, copies `.env.example` to `.env`, tests MySQL, and runs `flask db upgrade`).
5. Activate the environment and create your first Administrator account:
   ```bat
   call venv\Scripts\activate.bat
   flask create-admin
   ```
6. *(Optional)* Load clearly separated demo data:
   ```bat
   flask seed-demo
   ```
7. Double-click **`run.bat`** and open **`http://127.0.0.1:5000`** in Chrome.

For complete beginner walkthroughs, see:
- `docs/WINDOWS_SETUP_GUIDE.md`
- `docs/BACKUP_AND_RESTORE.md`
- `docs/DATABASE_COMPATIBILITY.md`
- `docs/TESTING_GUIDE.md`
