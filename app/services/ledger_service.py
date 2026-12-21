"""Authoritative financial ledger service.

Conventions:
- Credits INCREASE the partner's payable balance (earnings, incentives, credit adj).
- Debits DECREASE the partner's payable balance (deductions, debit adj, payments).
- Running Balance = Previous Balance + Credit - Debit.
- Posted ledger entries are NEVER deleted; corrections use reversal entries.
- Composite unique constraint (source_type, source_id, entry_nature) stops duplicates.
"""

from datetime import date
from decimal import Decimal
import secrets
from typing import Optional

from sqlalchemy import func

from app.extensions import db
from app.models import (
    Adjustment,
    Deduction,
    DeliveryPartner,
    DeliveryRecord,
    Incentive,
    LedgerEntry,
    Payment,
)
from app.utils.money import (
    ZERO,
    calculate_net_earnings,
    calculate_outstanding_balance,
    compute_running_balance,
    to_decimal,
)


def _next_transaction_code() -> str:
    return f"TXN-{date.today().strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def lock_partner_row(partner_id: int) -> DeliveryPartner:
    """Acquire a MySQL row-level write lock (SELECT ... FOR UPDATE) on the partner."""
    partner = (
        db.session.query(DeliveryPartner)
        .filter(DeliveryPartner.id == partner_id)
        .with_for_update()
        .one_or_none()
    )
    if partner is None:
        raise ValueError("Selected delivery partner does not exist.")
    return partner


def get_partner_ledger_balance(partner_id: int, include_demo: bool = True) -> Decimal:
    """Compute authoritative payable balance directly from ledger_entries."""
    query = db.session.query(
        func.coalesce(func.sum(LedgerEntry.credit_amount), 0),
        func.coalesce(func.sum(LedgerEntry.debit_amount), 0),
    ).filter(LedgerEntry.partner_id == partner_id)
    if not include_demo:
        query = query.filter(LedgerEntry.is_demo.is_(False))
    total_credit, total_debit = query.one()
    return (to_decimal(total_credit) - to_decimal(total_debit)).quantize(Decimal("0.01"))


def recompute_partner_running_balances(partner_id: int) -> Decimal:
    """Recompute stored running_balance chronologically for a single partner."""
    entries = (
        db.session.query(LedgerEntry)
        .filter(LedgerEntry.partner_id == partner_id)
        .order_by(LedgerEntry.transaction_date.asc(), LedgerEntry.id.asc())
        .all()
    )
    running = ZERO
    for entry in entries:
        running = compute_running_balance(running, entry.credit_amount, entry.debit_amount)
        entry.running_balance = running
    return running


def post_ledger_entry(
    *,
    partner_id: int,
    transaction_date: date,
    transaction_type: str,
    description: str,
    credit_amount: Decimal,
    debit_amount: Decimal,
    source_type: str,
    source_id: int,
    source_code: str,
    created_by: int,
    entry_nature: str = "original",
    is_demo: bool = False,
) -> LedgerEntry:
    """Create a unique source-linked ledger entry inside an active DB transaction."""
    credit = to_decimal(credit_amount)
    debit = to_decimal(debit_amount)

    if credit < ZERO or debit < ZERO:
        raise ValueError("Ledger amounts cannot be negative.")
    if (credit > ZERO and debit > ZERO) or (credit == ZERO and debit == ZERO):
        raise ValueError("A ledger entry must contain strictly one non-zero side (credit or debit).")

    existing = (
        db.session.query(LedgerEntry)
        .filter_by(source_type=source_type, source_id=source_id, entry_nature=entry_nature)
        .first()
    )
    if existing is not None:
        raise ValueError(
            f"Duplicate ledger posting blocked for {source_type} #{source_id} ({entry_nature})."
        )

    entry = LedgerEntry(
        transaction_code=_next_transaction_code(),
        partner_id=partner_id,
        transaction_date=transaction_date,
        transaction_type=transaction_type,
        entry_nature=entry_nature,
        description=description[:255],
        credit_amount=credit,
        debit_amount=debit,
        running_balance=ZERO,
        source_type=source_type,
        source_id=source_id,
        source_code=source_code,
        is_demo=is_demo,
        created_by=created_by,
    )
    db.session.add(entry)
    db.session.flush()
    recompute_partner_running_balances(partner_id)
    return entry


