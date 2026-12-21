-- ============================================================================
-- Step 1: Create Database (Primary target: MySQL 8.0+ | Compatible: MariaDB 10.4+)
-- Run this script in phpMyAdmin (SQL tab), MySQL Workbench, or mysql CLI.
-- ============================================================================

CREATE DATABASE IF NOT EXISTS `delivery_ledger_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

-- Optional separate database for running the automated pytest suite safely
CREATE DATABASE IF NOT EXISTS `delivery_ledger_test_db`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

SELECT 'Databases delivery_ledger_db and delivery_ledger_test_db are ready.' AS status;
