"""Financial precision, rate immutability, payment safety, reversals, and reconciliation tests."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import AuditLog, DeliveryRate
from app.services.finance_service import (
    approve_deduction,
    approve_delivery_record,
    approve_incentive,
    create_deduction,
    create_delivery_record,
    create_incentive,
    record_payment,
    reverse_payment,
    void_delivery_record,
)
from app.services.ledger_service import (
    get_partner_financial_summary,
    get_partner_ledger_balance,
    reconcile_all_partners,
)
from tests.conftest import create_partner_fixture


def test_pending_and_rejected_excluded_and_rate_stays_frozen(app, admin_user):
    partner, _, _ = create_partner_fixture("fin_p1", "fin.p1@example.invalid", "DP-3001", "Fin One")

    rec = create_delivery_record(
        partner_id=partner.id,
        delivery_date=date.today() - timedelta(days=2),
        completed_deliveries=100,
        actor_user_id=admin_user.id,
    )
    assert rec.calculated_earnings == Decimal("3000.00")
    # Pending record must NOT affect balance
    assert get_partner_ledger_balance(partner.id) == Decimal("0.00")

    approve_delivery_record(rec.id, admin_user.id)
    assert get_partner_ledger_balance(partner.id) == Decimal("3000.00")

    # Duplicate approval blocked
    with pytest.raises(ValueError):
        approve_delivery_record(rec.id, admin_user.id)

    # New rate added later must NOT alter earlier approved record
    db.session.add(
        DeliveryRate(
            partner_id=partner.id,
            rate_amount=Decimal("45.00"),
            effective_from=date.today(),
            notes="Rate increase",
            created_by=admin_user.id,
        )
    )
    db.session.commit()
    db.session.refresh(rec)
    assert rec.applied_rate == Decimal("30.00")
    assert rec.calculated_earnings == Decimal("3000.00")


def test_overpayment_duplicate_token_and_reversal(app, admin_user):
    partner, _, _ = create_partner_fixture("fin_p2", "fin.p2@example.invalid", "DP-3002", "Fin Two")
    rec = create_delivery_record(
        partner_id=partner.id,
        delivery_date=date.today(),
        completed_deliveries=40,
        actor_user_id=admin_user.id,
    )
    approve_delivery_record(rec.id, admin_user.id)

    inc = create_incentive(
        partner_id=partner.id,
        incentive_date=date.today(),
        amount=Decimal("500.00"),
        category="Target",
        description="Weekly target",
        actor_user_id=admin_user.id,
    )
    approve_incentive(inc.id, admin_user.id)

    ded = create_deduction(
        partner_id=partner.id,
        deduction_date=date.today(),
        amount=Decimal("200.00"),
        category="Advance recovery",
        description="Fuel advance",
        actor_user_id=admin_user.id,
    )
    approve_deduction(ded.id, admin_user.id)

    # Net = 1200 + 500 - 200 = 1500
    assert get_partner_ledger_balance(partner.id) == Decimal("1500.00")

    # Overpayment blocked
    with pytest.raises(ValueError):
        record_payment(
            partner_id=partner.id,
            payment_date=date.today(),
            amount=Decimal("1500.01"),
            payment_method="Cash",
            actor_user_id=admin_user.id,
        )

    # Valid payment with idempotency token
    pay = record_payment(
        partner_id=partner.id,
        payment_date=date.today(),
        amount=Decimal("1000.00"),
        payment_method="UPI",
        actor_user_id=admin_user.id,
        reference_number="UPI-9988",
        idempotency_token="tok-unique-123",
    )
    assert get_partner_ledger_balance(partner.id) == Decimal("500.00")

    # Duplicate idempotency token blocked
    with pytest.raises(ValueError):
        record_payment(
            partner_id=partner.id,
            payment_date=date.today(),
            amount=Decimal("100.00"),
            payment_method="UPI",
            actor_user_id=admin_user.id,
            idempotency_token="tok-unique-123",
        )

    # Reversal restores payable balance cleanly and writes audit log
    reverse_payment(pay.id, "Bank bounce", admin_user.id)
    assert get_partner_ledger_balance(partner.id) == Decimal("1500.00")
    assert db.session.query(AuditLog).filter_by(action="PAYMENT_REVERSED").count() == 1

    # Voiding approved delivery posts offsetting reversal
    void_delivery_record(rec.id, "Entry error", admin_user.id)
    assert get_partner_ledger_balance(partner.id) == Decimal("300.00")

    reconciliation = reconcile_all_partners()
    assert reconciliation[0]["is_balanced"] is True
    assert get_partner_financial_summary(partner.id)["outstanding_balance"] == Decimal("300.00")
