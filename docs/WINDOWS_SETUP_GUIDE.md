# Beginner-Friendly Windows Setup Guide

Follow every step below in exact order. Every command can be copied and pasted directly into the VS Code terminal (Command Prompt / `cmd`).

> **Note on Visual Guides:** The diagrams inside `docs/images/` are clearly labeled **visual reference illustrations** (not live OS screenshots), created to help you recognize where each button, setting, and terminal command belongs.

---

## Step 1: Install Python (3.11 or newer)

1. Visit `https://www.python.org/downloads/` and download the latest Python 3.11 or 3.12 Windows installer.
2. Run the installer.
3. **CRITICAL:** Check the box **"Add python.exe to PATH"** at the bottom before clicking **Install Now**.
4. Verify installation in Command Prompt:
   ```bat
   python --version
   pip --version
   ```
   Expected output: `Python 3.11.x` (or newer) and `pip 24.x`.

---

## Step 2: Install and Start MySQL (Choose Option A OR Option B)

### Option A: XAMPP MySQL / MariaDB (Easiest for Beginners)
1. Download XAMPP from `https://www.apachefriends.org/`.
2. Install using default options (`C:\xampp`).
3. Open **XAMPP Control Panel**.
4. Click **Start** beside **Apache** (needed only for phpMyAdmin) and **MySQL**.
5. Wait until **MySQL** turns green and shows port `3306`.

![XAMPP MySQL Startup Reference](images/01_xampp_mysql_startup.svg)

### Option B: MySQL Community Server 8.0+ (Primary Official Target)
1. Download **MySQL Installer for Windows** from `https://dev.mysql.com/downloads/installer/`.
2. Install **MySQL Server 8.0** and **MySQL Workbench**.
3. During setup, set a strong **root password** and write it down safely.
4. Keep port `3306` and leave **"Start MySQL Server at System Startup"** checked.

---

## Step 3: Create the Database

### Using phpMyAdmin (XAMPP)
1. Open Chrome and visit `http://localhost/phpmyadmin`.
2. Click the **SQL** tab at the top.
3. Open `database/01_create_database.sql` in Notepad/VS Code, copy everything, paste it into the SQL box, and click **Go**.
4. Refresh the left sidebar — you will see `delivery_ledger_db` and `delivery_ledger_test_db`.

### Using MySQL Workbench (MySQL 8.0)
1. Connect to your local instance (`root`).
2. Click **File -> Open SQL Script...** and choose `database/01_create_database.sql`.
3. Click the lightning bolt **Execute** button.

---

## Step 4: Configure the `.env` File

1. Open the extracted project folder in **Visual Studio Code**.
2. Copy `.env.example` to a new file named **`.env`** (no extra extension).
3. Generate a random Flask secret key in the VS Code terminal:
   ```bat
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
4. Paste that output into `FLASK_SECRET_KEY=...` inside `.env`.
5. Update your database settings:
   - **XAMPP default:** `DB_USER=root` and leave `DB_PASSWORD=` blank.
   - **MySQL 8.0:** `DB_USER=root` and set `DB_PASSWORD=your_root_password`.

![Environment File Configuration Reference](images/02_env_configuration.svg)

---

## Step 5: Install Python Packages & Connect Flask to MySQL

You can simply double-click **`setup.bat`**, OR run these exact commands inside VS Code Terminal (`Terminal -> New Terminal`, pick **Command Prompt**):

```bat
python -m venv venv
call venv\Scripts\activate.bat
pip install -r requirements.txt
flask test-db
flask db upgrade
```

Expected output from `flask test-db`:
```
SUCCESS: Connected to database 'delivery_ledger_db' (Server: 8.0.xx).
```

![VS Code Terminal Setup Reference](images/03_vscode_terminal_setup.svg)

---

## Step 6: Create Your First Administrator Account (Secure)

This project contains **zero hardcoded passwords**. Create your first admin account interactively:

```bat
call venv\Scripts\activate.bat
flask create-admin
```

Enter your username, email, full name, and a password with **at least 8 characters including letters and numbers**.

### Optional: Load Isolated Demo Data (For Viva / Practice)
```bat
flask seed-demo
```
- Creates 3 sample partners (`DEMO-1001` to `DEMO-1003`), rates, deliveries, incentives, deductions, adjustments, and payouts flagged with `is_demo = 1`.
- Prints a **randomly generated demo partner password once** in the terminal so nothing is hardcoded in the ZIP.
- Remove ONLY demo data anytime (keeping real records untouched):
  ```bat
  flask clear-demo
  ```

---

## Step 7: Start the Website & Open in Chrome

Double-click **`run.bat`** (or run `python run.py` inside the activated `venv`).
Open Google Chrome and go to:

```
http://127.0.0.1:5000
```

![Browser Launch Flow Reference](images/04_browser_launch_flow.svg)

---

## Step 8: Stop the Application Safely

1. Click inside the black terminal window running Flask.
2. Press **`CTRL + C`**.
3. Wait until the prompt returns (do not force-kill while a payment is saving).
4. Optional: click **Stop** next to MySQL in XAMPP Control Panel when you finish working for the day.

---

## Common Beginner Troubleshooting

| Problem | Likely Cause | Exact Fix |
| --- | --- | --- |
| `'python' is not recognized` | Python not added to PATH | Re-run Python installer and check **Add python.exe to PATH** |
| `Can't connect to MySQL server on '127.0.0.1'` | MySQL/XAMPP is stopped | Start MySQL in XAMPP Control Panel or Windows Services (`services.msc`) |
| `Access denied for user 'root'@'localhost'` | Wrong `DB_PASSWORD` in `.env` | XAMPP uses empty password; MySQL 8 uses the password set during install |
| `Unknown database 'delivery_ledger_db'` | Database not created yet | Run `database/01_create_database.sql` in phpMyAdmin / Workbench |
| `Port 3306 already in use` | Both XAMPP and MySQL 8 running | Stop one of them or change `DB_PORT` in `.env` to match the running instance |
| `ModuleNotFoundError: No module named 'flask'` | Virtual environment not active | Run `call venv\Scripts\activate.bat` before running `flask` or `python` |
| `flask db upgrade` fails on existing tables | Tables created via `02_schema.sql` earlier | Either run on a fresh DB, or stamp the current version via `flask db stamp head` |
| PDF export shows error | ReportLab not installed | Run `pip install reportlab==4.2.5` inside `venv` |
