"""Transactional business workflows for deliveries, incentives, deductions, adjustments, and payments."""

from datetime import date, datetime
from decimal import Decimal
import secrets
from typing import Optional

from app.extensions import db
from app.models import (
    Adjustment,
    Deduction,
    DeliveryPartner,
    DeliveryRecord,
    Incentive,
    Payment,
)
from app.services.audit_service import log_audit
from app.services.ledger_service import (
    get_partner_ledger_balance,
    lock_partner_row,
    post_ledger_entry,
)
from app.services.rate_service import get_applicable_rate
from app.utils.money import ZERO, calculate_delivery_earnings, to_decimal


def _code(prefix: str) -> str:
    return f"{prefix}-{date.today().strftime('%y%m%d')}-{secrets.token_hex(3).upper()}"


# ---------------------------------------------------------------------------
# Delivery Records
# ---------------------------------------------------------------------------

def create_delivery_record(
    *,
    partner_id: int,
    delivery_date: date,
    completed_deliveries: int,
    actor_user_id: int,
    batch_reference: Optional[str] = None,
    notes: Optional[str] = None,
    override_rate: Optional[Decimal] = None,
    is_demo: bool = False,
) -> DeliveryRecord:
    """Create a pending delivery record; earnings always computed on the backend."""
    partner = db.session.get(DeliveryPartner, partner_id)
    if not partner:
        raise ValueError("Selected delivery partner does not exist.")
    if completed_deliveries <= 0:
        raise ValueError("Completed deliveries must be greater than zero.")

    rate = (
        to_decimal(override_rate)
        if override_rate is not None
        else get_applicable_rate(partner_id, delivery_date)
    )
    if rate < ZERO:
        raise ValueError("Delivery rate cannot be negative.")
    earnings = calculate_delivery_earnings(completed_deliveries, rate)

    record = DeliveryRecord(
        record_code=_code("DEL"),
        partner_id=partner.id,
        delivery_date=delivery_date,
        completed_deliveries=completed_deliveries,
        applied_rate=rate,
        calculated_earnings=earnings,
        batch_reference=(batch_reference or "").strip() or None,
        notes=(notes or "").strip() or None,
        status="pending",
        is_demo=is_demo,
        created_by=actor_user_id,
    )
    db.session.add(record)
    db.session.flush()
    log_audit(
        "DELIVERY_CREATED",
        "delivery_record",
        record.record_code,
        actor_user_id,
        new_value={
            "partner_id": partner.id,
            "deliveries": completed_deliveries,
            "rate": str(rate),
            "earnings": str(earnings),
            "status": "pending",
        },
        is_demo=is_demo,
    )
    db.session.commit()
    return record


def approve_delivery_record(record_id: int, actor_user_id: int) -> DeliveryRecord:
    """Atomically approve a delivery record, freeze rate/earnings, and post to ledger."""
    try:
        record = (
            db.session.query(DeliveryRecord)
            .filter_by(id=record_id)
            .with_for_update()
            .one_or_none()
        )
        if not record:
            raise ValueError("Delivery record not found.")
        if record.status != "pending":
            raise ValueError(
                f"Cannot approve delivery {record.record_code}: current status is '{record.status}'."
            )

        lock_partner_row(record.partner_id)
        # Recompute strictly on backend using the rate captured for this record
        earnings = calculate_delivery_earnings(record.completed_deliveries, record.applied_rate)
        record.calculated_earnings = earnings
        record.status = "approved"
        record.approved_by = actor_user_id
        record.approved_at = datetime.utcnow()

        post_ledger_entry(
            partner_id=record.partner_id,
            transaction_date=record.delivery_date,
            transaction_type="delivery_earning",
            description=(
                f"Approved {record.completed_deliveries} deliveries @ ₹{record.applied_rate:.2f} "
                f"({record.record_code})"
            ),
            credit_amount=earnings,
            debit_amount=ZERO,
            source_type="delivery_record",
            source_id=record.id,
            source_code=record.record_code,
            created_by=actor_user_id,
            entry_nature="original",
            is_demo=record.is_demo,
        )
        log_audit(
            "DELIVERY_APPROVED",
            "delivery_record",
            record.record_code,
            actor_user_id,
            previous_value={"status": "pending"},
            new_value={"status": "approved", "earnings": str(earnings)},
            is_demo=record.is_demo,
        )
        db.session.commit()
        return record
    except Exception:
        db.session.rollback()
        raise


