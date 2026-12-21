"""Reports generation, CSV download, and ReportLab PDF export tests (requires MySQL)."""

from datetime import date
from decimal import Decimal

from app.services.finance_service import approve_delivery_record, create_delivery_record, record_payment
from app.services.report_service import REPORT_TYPES, build_report
from tests.conftest import create_partner_fixture, login_as


def test_all_eight_reports_and_exports(client, app, admin_user, admin_credentials):
    partner, _, _ = create_partner_fixture("rep_p", "rep.p@example.invalid", "DP-4001", "Report Partner")
    rec = create_delivery_record(
        partner_id=partner.id,
        delivery_date=date.today(),
        completed_deliveries=20,
        actor_user_id=admin_user.id,
    )
    approve_delivery_record(rec.id, admin_user.id)
    record_payment(
        partner_id=partner.id,
        payment_date=date.today(),
        amount=Decimal("200.00"),
        payment_method="Bank Transfer",
        actor_user_id=admin_user.id,
        reference_number="NEFT-123",
    )

    for rtype in REPORT_TYPES.keys():
        report = build_report(rtype)
        assert report["headers"]
        assert isinstance(report["rows"], list)

    login_as(client, admin_credentials["username"], admin_credentials["password"])
    csv_resp = client.get("/admin/reports/export/csv?type=partner_earnings")
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.content_type
    assert b"DP-4001" in csv_resp.data

    pdf_resp = client.get("/admin/reports/export/pdf?type=outstanding")
    assert pdf_resp.status_code == 200
    assert "application/pdf" in pdf_resp.content_type
    assert pdf_resp.data.startswith(b"%PDF")
