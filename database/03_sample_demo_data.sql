-- ============================================================================
-- Optional Demo Data Note (Zero Hardcoded Passwords Policy)
-- ============================================================================
-- To keep this archive free of hardcoded passwords and credentials,
-- sample partner accounts and financial ledger rows are seeded securely via
-- the Flask CLI command instead of plain SQL password hashes:
--
--     flask create-admin
--     flask seed-demo
--
-- `flask seed-demo` generates a random runtime password (printed once in your
-- terminal), hashes it with Werkzeug scrypt, flags every sample record with
-- `is_demo = 1`, and can be cleanly removed anytime with `flask clear-demo`.
--
-- If you only want to insert a default non-sensitive delivery rate via SQL
-- (after creating your first admin user with id = 1), you may run:
-- ============================================================================

USE `delivery_ledger_db`;

INSERT INTO `delivery_rates` (`partner_id`, `rate_amount`, `effective_from`, `notes`, `is_demo`, `created_by`)
SELECT NULL, 30.00, CURDATE(), 'Default starting delivery rate (example)', 1, `id`
FROM `users`
WHERE `role` = 'admin'
ORDER BY `id` ASC
LIMIT 1;
