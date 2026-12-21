"""Normalized MySQL 8.0+ / MariaDB 10.4+ SQLAlchemy ORM models.

Design guarantees:
- InnoDB engine with utf8mb4 for reliable transactions, FKs, and ₹ symbol support.
- DECIMAL(12, 2) on every monetary column (no float money anywhere).
- ON DELETE RESTRICT on financial relationships to protect accounting history.
- Explicit is_demo flag to isolate optional sample records from real business data.
- Composite UNIQUE constraint on ledger_entries (source_type, source_id, entry_nature)
  to prevent duplicate financial postings.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db

MONEY = Numeric(12, 2, asdecimal=True)
INNODB_ARGS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}


class User(db.Model):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('admin', 'partner')", name="ck_users_role"),
        INNODB_ARGS,
    )

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    username = db.Column(String(40), unique=True, nullable=False, index=True)
    email = db.Column(String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(String(255), nullable=False)
    full_name = db.Column(String(120), nullable=False)
    role = db.Column(
        Enum("admin", "partner", name="user_role_enum"),
        nullable=False,
        default="partner",
    )
    is_active = db.Column(Boolean, nullable=False, default=True)
    is_demo = db.Column(Boolean, nullable=False, default=False, index=True)
    last_login_at = db.Column(DateTime, nullable=True)
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    partner = db.relationship("DeliveryPartner", back_populates="user", uselist=False)

    def set_password(self, raw_password: str) -> None:
        self.password_hash = generate_password_hash(raw_password, method="scrypt")

    def check_password(self, raw_password: str) -> bool:
        return check_password_hash(self.password_hash, raw_password)

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role})>"


class DeliveryPartner(db.Model):
    __tablename__ = "delivery_partners"
    __table_args__ = (
        Index("ix_partners_search", "partner_code", "full_name", "phone"),
        INNODB_ARGS,
    )

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        unique=True,
        nullable=False,
    )
    partner_code = db.Column(String(20), unique=True, nullable=False, index=True)
    full_name = db.Column(String(120), nullable=False)
    phone = db.Column(String(25), nullable=False)
    email = db.Column(String(120), nullable=False)
    address = db.Column(String(255), nullable=False, default="")
    joining_date = db.Column(Date, nullable=False, default=date.today)
    is_active = db.Column(Boolean, nullable=False, default=True, index=True)
    is_demo = db.Column(Boolean, nullable=False, default=False, index=True)
    notes = db.Column(Text, nullable=True)
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    user = db.relationship("User", back_populates="partner")
    rates = db.relationship("DeliveryRate", back_populates="partner", lazy="dynamic")
    deliveries = db.relationship("DeliveryRecord", back_populates="partner", lazy="dynamic")
    incentives = db.relationship("Incentive", back_populates="partner", lazy="dynamic")
    deductions = db.relationship("Deduction", back_populates="partner", lazy="dynamic")
    adjustments = db.relationship("Adjustment", back_populates="partner", lazy="dynamic")
    payments = db.relationship("Payment", back_populates="partner", lazy="dynamic")
    ledger_entries = db.relationship("LedgerEntry", back_populates="partner", lazy="dynamic")

    @property
    def has_financial_history(self) -> bool:
        return (
            self.deliveries.first() is not None
            or self.incentives.first() is not None
            or self.deductions.first() is not None
            or self.adjustments.first() is not None
            or self.payments.first() is not None
            or self.ledger_entries.first() is not None
        )


class DeliveryRate(db.Model):
    __tablename__ = "delivery_rates"
    __table_args__ = (
        CheckConstraint("rate_amount >= 0", name="ck_delivery_rates_non_negative"),
        Index("ix_rates_partner_effective", "partner_id", "effective_from"),
        INNODB_ARGS,
    )

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    # NULL partner_id indicates the global default rate
    partner_id = db.Column(
        Integer,
        ForeignKey("delivery_partners.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=True,
    )
    rate_amount = db.Column(MONEY, nullable=False)
    effective_from = db.Column(Date, nullable=False, index=True)
    notes = db.Column(String(255), nullable=True)
    is_demo = db.Column(Boolean, nullable=False, default=False, index=True)
    created_by = db.Column(
        Integer,
        ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)

    partner = db.relationship("DeliveryPartner", back_populates="rates")
    creator = db.relationship("User", foreign_keys=[created_by])


class DeliveryRecord(db.Model):
    __tablename__ = "delivery_records"
    __table_args__ = (
        CheckConstraint("completed_deliveries > 0", name="ck_delivery_qty_positive"),
        CheckConstraint("applied_rate >= 0", name="ck_delivery_rate_non_negative"),
        CheckConstraint("calculated_earnings >= 0", name="ck_delivery_earnings_non_negative"),
        Index("ix_deliveries_partner_date", "partner_id", "delivery_date"),
        Index("ix_deliveries_status", "status"),
        INNODB_ARGS,
    )

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    record_code = db.Column(String(24), unique=True, nullable=False, index=True)
    partner_id = db.Column(
        Integer,
        ForeignKey("delivery_partners.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    delivery_date = db.Column(Date, nullable=False, index=True)
    completed_deliveries = db.Column(Integer, nullable=False)
    # Snapshot rate retained permanently on approval so future rate edits never rewrite history
    applied_rate = db.Column(MONEY, nullable=False)
    calculated_earnings = db.Column(MONEY, nullable=False, default=Decimal("0.00"))
    batch_reference = db.Column(String(60), nullable=True)
    notes = db.Column(Text, nullable=True)
    status = db.Column(
        Enum("pending", "approved", "rejected", "voided", name="record_status_enum"),
        nullable=False,
        default="pending",
    )
    rejection_reason = db.Column(String(255), nullable=True)
    is_demo = db.Column(Boolean, nullable=False, default=False, index=True)
    created_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=False
    )
    approved_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=True
    )
    approved_at = db.Column(DateTime, nullable=True)
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(
        DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    partner = db.relationship("DeliveryPartner", back_populates="deliveries")
    creator = db.relationship("User", foreign_keys=[created_by])
    approver = db.relationship("User", foreign_keys=[approved_by])


class Incentive(db.Model):
    __tablename__ = "incentives"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_incentives_positive"),
        Index("ix_incentives_partner_date", "partner_id", "incentive_date"),
        INNODB_ARGS,
    )

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    incentive_code = db.Column(String(24), unique=True, nullable=False, index=True)
    partner_id = db.Column(
        Integer,
        ForeignKey("delivery_partners.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    incentive_date = db.Column(Date, nullable=False, index=True)
    amount = db.Column(MONEY, nullable=False)
    category = db.Column(String(60), nullable=False)
    description = db.Column(String(255), nullable=False)
    status = db.Column(
        Enum("pending", "approved", "rejected", "voided", name="incentive_status_enum"),
        nullable=False,
        default="pending",
    )
    rejection_reason = db.Column(String(255), nullable=True)
    is_demo = db.Column(Boolean, nullable=False, default=False, index=True)
    created_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=False
    )
    approved_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=True
    )
    approved_at = db.Column(DateTime, nullable=True)
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)

    partner = db.relationship("DeliveryPartner", back_populates="incentives")
    creator = db.relationship("User", foreign_keys=[created_by])
    approver = db.relationship("User", foreign_keys=[approved_by])


class Deduction(db.Model):
    __tablename__ = "deductions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_deductions_positive"),
        Index("ix_deductions_partner_date", "partner_id", "deduction_date"),
        INNODB_ARGS,
    )

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    deduction_code = db.Column(String(24), unique=True, nullable=False, index=True)
    partner_id = db.Column(
        Integer,
        ForeignKey("delivery_partners.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    deduction_date = db.Column(Date, nullable=False, index=True)
    amount = db.Column(MONEY, nullable=False)
    category = db.Column(String(60), nullable=False)
    description = db.Column(String(255), nullable=False)
    status = db.Column(
        Enum("pending", "approved", "rejected", "voided", name="deduction_status_enum"),
        nullable=False,
        default="pending",
    )
    rejection_reason = db.Column(String(255), nullable=True)
    is_demo = db.Column(Boolean, nullable=False, default=False, index=True)
    created_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=False
    )
    approved_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=True
    )
    approved_at = db.Column(DateTime, nullable=True)
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)

    partner = db.relationship("DeliveryPartner", back_populates="deductions")
    creator = db.relationship("User", foreign_keys=[created_by])
    approver = db.relationship("User", foreign_keys=[approved_by])


class Adjustment(db.Model):
    __tablename__ = "adjustments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_adjustments_positive"),
        Index("ix_adjustments_partner_date", "partner_id", "adjustment_date"),
        INNODB_ARGS,
    )

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    adjustment_code = db.Column(String(24), unique=True, nullable=False, index=True)
    partner_id = db.Column(
        Integer,
        ForeignKey("delivery_partners.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    adjustment_date = db.Column(Date, nullable=False, index=True)
    direction = db.Column(
        Enum("credit", "debit", name="adjustment_direction_enum"),
        nullable=False,
    )
    amount = db.Column(MONEY, nullable=False)
    reason = db.Column(String(255), nullable=False)
    related_source_type = db.Column(String(40), nullable=True)
    related_source_id = db.Column(Integer, nullable=True)
    status = db.Column(
        Enum("pending", "approved", "rejected", "voided", name="adjustment_status_enum"),
        nullable=False,
        default="pending",
    )
    is_demo = db.Column(Boolean, nullable=False, default=False, index=True)
    created_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=False
    )
    approved_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=True
    )
    approved_at = db.Column(DateTime, nullable=True)
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)

    partner = db.relationship("DeliveryPartner", back_populates="adjustments")
    creator = db.relationship("User", foreign_keys=[created_by])
    approver = db.relationship("User", foreign_keys=[approved_by])


class Payment(db.Model):
    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payments_positive"),
        Index("ix_payments_partner_date", "partner_id", "payment_date"),
        INNODB_ARGS,
    )

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    payment_code = db.Column(String(24), unique=True, nullable=False, index=True)
    idempotency_token = db.Column(String(64), unique=True, nullable=True)
    partner_id = db.Column(
        Integer,
        ForeignKey("delivery_partners.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    payment_date = db.Column(Date, nullable=False, index=True)
    amount = db.Column(MONEY, nullable=False)
    payment_method = db.Column(
        Enum("Cash", "UPI", "Bank Transfer", "Other", name="payment_method_enum"),
        nullable=False,
    )
    reference_number = db.Column(String(80), nullable=True)
    notes = db.Column(Text, nullable=True)
    status = db.Column(
        Enum("paid", "pending", "reversed", name="payment_status_enum"),
        nullable=False,
        default="paid",
    )
    reversal_reason = db.Column(String(255), nullable=True)
    is_demo = db.Column(Boolean, nullable=False, default=False, index=True)
    recorded_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=False
    )
    reversed_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=True
    )
    reversed_at = db.Column(DateTime, nullable=True)
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)

    partner = db.relationship("DeliveryPartner", back_populates="payments")
    recorder = db.relationship("User", foreign_keys=[recorded_by])
    reverser = db.relationship("User", foreign_keys=[reversed_by])


class LedgerEntry(db.Model):
    __tablename__ = "ledger_entries"
    __table_args__ = (
        UniqueConstraint(
            "source_type",
            "source_id",
            "entry_nature",
            name="uq_ledger_source_nature",
        ),
        CheckConstraint("credit_amount >= 0 AND debit_amount >= 0", name="ck_ledger_non_negative"),
        CheckConstraint(
            "(credit_amount > 0 AND debit_amount = 0) OR (debit_amount > 0 AND credit_amount = 0)",
            name="ck_ledger_single_side",
        ),
        Index("ix_ledger_partner_order", "partner_id", "transaction_date", "id"),
        INNODB_ARGS,
    )

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    transaction_code = db.Column(String(28), unique=True, nullable=False, index=True)
    partner_id = db.Column(
        Integer,
        ForeignKey("delivery_partners.id", ondelete="RESTRICT", onupdate="CASCADE"),
        nullable=False,
    )
    transaction_date = db.Column(Date, nullable=False, index=True)
    transaction_type = db.Column(
        Enum(
            "delivery_earning",
            "incentive",
            "deduction",
            "adjustment_credit",
            "adjustment_debit",
            "payment",
            "reversal",
            name="ledger_tx_type_enum",
        ),
        nullable=False,
    )
    # entry_nature separates original posting ('original') from reversal ('reversal')
    entry_nature = db.Column(String(20), nullable=False, default="original")
    description = db.Column(String(255), nullable=False)
    credit_amount = db.Column(MONEY, nullable=False, default=Decimal("0.00"))
    debit_amount = db.Column(MONEY, nullable=False, default=Decimal("0.00"))
    running_balance = db.Column(MONEY, nullable=False, default=Decimal("0.00"))
    source_type = db.Column(String(40), nullable=False)
    source_id = db.Column(Integer, nullable=False)
    source_code = db.Column(String(30), nullable=False)
    is_demo = db.Column(Boolean, nullable=False, default=False, index=True)
    created_by = db.Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT", onupdate="CASCADE"), nullable=False
    )
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)

    partner = db.relationship("DeliveryPartner", back_populates="ledger_entries")
    creator = db.relationship("User", foreign_keys=[created_by])


class AuditLog(db.Model):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_entity", "entity_type", "entity_id"),
        Index("ix_audit_created", "created_at"),
        INNODB_ARGS,
    )

    id = db.Column(Integer, primary_key=True, autoincrement=True)
    actor_user_id = db.Column(
        Integer,
        ForeignKey("users.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
    )
    action = db.Column(String(80), nullable=False, index=True)
    entity_type = db.Column(String(50), nullable=False)
    entity_id = db.Column(String(40), nullable=False)
    previous_value = db.Column(Text, nullable=True)
    new_value = db.Column(Text, nullable=True)
    ip_address = db.Column(String(45), nullable=True)
    is_demo = db.Column(Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(DateTime, nullable=False, default=datetime.utcnow)

    actor = db.relationship("User", foreign_keys=[actor_user_id])