def reject_delivery_record(record_id: int, reason: str, actor_user_id: int) -> DeliveryRecord:
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValueError("A rejection reason is required.")
    record = db.session.get(DeliveryRecord, record_id)
    if not record:
        raise ValueError("Delivery record not found.")
    if record.status != "pending":
        raise ValueError("Only pending delivery records can be rejected.")

    record.status = "rejected"
    record.rejection_reason = clean_reason[:255]
    record.approved_by = actor_user_id
    record.approved_at = datetime.utcnow()
    log_audit(
        "DELIVERY_REJECTED",
        "delivery_record",
        record.record_code,
        actor_user_id,
        previous_value={"status": "pending"},
        new_value={"status": "rejected", "reason": clean_reason},
        is_demo=record.is_demo,
    )
    db.session.commit()
    return record


def void_delivery_record(record_id: int, reason: str, actor_user_id: int) -> DeliveryRecord:
    """Traceably void an approved delivery record by posting an offsetting reversal entry."""
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValueError("A correction/void reason is required.")
    try:
        record = (
            db.session.query(DeliveryRecord)
            .filter_by(id=record_id)
            .with_for_update()
            .one_or_none()
        )
        if not record:
            raise ValueError("Delivery record not found.")
        if record.status != "approved":
            raise ValueError("Only approved delivery records require reversal voiding.")

        lock_partner_row(record.partner_id)
        record.status = "voided"
        record.rejection_reason = clean_reason[:255]

        post_ledger_entry(
            partner_id=record.partner_id,
            transaction_date=date.today(),
            transaction_type="reversal",
            description=f"Reversal of {record.record_code}: {clean_reason}",
            credit_amount=ZERO,
            debit_amount=record.calculated_earnings,
            source_type="delivery_record",
            source_id=record.id,
            source_code=record.record_code,
            created_by=actor_user_id,
            entry_nature="reversal",
            is_demo=record.is_demo,
        )
        log_audit(
            "DELIVERY_VOIDED",
            "delivery_record",
            record.record_code,
            actor_user_id,
            previous_value={"status": "approved", "earnings": str(record.calculated_earnings)},
            new_value={"status": "voided", "reason": clean_reason},
            is_demo=record.is_demo,
        )
        db.session.commit()
        return record
    except Exception:
        db.session.rollback()
        raise


# ---------------------------------------------------------------------------
# Incentives
# ---------------------------------------------------------------------------

def create_incentive(
    *,
    partner_id: int,
    incentive_date: date,
    amount: Decimal,
    category: str,
    description: str,
    actor_user_id: int,
    is_demo: bool = False,
) -> Incentive:
    amt = to_decimal(amount)
    if amt <= ZERO:
        raise ValueError("Incentive amount must be greater than ₹0.00.")
    partner = db.session.get(DeliveryPartner, partner_id)
    if not partner:
        raise ValueError("Selected delivery partner does not exist.")
    item = Incentive(
        incentive_code=_code("INC"),
        partner_id=partner.id,
        incentive_date=incentive_date,
        amount=amt,
        category=category.strip(),
        description=description.strip(),
        status="pending",
        is_demo=is_demo,
        created_by=actor_user_id,
    )
    db.session.add(item)
    db.session.flush()
    log_audit(
        "INCENTIVE_CREATED",
        "incentive",
        item.incentive_code,
        actor_user_id,
        new_value={"partner_id": partner.id, "amount": str(amt), "category": category},
        is_demo=is_demo,
    )
    db.session.commit()
    return item


