-- ============================================================================
-- Step 2: Complete Normalized InnoDB Schema (10 Tables)
-- Primary target: MySQL 8.0.16+ (enforces CHECK constraints natively)
-- Compatible SQL syntax: XAMPP MariaDB 10.4+ (also enforces CHECK constraints)
-- NOTE: Verify on your exact local DB engine with `flask test-db` and `pytest`.
-- ============================================================================

USE `delivery_ledger_db`;

CREATE TABLE IF NOT EXISTS `users` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `username` VARCHAR(40) NOT NULL,
  `email` VARCHAR(120) NOT NULL,
  `password_hash` VARCHAR(255) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `role` ENUM('admin', 'partner') NOT NULL DEFAULT 'partner',
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `last_login_at` DATETIME NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_users_username` (`username`),
  UNIQUE KEY `uq_users_email` (`email`),
  KEY `ix_users_is_demo` (`is_demo`),
  CONSTRAINT `ck_users_role` CHECK (`role` IN ('admin', 'partner'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `delivery_partners` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `partner_code` VARCHAR(20) NOT NULL,
  `full_name` VARCHAR(120) NOT NULL,
  `phone` VARCHAR(25) NOT NULL,
  `email` VARCHAR(120) NOT NULL,
  `address` VARCHAR(255) NOT NULL DEFAULT '',
  `joining_date` DATE NOT NULL,
  `is_active` TINYINT(1) NOT NULL DEFAULT 1,
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `notes` TEXT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_partners_user_id` (`user_id`),
  UNIQUE KEY `uq_partners_code` (`partner_code`),
  KEY `ix_partners_search` (`partner_code`, `full_name`, `phone`),
  KEY `ix_partners_active` (`is_active`),
  KEY `ix_partners_demo` (`is_demo`),
  CONSTRAINT `fk_partners_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `delivery_rates` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `partner_id` INT NULL,
  `rate_amount` DECIMAL(12, 2) NOT NULL,
  `effective_from` DATE NOT NULL,
  `notes` VARCHAR(255) NULL,
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `created_by` INT NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_rates_partner_effective` (`partner_id`, `effective_from`),
  KEY `ix_rates_demo` (`is_demo`),
  CONSTRAINT `ck_delivery_rates_non_negative` CHECK (`rate_amount` >= 0),
  CONSTRAINT `fk_rates_partner` FOREIGN KEY (`partner_id`) REFERENCES `delivery_partners` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_rates_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `delivery_records` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `record_code` VARCHAR(24) NOT NULL,
  `partner_id` INT NOT NULL,
  `delivery_date` DATE NOT NULL,
  `completed_deliveries` INT NOT NULL,
  `applied_rate` DECIMAL(12, 2) NOT NULL,
  `calculated_earnings` DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  `batch_reference` VARCHAR(60) NULL,
  `notes` TEXT NULL,
  `status` ENUM('pending', 'approved', 'rejected', 'voided') NOT NULL DEFAULT 'pending',
  `rejection_reason` VARCHAR(255) NULL,
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `created_by` INT NOT NULL,
  `approved_by` INT NULL,
  `approved_at` DATETIME NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_delivery_record_code` (`record_code`),
  KEY `ix_deliveries_partner_date` (`partner_id`, `delivery_date`),
  KEY `ix_deliveries_status` (`status`),
  KEY `ix_deliveries_demo` (`is_demo`),
  CONSTRAINT `ck_delivery_qty_positive` CHECK (`completed_deliveries` > 0),
  CONSTRAINT `ck_delivery_rate_non_negative` CHECK (`applied_rate` >= 0),
  CONSTRAINT `ck_delivery_earnings_non_negative` CHECK (`calculated_earnings` >= 0),
  CONSTRAINT `fk_deliveries_partner` FOREIGN KEY (`partner_id`) REFERENCES `delivery_partners` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_deliveries_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_deliveries_approver` FOREIGN KEY (`approved_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `incentives` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `incentive_code` VARCHAR(24) NOT NULL,
  `partner_id` INT NOT NULL,
  `incentive_date` DATE NOT NULL,
  `amount` DECIMAL(12, 2) NOT NULL,
  `category` VARCHAR(60) NOT NULL,
  `description` VARCHAR(255) NOT NULL,
  `status` ENUM('pending', 'approved', 'rejected', 'voided') NOT NULL DEFAULT 'pending',
  `rejection_reason` VARCHAR(255) NULL,
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `created_by` INT NOT NULL,
  `approved_by` INT NULL,
  `approved_at` DATETIME NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_incentives_code` (`incentive_code`),
  KEY `ix_incentives_partner_date` (`partner_id`, `incentive_date`),
  KEY `ix_incentives_demo` (`is_demo`),
  CONSTRAINT `ck_incentives_positive` CHECK (`amount` > 0),
  CONSTRAINT `fk_incentives_partner` FOREIGN KEY (`partner_id`) REFERENCES `delivery_partners` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_incentives_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_incentives_approver` FOREIGN KEY (`approved_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `deductions` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `deduction_code` VARCHAR(24) NOT NULL,
  `partner_id` INT NOT NULL,
  `deduction_date` DATE NOT NULL,
  `amount` DECIMAL(12, 2) NOT NULL,
  `category` VARCHAR(60) NOT NULL,
  `description` VARCHAR(255) NOT NULL,
  `status` ENUM('pending', 'approved', 'rejected', 'voided') NOT NULL DEFAULT 'pending',
  `rejection_reason` VARCHAR(255) NULL,
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `created_by` INT NOT NULL,
  `approved_by` INT NULL,
  `approved_at` DATETIME NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_deductions_code` (`deduction_code`),
  KEY `ix_deductions_partner_date` (`partner_id`, `deduction_date`),
  KEY `ix_deductions_demo` (`is_demo`),
  CONSTRAINT `ck_deductions_positive` CHECK (`amount` > 0),
  CONSTRAINT `fk_deductions_partner` FOREIGN KEY (`partner_id`) REFERENCES `delivery_partners` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_deductions_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_deductions_approver` FOREIGN KEY (`approved_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `adjustments` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `adjustment_code` VARCHAR(24) NOT NULL,
  `partner_id` INT NOT NULL,
  `adjustment_date` DATE NOT NULL,
  `direction` ENUM('credit', 'debit') NOT NULL,
  `amount` DECIMAL(12, 2) NOT NULL,
  `reason` VARCHAR(255) NOT NULL,
  `related_source_type` VARCHAR(40) NULL,
  `related_source_id` INT NULL,
  `status` ENUM('pending', 'approved', 'rejected', 'voided') NOT NULL DEFAULT 'pending',
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `created_by` INT NOT NULL,
  `approved_by` INT NULL,
  `approved_at` DATETIME NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_adjustments_code` (`adjustment_code`),
  KEY `ix_adjustments_partner_date` (`partner_id`, `adjustment_date`),
  KEY `ix_adjustments_demo` (`is_demo`),
  CONSTRAINT `ck_adjustments_positive` CHECK (`amount` > 0),
  CONSTRAINT `fk_adjustments_partner` FOREIGN KEY (`partner_id`) REFERENCES `delivery_partners` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_adjustments_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_adjustments_approver` FOREIGN KEY (`approved_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `payments` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `payment_code` VARCHAR(24) NOT NULL,
  `idempotency_token` VARCHAR(64) NULL,
  `partner_id` INT NOT NULL,
  `payment_date` DATE NOT NULL,
  `amount` DECIMAL(12, 2) NOT NULL,
  `payment_method` ENUM('Cash', 'UPI', 'Bank Transfer', 'Other') NOT NULL,
  `reference_number` VARCHAR(80) NULL,
  `notes` TEXT NULL,
  `status` ENUM('paid', 'pending', 'reversed') NOT NULL DEFAULT 'paid',
  `reversal_reason` VARCHAR(255) NULL,
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `recorded_by` INT NOT NULL,
  `reversed_by` INT NULL,
  `reversed_at` DATETIME NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_payments_code` (`payment_code`),
  UNIQUE KEY `uq_payments_idempotency` (`idempotency_token`),
  KEY `ix_payments_partner_date` (`partner_id`, `payment_date`),
  KEY `ix_payments_demo` (`is_demo`),
  CONSTRAINT `ck_payments_positive` CHECK (`amount` > 0),
  CONSTRAINT `fk_payments_partner` FOREIGN KEY (`partner_id`) REFERENCES `delivery_partners` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_payments_recorder` FOREIGN KEY (`recorded_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_payments_reverser` FOREIGN KEY (`reversed_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `ledger_entries` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `transaction_code` VARCHAR(28) NOT NULL,
  `partner_id` INT NOT NULL,
  `transaction_date` DATE NOT NULL,
  `transaction_type` ENUM(
    'delivery_earning',
    'incentive',
    'deduction',
    'adjustment_credit',
    'adjustment_debit',
    'payment',
    'reversal'
  ) NOT NULL,
  `entry_nature` VARCHAR(20) NOT NULL DEFAULT 'original',
  `description` VARCHAR(255) NOT NULL,
  `credit_amount` DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  `debit_amount` DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  `running_balance` DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
  `source_type` VARCHAR(40) NOT NULL,
  `source_id` INT NOT NULL,
  `source_code` VARCHAR(30) NOT NULL,
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `created_by` INT NOT NULL,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_ledger_tx_code` (`transaction_code`),
  UNIQUE KEY `uq_ledger_source_nature` (`source_type`, `source_id`, `entry_nature`),
  KEY `ix_ledger_partner_order` (`partner_id`, `transaction_date`, `id`),
  KEY `ix_ledger_demo` (`is_demo`),
  CONSTRAINT `ck_ledger_non_negative` CHECK (`credit_amount` >= 0 AND `debit_amount` >= 0),
  CONSTRAINT `ck_ledger_single_side` CHECK (
    (`credit_amount` > 0 AND `debit_amount` = 0) OR
    (`debit_amount` > 0 AND `credit_amount` = 0)
  ),
  CONSTRAINT `fk_ledger_partner` FOREIGN KEY (`partner_id`) REFERENCES `delivery_partners` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_ledger_creator` FOREIGN KEY (`created_by`) REFERENCES `users` (`id`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `audit_logs` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `actor_user_id` INT NULL,
  `action` VARCHAR(80) NOT NULL,
  `entity_type` VARCHAR(50) NOT NULL,
  `entity_id` VARCHAR(40) NOT NULL,
  `previous_value` TEXT NULL,
  `new_value` TEXT NULL,
  `ip_address` VARCHAR(45) NULL,
  `is_demo` TINYINT(1) NOT NULL DEFAULT 0,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `ix_audit_action` (`action`),
  KEY `ix_audit_entity` (`entity_type`, `entity_id`),
  KEY `ix_audit_created` (`created_at`),
  KEY `ix_audit_demo` (`is_demo`),
  CONSTRAINT `fk_audit_actor` FOREIGN KEY (`actor_user_id`) REFERENCES `users` (`id`) ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
