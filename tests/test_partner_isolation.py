"""Explicit cross-partner URL-tampering and authorization isolation tests (requires MySQL)."""

from datetime import date
from decimal import Decimal

from app.services.finance_service import (
    approve_delivery_record,
    create_delivery_record,
    record_payment,
)
from tests.conftest import create_partner_fixture, login_as


def test_partner_cannot_access_other_partner_records_via_url_tampering(client, app, admin_user):
    p_a, user_a, pw_a = create_partner_fixture("rider_a", "rider.a@example.invalid", "DP-A001", "Rider Alpha")
    p_b, _user_b, _pw_b = create_partner_fixture("rider_b", "rider.b@example.invalid", "DP-B001", "Rider Beta")

    # Seed approved earnings + payment for Partner B
    rec_b = create_delivery_record(
        partner_id=p_b.id,
        delivery_date=date.today(),
        completed_deliveries=50,
        actor_user_id=admin_user.id,
    )
    approve_delivery_record(rec_b.id, admin_user.id)
    pay_b = record_payment(
        partner_id=p_b.id,
        payment_date=date.today(),
        amount=Decimal("500.00"),
        payment_method="UPI",
        actor_user_id=admin_user.id,
        reference_number="SECRET-BETA-REF",
    )

    # Sign in strictly as Partner A
    login_as(client, user_a.username, pw_a)

    # 1. Attempting Partner B's payment receipt directly by URL ID -> 403
    assert client.get(f"/partner/payments/{pay_b.id}/receipt").status_code == 403

    # 2. Attempting query-string tampering across every partner section -> 403
    tampered_urls = [
        f"/partner/dashboard?partner_id={p_b.id}",
        f"/partner/records/deliveries?partner_id={p_b.id}",
        f"/partner/records/incentives?partner_id={p_b.id}",
        f"/partner/records/deductions?partner_id={p_b.id}",
        f"/partner/records/payments?partner_id={p_b.id}",
        f"/partner/records/ledger?partner_id={p_b.id}",
    ]
    for url in tampered_urls:
        resp = client.get(url)
        assert resp.status_code == 403, f"Expected 403 for tampered URL {url}, got {resp.status_code}"

    # 3. Admin ledger & API routes must block Partner A -> 403
    assert client.get(f"/admin/partners/{p_b.id}").status_code == 403
    assert client.get(f"/admin/ledger?partner_id={p_b.id}").status_code == 403
    assert client.get(f"/admin/payments/{pay_b.id}/receipt").status_code == 403
    assert client.get(f"/api/partner/{p_b.id}/balance").status_code == 403
    assert client.get(f"/api/partner/{p_b.id}/rate").status_code == 403

    # 4. Partner A's own views must contain zero leaked data from Partner B
    own_ledger = client.get("/partner/records/ledger")
    assert own_ledger.status_code == 200
    body = own_ledger.data.decode("utf-8")
    assert "SECRET-BETA-REF" not in body
    assert "Rider Beta" not in body
    assert "DP-B001" not in body