def approve_incentive(incentive_id: int, actor_user_id: int) -> Incentive:
    try:
        item = (
            db.session.query(Incentive).filter_by(id=incentive_id).with_for_update().one_or_none()
        )
        if not item:
            raise ValueError("Incentive record not found.")
        if item.status != "pending":
            raise ValueError(f"Incentive {item.incentive_code} is already '{item.status}'.")
        lock_partner_row(item.partner_id)
        item.status = "approved"
        item.approved_by = actor_user_id
        item.approved_at = datetime.utcnow()
        post_ledger_entry(
            partner_id=item.partner_id,
            transaction_date=item.incentive_date,
            transaction_type="incentive",
            description=f"{item.category}: {item.description} ({item.incentive_code})",
            credit_amount=item.amount,
            debit_amount=ZERO,
            source_type="incentive",
            source_id=item.id,
            source_code=item.incentive_code,
            created_by=actor_user_id,
            is_demo=item.is_demo,
        )
        log_audit(
            "INCENTIVE_APPROVED",
            "incentive",
            item.incentive_code,
            actor_user_id,
            previous_value={"status": "pending"},
            new_value={"status": "approved", "amount": str(item.amount)},
            is_demo=item.is_demo,
        )
        db.session.commit()
        return item
    except Exception:
        db.session.rollback()
        raise


def reject_incentive(incentive_id: int, reason: str, actor_user_id: int) -> Incentive:
    if not (reason or "").strip():
        raise ValueError("A rejection reason is required.")
    item = db.session.get(Incentive, incentive_id)
    if not item or item.status != "pending":
        raise ValueError("Only pending incentives can be rejected.")
    item.status = "rejected"
    item.rejection_reason = reason.strip()[:255]
    item.approved_by = actor_user_id
    item.approved_at = datetime.utcnow()
    log_audit(
        "INCENTIVE_REJECTED",
        "incentive",
        item.incentive_code,
        actor_user_id,
        previous_value={"status": "pending"},
        new_value={"status": "rejected", "reason": reason.strip()},
        is_demo=item.is_demo,
    )
    db.session.commit()
    return item


# ---------------------------------------------------------------------------
# Deductions
# ---------------------------------------------------------------------------

def create_deduction(
    *,
    partner_id: int,
    deduction_date: date,
    amount: Decimal,
    category: str,
    description: str,
    actor_user_id: int,
    is_demo: bool = False,
) -> Deduction:
    amt = to_decimal(amount)
    if amt <= ZERO:
        raise ValueError("Deduction amount must be greater than ₹0.00.")
    partner = db.session.get(DeliveryPartner, partner_id)
    if not partner:
        raise ValueError("Selected delivery partner does not exist.")
    item = Deduction(
        deduction_code=_code("DED"),
        partner_id=partner.id,
        deduction_date=deduction_date,
        amount=amt,
        category=category.strip(),
        description=description.strip(),
        status="pending",
        is_demo=is_demo,
        created_by=actor_user_id,
    )
    db.session.add(item)
    db.session.flush()
    log_audit(
        "DEDUCTION_CREATED",
        "deduction",
        item.deduction_code,
        actor_user_id,
        new_value={"partner_id": partner.id, "amount": str(amt), "category": category},
        is_demo=is_demo,
    )
    db.session.commit()
    return item


def approve_deduction(deduction_id: int, actor_user_id: int) -> Deduction:
    try:
        item = (
            db.session.query(Deduction).filter_by(id=deduction_id).with_for_update().one_or_none()
        )
        if not item:
            raise ValueError("Deduction record not found.")
        if item.status != "pending":
            raise ValueError(f"Deduction {item.deduction_code} is already '{item.status}'.")
        lock_partner_row(item.partner_id)
        item.status = "approved"
        item.approved_by = actor_user_id
        item.approved_at = datetime.utcnow()
        post_ledger_entry(
            partner_id=item.partner_id,
            transaction_date=item.deduction_date,
            transaction_type="deduction",
            description=f"{item.category}: {item.description} ({item.deduction_code})",
            credit_amount=ZERO,
            debit_amount=item.amount,
            source_type="deduction",
            source_id=item.id,
            source_code=item.deduction_code,
            created_by=actor_user_id,
            is_demo=item.is_demo,
        )
        log_audit(
            "DEDUCTION_APPROVED",
            "deduction",
            item.deduction_code,
            actor_user_id,
            previous_value={"status": "pending"},
            new_value={"status": "approved", "amount": str(item.amount)},
            is_demo=item.is_demo,
        )
        db.session.commit()
        return item
    except Exception:
        db.session.rollback()
        raise


