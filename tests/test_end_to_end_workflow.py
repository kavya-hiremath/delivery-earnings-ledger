"""Complete End-to-End Business Workflow Test (requires MySQL).

Continuous flow verified:
1. Admin login
2. Partner creation
3. Delivery submission (tampered frontend amount ignored) & approval
4. Backend Decimal earnings calculation
5. Incentive creation & approval
6. Deduction creation & approval
7. Payment recording & ledger balance update
8. Reconciliation check (₹0.00 variance)
9. Partner login verifying exact personal figures
10. Admin CSV & PDF report generation
"""

from datetime import date
from decimal import Decimal

from app.models import DeliveryPartner, DeliveryRecord
from app.extensions import db
from app.services.ledger_service import get_partner_ledger_balance, reconcile_all_partners
from tests.conftest import extract_csrf, login_as


def test_complete_end_to_end_workflow(client, app, admin_user, admin_credentials):
    # 1. Admin login
    res = login_as(client, admin_credentials["username"], admin_credentials["password"])
    assert res.status_code == 302

    # 2. Partner creation via HTTP form
    form_page = client.get("/admin/partners/new")
    token = extract_csrf(form_page.data)
    create_resp = client.post(
        "/admin/partners/new",
        data={
            "csrf_token": token,
            "partner_code": "DP-E2E1",
            "full_name": "Kiran Patel",
            "phone": "9876501234",
            "email": "kiran.e2e@example.invalid",
            "address": "MG Road, Bengaluru",
            "joining_date": date.today().isoformat(),
            "username": "kiran_e2e",
            "password": "PartnerPass123",
            "is_active": "1",
        },
        follow_redirects=True,
    )
    assert create_resp.status_code == 200
    partner = db.session.query(DeliveryPartner).filter_by(partner_code="DP-E2E1").one()

    # 3. Delivery submission including a tampered frontend field (must be ignored)
    del_page = client.get("/admin/deliveries")
    token = extract_csrf(del_page.data)
    client.post(
        "/admin/deliveries",
        data={
            "csrf_token": token,
            "partner_id": str(partner.id),
            "delivery_date": date.today().isoformat(),
            "completed_deliveries": "100",
            "calculated_earnings": "999999.00",  # Tampered client field -> ignored!
        },
        follow_redirects=True,
    )
    rec = db.session.query(DeliveryRecord).filter_by(partner_id=partner.id).one()
    assert rec.calculated_earnings == Decimal("3000.00")

    # Approve delivery
    detail_page = client.get(f"/admin/deliveries/{rec.id}")
    token = extract_csrf(detail_page.data)
    client.post(f"/admin/deliveries/{rec.id}/approve", data={"csrf_token": token}, follow_redirects=True)
    assert get_partner_ledger_balance(partner.id) == Decimal("3000.00")

    # 5. Add & approve incentive (₹500)
    inc_page = client.get("/admin/incentives")
    token = extract_csrf(inc_page.data)
    client.post(
        "/admin/incentives",
        data={
            "csrf_token": token,
            "partner_id": str(partner.id),
            "incentive_date": date.today().isoformat(),
            "amount": "500.00",
            "category": "Delivery target incentive",
            "description": "100 deliveries bonus",
        },
        follow_redirects=True,
    )
    from app.models import Incentive, Deduction
    inc = db.session.query(Incentive).filter_by(partner_id=partner.id).one()
    token = extract_csrf(client.get("/admin/incentives").data)
    client.post(f"/admin/incentives/{inc.id}/approve", data={"csrf_token": token}, follow_redirects=True)

    # 6. Add & approve deduction (₹200)
    token = extract_csrf(client.get("/admin/deductions").data)
    client.post(
        "/admin/deductions",
        data={
            "csrf_token": token,
            "partner_id": str(partner.id),
            "deduction_date": date.today().isoformat(),
            "amount": "200.00",
            "category": "Advance recovery",
            "description": "Fuel advance",
        },
        follow_redirects=True,
    )
    ded = db.session.query(Deduction).filter_by(partner_id=partner.id).one()
    token = extract_csrf(client.get("/admin/deductions").data)
    client.post(f"/admin/deductions/{ded.id}/approve", data={"csrf_token": token}, follow_redirects=True)

    # Net should be 3000 + 500 - 200 = ₹3,300.00
    assert get_partner_ledger_balance(partner.id) == Decimal("3300.00")

    # 7. Record payment (₹1,300) -> closing balance ₹2,000.00
    pay_page = client.get("/admin/payments")
    token = extract_csrf(pay_page.data)
    client.post(
        "/admin/payments",
        data={
            "csrf_token": token,
            "partner_id": str(partner.id),
            "payment_date": date.today().isoformat(),
            "amount": "1300.00",
            "payment_method": "UPI",
            "reference_number": "UPI-E2E-777",
            "idempotency_token": "e2e-pay-tok-001",
        },
        follow_redirects=True,
    )
    assert get_partner_ledger_balance(partner.id) == Decimal("2000.00")

    # 8. Reconciliation check
    reconciled = reconcile_all_partners()
    assert len(reconciled) == 1
    assert reconciled[0]["is_balanced"] is True

    # 10. Generate CSV & PDF reports
    assert client.get("/admin/reports/export/csv?type=ledger").status_code == 200
    pdf_resp = client.get("/admin/reports/export/pdf?type=partner_earnings")
    assert pdf_resp.status_code == 200
    assert pdf_resp.data.startswith(b"%PDF")

    # Logout admin & log in as partner
    token = extract_csrf(client.get("/admin/dashboard").data)
    client.post("/logout", data={"csrf_token": token})

    # 9. Partner login verifies exact personal balance (₹2,000.00)
    p_login = login_as(client, "kiran_e2e", "PartnerPass123")
    assert p_login.status_code == 302
    dash = client.get("/partner/dashboard")
    assert dash.status_code == 200
    html = dash.data.decode("utf-8")
    assert "DP-E2E1" in html
    assert "₹2,000.00" in html
    assert "₹3,000.00" in html
