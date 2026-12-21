# Database Version Support & Compatibility Matrix

## Officially Targeted Database Version

| Engine | Version | Status | Notes |
| --- | --- | --- | --- |
| **MySQL Community Server** | **8.0.16+** | **Primary Official Target** | Native `CHECK` constraint enforcement, `InnoDB` row-level locking (`SELECT ... FOR UPDATE`), `DECIMAL(12,2)`, `utf8mb4_unicode_ci` |
| **XAMPP MariaDB** | **10.4+** | **SQL-Compatible Target** | Uses standard `InnoDB`, `DECIMAL(12,2)`, `ENUM`, `FOREIGN KEY`, and `CHECK` syntax compatible with MariaDB 10.4+ |
| SQLite / MongoDB / PostgreSQL | Any | **Not Supported** | Intentionally excluded to remain strictly faithful to your MySQL project synopsis |

---

## Honest Compatibility Verification Notice

> **Important:** The build workspace where this ZIP was generated **does not contain MySQL 8 or MariaDB**. Therefore, **no live execution claim is made for either engine inside this report.**
>
> All DDL (`database/02_schema.sql`), Alembic migrations (`migrations/versions/0001_initial_schema.py`), ORM models (`app/models.py`), `CHECK` constraints, `UNIQUE` constraints, and `WITH FOR UPDATE` transaction locks were carefully authored using SQL patterns shared by **MySQL 8.0.16+** and **MariaDB 10.4+**.

### Known Differences to Verify When Testing Locally

1. **`CHECK` Constraints:** MySQL versions older than `8.0.16` parse `CHECK` constraints but silently ignore them. Use **MySQL 8.0.16+** or **MariaDB 10.4+** (backend Python validation also enforces every rule regardless).
2. **`DATE_FORMAT` & Collation:** Both MySQL 8.0 and MariaDB 10.4 support `DATE_FORMAT(col, '%Y-%m')` and `utf8mb4_unicode_ci`.
3. **Alembic Migrations:** Always test `flask db upgrade` and `flask db downgrade base` on a fresh test database (`delivery_ledger_test_db`) on your target engine before grading or deployment.

### Exact Local Compatibility Verification Checklist

Run these commands separately against **each** database engine you plan to support (e.g., MySQL 8.0 and/or XAMPP MariaDB 10.4+):

```bat
call venv\Scripts\activate.bat
flask test-db
flask db upgrade
flask db downgrade base
flask db upgrade
pytest
```

Verify the SQL diagnostic script output in `database/04_verify_database.sql`:
- All 10 tables show `ENGINE = InnoDB` and `utf8mb4_unicode_ci`.
- `information_schema.table_constraints` shows `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, and `CHECK` constraints.
- Concurrent payment tests and `flask reconcile` report `₹0.00` variance.
