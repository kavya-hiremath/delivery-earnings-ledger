-- ============================================================================
-- Step 4: Database Verification & Reconciliation Queries
-- Run after initializing tables to confirm schema integrity.
-- ============================================================================

USE `delivery_ledger_db`;

SELECT VERSION() AS server_version, DATABASE() AS active_database;

SHOW TABLES;

SELECT table_name, engine, table_rows, table_collation
FROM information_schema.tables
WHERE table_schema = DATABASE()
ORDER BY table_name;

SELECT
  CONSTRAINT_NAME, TABLE_NAME, CONSTRAINT_TYPE
FROM information_schema.table_constraints
WHERE table_schema = DATABASE()
ORDER BY TABLE_NAME, CONSTRAINT_TYPE;

-- Check authoritative ledger balance per partner
SELECT
  p.partner_code,
  p.full_name,
  COALESCE(SUM(l.credit_amount), 0.00) AS total_credits,
  COALESCE(SUM(l.debit_amount), 0.00) AS total_debits,
  COALESCE(SUM(l.credit_amount) - SUM(l.debit_amount), 0.00) AS payable_balance
FROM delivery_partners p
LEFT JOIN ledger_entries l ON l.partner_id = p.id
GROUP BY p.id, p.partner_code, p.full_name
ORDER BY p.partner_code;