def reject_deduction(deduction_id: int, reason: str, actor_user_id: int) -> Deduction:
    if not (reason or "").strip():
        raise ValueError("A rejection reason is required.")
    item = db.session.get(Deduction, deduction_id)
    if not item or item.status != "pending":
        raise ValueError("Only pending deductions can be rejected.")
    item.status = "rejected"
    item.rejection_reason = reason.strip()[:255]
    item.approved_by = actor_user_id
    item.approved_at = datetime.utcnow()
    log_audit(
        "DEDUCTION_REJECTED",
        "deduction",
        item.deduction_code,
        actor_user_id,
        previous_value={"status": "pending"},
        new_value={"status": "rejected", "reason": reason.strip()},
        is_demo=item.is_demo,
    )
    db.session.commit()
    return item


# ---------------------------------------------------------------------------
# Adjustments
# ---------------------------------------------------------------------------

def create_and_approve_adjustment(
    *,
    partner_id: int,
    adjustment_date: date,
    direction: str,
    amount: Decimal,
    reason: str,
    actor_user_id: int,
    auto_approve: bool = False,
    is_demo: bool = False,
) -> Adjustment:
    if direction not in ("credit", "debit"):
        raise ValueError("Adjustment direction must be 'credit' or 'debit'.")
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValueError("Every adjustment must include an explicit reason.")
    amt = to_decimal(amount)
    if amt <= ZERO:
        raise ValueError("Adjustment amount must be greater than ₹0.00.")

    partner = db.session.get(DeliveryPartner, partner_id)
    if not partner:
        raise ValueError("Selected delivery partner does not exist.")

    adj = Adjustment(
        adjustment_code=_code("ADJ"),
        partner_id=partner.id,
        adjustment_date=adjustment_date,
        direction=direction,
        amount=amt,
        reason=clean_reason[:255],
        status="pending",
        is_demo=is_demo,
        created_by=actor_user_id,
    )
    db.session.add(adj)
    db.session.flush()
    log_audit(
        "ADJUSTMENT_CREATED",
        "adjustment",
        adj.adjustment_code,
        actor_user_id,
        new_value={"direction": direction, "amount": str(amt), "reason": clean_reason},
        is_demo=is_demo,
    )
    db.session.commit()
    if auto_approve:
        return approve_adjustment(adj.id, actor_user_id)
    return adj


def approve_adjustment(adjustment_id: int, actor_user_id: int) -> Adjustment:
    try:
        adj = (
            db.session.query(Adjustment).filter_by(id=adjustment_id).with_for_update().one_or_none()
        )
        if not adj:
            raise ValueError("Adjustment not found.")
        if adj.status != "pending":
            raise ValueError(f"Adjustment {adj.adjustment_code} is already '{adj.status}'.")
        lock_partner_row(adj.partner_id)
        adj.status = "approved"
        adj.approved_by = actor_user_id
        adj.approved_at = datetime.utcnow()

        credit = adj.amount if adj.direction == "credit" else ZERO
        debit = adj.amount if adj.direction == "debit" else ZERO
        tx_type = "adjustment_credit" if adj.direction == "credit" else "adjustment_debit"

        post_ledger_entry(
            partner_id=adj.partner_id,
            transaction_date=adj.adjustment_date,
            transaction_type=tx_type,
            description=f"Adjustment ({adj.direction}): {adj.reason} ({adj.adjustment_code})",
            credit_amount=credit,
            debit_amount=debit,
            source_type="adjustment",
            source_id=adj.id,
            source_code=adj.adjustment_code,
            created_by=actor_user_id,
            is_demo=adj.is_demo,
        )
        log_audit(
            "ADJUSTMENT_APPROVED",
            "adjustment",
            adj.adjustment_code,
            actor_user_id,
            previous_value={"status": "pending"},
            new_value={"status": "approved", "amount": str(adj.amount), "direction": adj.direction},
            is_demo=adj.is_demo,
        )
        db.session.commit()
        return adj
    except Exception:
        db.session.rollback()
        raise


# ---------------------------------------------------------------------------
# Payments (Row-Locked + Idempotency Token + Traceable Reversal)
# ---------------------------------------------------------------------------

