"""Database initialization, migration, constraint, and demo-data isolation tests (requires MySQL)."""

from decimal import Decimal

import pytest
from flask_migrate import downgrade, upgrade
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import DeliveryPartner, DeliveryRate, LedgerEntry, User
from app.services.demo_service import clear_demo_data, seed_demo_data
from app.services.finance_service import approve_delivery_record, create_delivery_record
from datetime import date


EXPECTED_TABLES = {
    "users",
    "delivery_partners",
    "delivery_rates",
    "delivery_records",
    "incentives",
    "deductions",
    "adjustments",
    "payments",
    "ledger_entries",
    "audit_logs",
}


def test_all_tables_exist(app):
    inspector = inspect(db.engine)
    tables = set(inspector.get_table_names())
    assert EXPECTED_TABLES.issubset(tables)


def test_alembic_upgrade_downgrade_cycle(app):
    db.drop_all()
    upgrade(directory="migrations")
    tables_after_upgrade = set(inspect(db.engine).get_table_names())
    assert EXPECTED_TABLES.issubset(tables_after_upgrade)

    downgrade(directory="migrations", revision="base")
    tables_after_downgrade = set(inspect(db.engine).get_table_names())
    assert not EXPECTED_TABLES.intersection(tables_after_downgrade)

    upgrade(directory="migrations")
    assert EXPECTED_TABLES.issubset(set(inspect(db.engine).get_table_names()))


def test_ledger_unique_constraint_prevents_duplicates(app, admin_user):
    from tests.conftest import create_partner_fixture

    partner, _, _ = create_partner_fixture("uniq_p1", "uniq_p1@example.invalid", "DP-9001", "Uniq One")
    rec = create_delivery_record(
        partner_id=partner.id,
        delivery_date=date.today(),
        completed_deliveries=10,
        actor_user_id=admin_user.id,
    )
    approve_delivery_record(rec.id, admin_user.id)

    duplicate = LedgerEntry(
        transaction_code="TXN-DUP-001",
        partner_id=partner.id,
        transaction_date=date.today(),
        transaction_type="delivery_earning",
        entry_nature="original",
        description="Duplicate attempt",
        credit_amount=Decimal("300.00"),
        debit_amount=Decimal("0.00"),
        running_balance=Decimal("300.00"),
        source_type="delivery_record",
        source_id=rec.id,
        source_code=rec.record_code,
        created_by=admin_user.id,
    )
    db.session.add(duplicate)
    with pytest.raises(IntegrityError):
        db.session.commit()
    db.session.rollback()


def test_demo_data_is_isolated_and_cleanly_removable(app, admin_user):
    from tests.conftest import create_partner_fixture

    real_partner, _, _ = create_partner_fixture("real_p", "real.p@example.invalid", "DP-REAL1", "Real Partner")
    seed_demo_data(admin_user.id)

    assert db.session.query(DeliveryPartner).filter_by(is_demo=True).count() == 3
    assert db.session.query(DeliveryPartner).filter_by(is_demo=False).count() == 1

    clear_demo_data()
    assert db.session.query(DeliveryPartner).filter_by(is_demo=True).count() == 0
    assert db.session.query(DeliveryPartner).filter_by(id=real_partner.id).count() == 1
    assert db.session.query(User).filter_by(id=admin_user.id).count() == 1
