"""Optional demo-data initializer strictly isolated from real business records.

Safety rules:
- NEVER called automatically when the web server boots.
- Every demo row carries `is_demo=True` across all tables.
- Passwords for demo partner accounts are NEVER hardcoded in source files;
  they are generated randomly at runtime (or provided interactively) and printed
  once in the local terminal when the user explicitly runs `flask seed-demo`.
- `flask clear-demo` removes ONLY rows where `is_demo=True`.
"""

import secrets
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from app.extensions import db
from app.models import (
    Adjustment,
    AuditLog,
    Deduction,
    DeliveryPartner,
    DeliveryRate,
    DeliveryRecord,
    Incentive,
    LedgerEntry,
    Payment,
    User,
)
from app.services.finance_service import (
    approve_deduction,
    approve_delivery_record,
    approve_incentive,
    create_and_approve_adjustment,
    create_deduction,
    create_delivery_record,
    create_incentive,
    record_payment,
)


def seed_demo_data(admin_user_id: int, demo_password: Optional[str] = None) -> dict:
    """Populate realistic sample partners, rates, deliveries, incentives, deductions, and payouts."""
    existing = db.session.query(DeliveryPartner).filter_by(is_demo=True).count()
    if existing > 0:
        raise ValueError(
            "Demo data already exists. Run 'flask clear-demo' first if you want to re-seed."
        )

    runtime_password = demo_password or f"Demo@{secrets.token_urlsafe(8)}"
    today = date.today()

    # Ensure a default demo rate exists if no default rate exists yet
    has_default_rate = (
        db.session.query(DeliveryRate).filter(DeliveryRate.partner_id.is_(None)).first()
    )
    if not has_default_rate:
        db.session.add(
            DeliveryRate(
                partner_id=None,
                rate_amount=Decimal("30.00"),
                effective_from=today - timedelta(days=90),
                notes="Demo default delivery rate",
                is_demo=True,
                created_by=admin_user_id,
            )
        )
        db.session.commit()

    sample_partners = [
        ("DEMO-1001", "demo_ravi", "demo.ravi@example.invalid", "Ravi Kumar", "9876543210", "Indiranagar, Bengaluru"),
        ("DEMO-1002", "demo_ananya", "demo.ananya@example.invalid", "Ananya Sharma", "9876543211", "Jayanagar, Bengaluru"),
        ("DEMO-1003", "demo_imran", "demo.imran@example.invalid", "Imran Shaikh", "9876543212", "Koramangala, Bengaluru"),
    ]

    created_partners: list[DeliveryPartner] = []
    credentials: list[dict[str, str]] = []

    for code, username, email, name, phone, addr in sample_partners:
        user = User(
            username=username,
            email=email,
            full_name=name,
            role="partner",
            is_active=True,
            is_demo=True,
        )
        user.set_password(runtime_password)
        db.session.add(user)
        db.session.flush()

        partner = DeliveryPartner(
            user_id=user.id,
            partner_code=code,
            full_name=name,
            phone=phone,
            email=email,
            address=addr,
            joining_date=today - timedelta(days=60),
            is_active=True,
            is_demo=True,
            notes="Sample demo partner account created by flask seed-demo.",
        )
        db.session.add(partner)
        db.session.flush()
        created_partners.append(partner)
        credentials.append({"partner_code": code, "username": username, "email": email})

    db.session.commit()

    # Partner-specific rate example for second partner
    db.session.add(
        DeliveryRate(
            partner_id=created_partners[1].id,
            rate_amount=Decimal("35.00"),
            effective_from=today - timedelta(days=45),
            notes="Demo priority-zone partner rate",
            is_demo=True,
            created_by=admin_user_id,
        )
    )
    db.session.commit()

    # Approved deliveries spanning recent days
    p1, p2, p3 = created_partners
    delivery_plan = [
        (p1, 20, 42, "Morning Route A", True),
        (p1, 10, 58, "City Express B", True),
        (p1, 2, 35, "Pending Route Check", False),
        (p2, 18, 36, "Priority Zone C", True),
        (p2, 6, 44, "Priority Zone D", True),
        (p3, 12, 30, "Evening Batch E", True),
    ]
    for partner, days_ago, qty, ref, should_approve in delivery_plan:
        rec = create_delivery_record(
            partner_id=partner.id,
            delivery_date=today - timedelta(days=days_ago),
            completed_deliveries=qty,
            actor_user_id=admin_user_id,
            batch_reference=ref,
            notes="Demo delivery record",
            is_demo=True,
        )
        if should_approve:
            approve_delivery_record(rec.id, admin_user_id)

    # Incentives & deductions
    inc1 = create_incentive(
        partner_id=p1.id,
        incentive_date=today - timedelta(days=9),
        amount=Decimal("500.00"),
        category="Delivery target incentive",
        description="Completed 100 deliveries milestone (demo)",
        actor_user_id=admin_user_id,
        is_demo=True,
    )
    approve_incentive(inc1.id, admin_user_id)

    create_incentive(
        partner_id=p2.id,
        incentive_date=today - timedelta(days=1),
        amount=Decimal("250.00"),
        category="Performance incentive",
        description="Zero late deliveries this week (pending demo)",
        actor_user_id=admin_user_id,
        is_demo=True,
    )

    ded1 = create_deduction(
        partner_id=p1.id,
        deduction_date=today - timedelta(days=7),
        amount=Decimal("200.00"),
        category="Advance recovery",
        description="Weekly fuel advance recovery (demo)",
        actor_user_id=admin_user_id,
        is_demo=True,
    )
    approve_deduction(ded1.id, admin_user_id)

    create_and_approve_adjustment(
        partner_id=p2.id,
        adjustment_date=today - timedelta(days=4),
        direction="credit",
        amount=Decimal("100.00"),
        reason="Correction for missed rain bonus (demo)",
        actor_user_id=admin_user_id,
        auto_approve=True,
        is_demo=True,
    )

    # Payments (leaving partial payable balance on p1 and p2)
    record_payment(
        partner_id=p1.id,
        payment_date=today - timedelta(days=5),
        amount=Decimal("1500.00"),
        payment_method="UPI",
        actor_user_id=admin_user_id,
        reference_number="DEMO-UPI-1001",
        notes="Partial demo payout",
        is_demo=True,
    )
    record_payment(
        partner_id=p2.id,
        payment_date=today - timedelta(days=3),
        amount=Decimal("1200.00"),
        payment_method="Bank Transfer",
        actor_user_id=admin_user_id,
        reference_number="DEMO-NEFT-2002",
        notes="Weekly demo settlement",
        is_demo=True,
    )

    return {
        "partners_created": len(created_partners),
        "credentials": credentials,
        "generated_password": runtime_password if demo_password is None else "(provided by user)",
    }


def clear_demo_data() -> dict:
    """Safely delete ONLY records flagged is_demo=True, preserving all real business data."""
    counts = {}
    try:
        # Delete child financial tables before parent records to satisfy ON DELETE RESTRICT FKs
        for model, name in [
            (LedgerEntry, "ledger_entries"),
            (AuditLog, "audit_logs"),
            (Payment, "payments"),
            (Adjustment, "adjustments"),
            (Deduction, "deductions"),
            (Incentive, "incentives"),
            (DeliveryRecord, "delivery_records"),
            (DeliveryRate, "delivery_rates"),
            (DeliveryPartner, "delivery_partners"),
            (User, "demo_users"),
        ]:
            deleted = db.session.query(model).filter(model.is_demo.is_(True)).delete(
                synchronize_session=False
            )
            counts[name] = deleted
        db.session.commit()
        return counts
    except Exception:
        db.session.rollback()
        raise