def record_payment(
    *,
    partner_id: int,
    payment_date: date,
    amount: Decimal,
    payment_method: str,
    actor_user_id: int,
    reference_number: Optional[str] = None,
    notes: Optional[str] = None,
    idempotency_token: Optional[str] = None,
    is_demo: bool = False,
) -> Payment:
    """Record a payout atomically with partner row lock to prevent concurrent overpayments."""
    if payment_method not in ("Cash", "UPI", "Bank Transfer", "Other"):
        raise ValueError("Invalid payment method.")
    amt = to_decimal(amount)
    if amt <= ZERO:
        raise ValueError("Payment amount must be greater than ₹0.00.")

    token = (idempotency_token or "").strip() or None
    try:
        if token:
            dup = db.session.query(Payment).filter_by(idempotency_token=token).first()
            if dup:
                raise ValueError(
                    f"Duplicate payment submission blocked (already recorded as {dup.payment_code})."
                )

        # Lock partner row inside transaction to serialize concurrent payout attempts
        partner = lock_partner_row(partner_id)
        available_balance = get_partner_ledger_balance(partner.id, include_demo=True)

        if amt > available_balance:
            raise ValueError(
                f"Payment amount ₹{amt:.2f} exceeds available payable balance ₹{available_balance:.2f}."
            )

        payment = Payment(
            payment_code=_code("PAY"),
            idempotency_token=token,
            partner_id=partner.id,
            payment_date=payment_date,
            amount=amt,
            payment_method=payment_method,
            reference_number=(reference_number or "").strip() or None,
            notes=(notes or "").strip() or None,
            status="paid",
            is_demo=is_demo,
            recorded_by=actor_user_id,
        )
        db.session.add(payment)
        db.session.flush()

        ref_text = f" Ref: {payment.reference_number}" if payment.reference_number else ""
        post_ledger_entry(
            partner_id=partner.id,
            transaction_date=payment_date,
            transaction_type="payment",
            description=f"Payment via {payment_method}{ref_text} ({payment.payment_code})",
            credit_amount=ZERO,
            debit_amount=amt,
            source_type="payment",
            source_id=payment.id,
            source_code=payment.payment_code,
            created_by=actor_user_id,
            entry_nature="original",
            is_demo=is_demo,
        )
        log_audit(
            "PAYMENT_RECORDED",
            "payment",
            payment.payment_code,
            actor_user_id,
            new_value={
                "partner_id": partner.id,
                "amount": str(amt),
                "method": payment_method,
                "reference": payment.reference_number,
                "remaining_balance": str(available_balance - amt),
            },
            is_demo=is_demo,
        )
        db.session.commit()
        return payment
    except Exception:
        db.session.rollback()
        raise


def reverse_payment(payment_id: int, reason: str, actor_user_id: int) -> Payment:
    """Reverse a recorded payment traceably with an offsetting credit ledger entry."""
    clean_reason = (reason or "").strip()
    if not clean_reason:
        raise ValueError("A reversal reason is required.")
    try:
        payment = (
            db.session.query(Payment).filter_by(id=payment_id).with_for_update().one_or_none()
        )
        if not payment:
            raise ValueError("Payment record not found.")
        if payment.status != "paid":
            raise ValueError(f"Payment {payment.payment_code} cannot be reversed (status: {payment.status}).")

        lock_partner_row(payment.partner_id)
        payment.status = "reversed"
        payment.reversal_reason = clean_reason[:255]
        payment.reversed_by = actor_user_id
        payment.reversed_at = datetime.utcnow()

        post_ledger_entry(
            partner_id=payment.partner_id,
            transaction_date=date.today(),
            transaction_type="reversal",
            description=f"Reversal of payment {payment.payment_code}: {clean_reason}",
            credit_amount=payment.amount,
            debit_amount=ZERO,
            source_type="payment",
            source_id=payment.id,
            source_code=payment.payment_code,
            created_by=actor_user_id,
            entry_nature="reversal",
            is_demo=payment.is_demo,
        )
        log_audit(
            "PAYMENT_REVERSED",
            "payment",
            payment.payment_code,
            actor_user_id,
            previous_value={"status": "paid", "amount": str(payment.amount)},
            new_value={"status": "reversed", "reason": clean_reason},
            is_demo=payment.is_demo,
        )
        db.session.commit()
        return payment
    except Exception:
        db.session.rollback()
        raise
