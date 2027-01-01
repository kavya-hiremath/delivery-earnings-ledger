# Delivery Earnings and Payment Ledger System

### A Unified Digital Ledger for Delivery Earnings and Payments

A full-stack web application developed as an academic mini-project to simplify delivery management, earnings calculation, payment tracking and financial record management.

The system provides separate portals for administrators and delivery partners, ensuring organized operations, transparent financial records and controlled access to information.

## 🚀 Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | HTML5, CSS3, Bootstrap 5, JavaScript |
| Charts | Chart.js |
| Backend | Python 3.11+, Flask |
| Architecture | Flask Blueprints |
| ORM | Flask-SQLAlchemy |
| Migrations | Flask-Migrate |
| Forms & Security | Flask-WTF |
| Database | MySQL 8.0.16+ / XAMPP MariaDB 10.4+ |
| PDF Reports | ReportLab |

## ✨ Key Features

### 1. Authentication and Security
- Username and email-based login.
- Secure scrypt password hashing.
- CSRF protection and session management.
- Login attempt throttling.
- Role-based access control.
- Separate administrator and partner access.

### 2. Administrator Dashboard
- Live financial KPI cards.
- Daily delivery activity charts.
- Monthly earnings and payment charts.
- Date-based filters.
- Pending approval management.
- Recent transaction overview.

### 3. Delivery Partner Management
- Unique delivery partner IDs.
- Partner account creation and management.
- Search and filtering.
- Profile summaries.
- Safe account deactivation.

### 4. Delivery Rate Management
- Default delivery rates.
- Partner-specific delivery rates.
- Effective-date-based rate management.
- Historical rate records.

### 5. Delivery Records
- Delivery record management.
- Automatic earnings calculation.
- Pending, approved, rejected and voided statuses.
- Rejection reasons.
- Controlled transaction reversals.

### 6. Earnings and Adjustments
- Earnings management.
- Incentive management.
- Deductions and adjustments.
- Approval-based financial updates.
- Accurate net earnings calculation.

### 7. Payments and Receipts
- Payment recording through Cash, UPI, Bank Transfer and Other.
- Printable payment receipts.
- Duplicate payment protection.
- Overpayment prevention.
- Traceable payment reversals.

*Note: The application records payment information; it does not perform actual money transfers.*

### 8. Financial Ledger and Reconciliation
- Individual delivery partner ledgers.
- Credit and debit transaction tracking.
- Running balance calculation.
- Source-linked financial records.
- Automated reconciliation checks.

### 9. Reports and Exports
- Eight data-driven reports.
- Date and other report filters.
- Printable reports.
- CSV export with formula-safety handling.
- PDF report generation using ReportLab.

### 10. Delivery Partner Portal
- Isolated partner accounts.
- Individual earnings information.
- Payment history.
- Financial ledger access.
- Server-side authorization to prevent access to another partner's information.

### 11. Demo Data Management
- Optional demo data generation.
- Demo records marked using `is_demo=True`.
- Dedicated commands to add and remove demo data.

## 🗄️ Database Requirements

**Primary target:** MySQL 8.0.16+

**Compatible option:** XAMPP MariaDB 10.4+

The application uses InnoDB and `utf8mb4` encoding.

Database compatibility and complete testing should be verified on the selected local database server before final deployment.

See `docs/DATABASE_COMPATIBILITY.md` for additional information.

## 💻 Installation and Setup

### Prerequisites

- Python 3.11 or higher.
- MySQL 8.0.16+ or compatible XAMPP MariaDB.
- XAMPP Control Panel (if using MariaDB).
- Google Chrome or another modern browser.

### Windows Installation

**Step 1: Extract the project**

Extract the project ZIP into a folder, for example:

`C:\delivery_ledger`

**Step 2: Start the database**

Start MySQL or start MySQL from the XAMPP Control Panel.

**Step 3: Create the database**

Execute:

`database/01_create_database.sql`

Use phpMyAdmin or MySQL Workbench.

**Step 4: Configure the application**

Double-click `setup.bat`.

The setup script prepares the virtual environment, installs dependencies, creates the local environment configuration and performs the configured database setup.

Check your `.env` configuration before running database commands.

**Step 5: Activate the virtual environment**

Open Command Prompt inside the project folder and execute:

```bat
venv\Scripts\activate.bat
```

**Step 6: Create the administrator account**

```bash
flask create-admin
```

**Step 7: Run database tests and migrations**

```bash
flask test-db
flask db upgrade
pytest
```

**Step 8: Start the application**

Double-click:

`run.bat`

Open the application in your browser:

`http://127.0.0.1:5000`

## 📁 Project Structure

```text
delivery-earnings-ledger/
│
├── app/
├── database/
├── docs/
├── migrations/
├── scripts/
├── tests/
│
├── .env.example
├── .gitignore
├── README.md
├── requirements.txt
├── setup.bat
├── run.bat
├── backup_db.bat
└── restore_db.bat
```

## 📚 Documentation

Additional project documentation is available in the `docs/` directory:

- `WINDOWS_SETUP_GUIDE.md`
- `BACKUP_AND_RESTORE.md`
- `DATABASE_COMPATIBILITY.md`
- `TESTING_GUIDE.md`

## ⚠️ Verification Notice

This project was authored in a cloud workspace without an active MySQL 8 or MariaDB database server.

Therefore, database compatibility and full application functionality must be verified in the local environment by running the database migration and test commands.

## 🔐 Security Notice

- Never upload actual database passwords or secret keys.
- Keep your `.env` file private.
- Use `.env.example` for configuration documentation.
- Do not publish real user or financial records.

## 🎓 Project Information

**Project:** Delivery Earnings and Payment Ledger System

**Project Type:** Academic Mini-Project

**Category:** Full-Stack Web Application

**Purpose:** Delivery management, earnings calculation and payment tracking.

---

*Developed for academic learning and practical application of full-stack web development concepts.*
- `docs/TESTING_GUIDE.md`
## 📸 Application Screenshots

### Admin Login
![Admin Login](screenshots/admin_login.png)

### Partner Login
![Partner Login](screenshots/partner_login.png)

### Admin Dashboard
![Admin Dashboard](screenshots/admindashboard.png)

### Partner Dashboard
![Partner Dashboard](screenshots/partner_dashboard.png)
