# Database Backup and Restore Guide (Beginner-Friendly)

Regular backups protect your financial ledger before upgrades, demos, or system changes. All scripts prompt for your MySQL password interactively—no passwords are stored in scripts.

---

## Method 1: Windows One-Click Scripts (Recommended)

### Backup
1. Confirm MySQL / XAMPP is running.
2. Double-click **`backup_db.bat`** in the project root folder.
3. Press Enter to accept defaults (`127.0.0.1`, `3306`, `delivery_ledger_db`, `root`), or type your custom values.
4. Type your MySQL password when prompted (press Enter immediately if blank in XAMPP).
5. Your timestamped SQL backup is saved inside **`backups\delivery_ledger_db_YYYYMMDD_HHMMSS.sql`**.

### Restore
> **Warning:** Restoring replaces tables in the target database. Take a fresh backup first!

1. Double-click **`restore_db.bat`**.
2. Review the list of `.sql` files shown from `backups\`.
3. Type the exact path (for example `backups\delivery_ledger_db_20261221_101500.sql`).
4. Type **`RESTORE`** (all caps) when asked to confirm.
5. After restore completes, verify every partner ledger balance:
   ```bat
   call venv\Scripts\activate.bat
   flask reconcile
   ```

---

## Method 2: Exact Manual Windows Commands

If you prefer running commands directly inside Command Prompt:

```bat
:: Backup (MySQL Community Server 8.0)
"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe" -h 127.0.0.1 -P 3306 -u root -p --single-transaction --routines --triggers delivery_ledger_db > backups\backup.sql

:: Backup (XAMPP MariaDB)
"C:\xampp\mysql\bin\mysqldump.exe" -h 127.0.0.1 -P 3306 -u root -p --single-transaction --routines --triggers delivery_ledger_db > backups\backup.sql

:: Restore into delivery_ledger_db
"C:\xampp\mysql\bin\mysql.exe" -h 127.0.0.1 -P 3306 -u root -p delivery_ledger_db < backups\backup.sql
```

---

## Method 3: phpMyAdmin (GUI — XAMPP)

- **Backup:** Open `http://localhost/phpmyadmin` → Select `delivery_ledger_db` → **Export** → **Quick** → Format: **SQL** → **Export**.
- **Restore:** Select `delivery_ledger_db` → **Import** → **Choose File** (`.sql`) → **Import**.

---

## Method 4: Linux / macOS

```bash
chmod +x scripts/backup_restore.sh
./scripts/backup_restore.sh backup delivery_ledger_db root 127.0.0.1 3306
./scripts/backup_restore.sh restore backups/delivery_ledger_db_YYYYMMDD_HHMMSS.sql delivery_ledger_db root 127.0.0.1 3306
```

---

## Post-Restore Integrity Checklist

1. Run `flask test-db` to confirm connectivity.
2. Run `flask reconcile` to confirm `Diff: ₹0.00` for every partner ledger.
3. Log in as Administrator and verify recent deliveries, payments, and audit logs.