def get_partner_financial_summary(
    partner_id: Optional[int] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    include_demo: bool = True,
) -> dict:
    """Aggregate authoritative financial summary metrics from approved records & ledger."""

    def _apply_filters(q, model, date_col):
        if partner_id is not None:
            q = q.filter(model.partner_id == partner_id)
        if start_date is not None:
            q = q.filter(date_col >= start_date)
        if end_date is not None:
            q = q.filter(date_col <= end_date)
        if not include_demo:
            q = q.filter(model.is_demo.is_(False))
        return q

    del_q = _apply_filters(
        db.session.query(
            func.coalesce(func.sum(DeliveryRecord.completed_deliveries), 0),
            func.coalesce(func.sum(DeliveryRecord.calculated_earnings), 0),
        ).filter(DeliveryRecord.status == "approved"),
        DeliveryRecord,
        DeliveryRecord.delivery_date,
    )
    approved_deliveries, delivery_earnings = del_q.one()

    inc_q = _apply_filters(
        db.session.query(func.coalesce(func.sum(Incentive.amount), 0)).filter(
            Incentive.status == "approved"
        ),
        Incentive,
        Incentive.incentive_date,
    )
    incentives_total = inc_q.scalar()

    ded_q = _apply_filters(
        db.session.query(func.coalesce(func.sum(Deduction.amount), 0)).filter(
            Deduction.status == "approved"
        ),
        Deduction,
        Deduction.deduction_date,
    )
    deductions_total = ded_q.scalar()

    pos_adj_q = _apply_filters(
        db.session.query(func.coalesce(func.sum(Adjustment.amount), 0)).filter(
            Adjustment.status == "approved", Adjustment.direction == "credit"
        ),
        Adjustment,
        Adjustment.adjustment_date,
    )
    pos_adjustments = pos_adj_q.scalar()

    neg_adj_q = _apply_filters(
        db.session.query(func.coalesce(func.sum(Adjustment.amount), 0)).filter(
            Adjustment.status == "approved", Adjustment.direction == "debit"
        ),
        Adjustment,
        Adjustment.adjustment_date,
    )
    neg_adjustments = neg_adj_q.scalar()

    pay_q = _apply_filters(
        db.session.query(func.coalesce(func.sum(Payment.amount), 0)).filter(
            Payment.status == "paid"
        ),
        Payment,
        Payment.payment_date,
    )
    payments_total = pay_q.scalar()

    net_earnings = calculate_net_earnings(
        delivery_earnings,
        incentives_total,
        pos_adjustments,
        deductions_total,
        neg_adjustments,
    )
    outstanding_balance = calculate_outstanding_balance(net_earnings, payments_total)

    return {
        "completed_deliveries": int(approved_deliveries or 0),
        "delivery_earnings": to_decimal(delivery_earnings),
        "incentives": to_decimal(incentives_total),
        "deductions": to_decimal(deductions_total),
        "positive_adjustments": to_decimal(pos_adjustments),
        "negative_adjustments": to_decimal(neg_adjustments),
        "net_earnings": net_earnings,
        "payments": to_decimal(payments_total),
        "outstanding_balance": outstanding_balance,
    }


def reconcile_all_partners(include_demo: bool = True) -> list[dict]:
    """Compare source-record totals against authoritative ledger credits/debits per partner."""
    partners_q = db.session.query(DeliveryPartner).order_by(DeliveryPartner.partner_code.asc())
    if not include_demo:
        partners_q = partners_q.filter(DeliveryPartner.is_demo.is_(False))
    results = []

    for partner in partners_q.all():
        summary = get_partner_financial_summary(partner_id=partner.id, include_demo=include_demo)
        ledger_q = db.session.query(
            func.coalesce(func.sum(LedgerEntry.credit_amount), 0),
            func.coalesce(func.sum(LedgerEntry.debit_amount), 0),
        ).filter(LedgerEntry.partner_id == partner.id)
        if not include_demo:
            ledger_q = ledger_q.filter(LedgerEntry.is_demo.is_(False))
        credits, debits = ledger_q.one()
        total_credits = to_decimal(credits)
        total_debits = to_decimal(debits)
        ledger_balance = (total_credits - total_debits).quantize(Decimal("0.01"))
        source_balance = summary["outstanding_balance"]
        difference = (ledger_balance - source_balance).quantize(Decimal("0.01"))

        results.append(
            {
                "partner_id": partner.id,
                "partner_code": partner.partner_code,
                "full_name": partner.full_name,
                "is_demo": partner.is_demo,
                "ledger_credits": total_credits,
                "ledger_debits": total_debits,
                "ledger_balance": ledger_balance,
                "source_balance": source_balance,
                "difference": difference,
                "is_balanced": difference == ZERO,
            }
        )
    return results
