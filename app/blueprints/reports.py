"""Reports Blueprint: 8 real-data financial reports with print, CSV, and PDF exports."""

from flask import Blueprint, Response, current_app, flash, render_template, request

from app.extensions import db
from app.models import DeliveryPartner
from app.services.report_service import (
    REPORT_TYPES,
    build_report,
    export_report_csv,
    export_report_pdf,
)
from app.utils.auth import admin_required
from app.utils.dates import parse_date_input

reports_bp = Blueprint("reports", __name__, url_prefix="/admin/reports")


def _extract_report():
    report_type = request.args.get("type", "partner_earnings")
    if report_type not in REPORT_TYPES:
        report_type = "partner_earnings"
    start_raw = request.args.get("start_date", "")
    end_raw = request.args.get("end_date", "")
    partner_id = request.args.get("partner_id", type=int)
    tx_type = (request.args.get("tx_type") or "").strip() or None
    status = (request.args.get("status") or "").strip() or None
    scope = request.args.get("scope", "all")
    include_demo = scope != "real"

    start_date = parse_date_input(start_raw) if start_raw else None
    end_date = parse_date_input(end_raw) if end_raw else None

    report = build_report(
        report_type=report_type,
        start_date=start_date,
        end_date=end_date,
        partner_id=partner_id,
        tx_type=tx_type,
        status=status,
        include_demo=include_demo,
    )
    filters = {
        "type": report_type,
        "start_date": start_raw,
        "end_date": end_raw,
        "partner_id": partner_id,
        "tx_type": tx_type or "",
        "status": status or "",
        "scope": scope,
    }
    return report, filters


@reports_bp.route("/")
@admin_required
def index():
    report, filters = _extract_report()
    partners_list = db.session.query(DeliveryPartner).order_by(DeliveryPartner.partner_code.asc()).all()
    return render_template(
        "reports/index.html",
        report=report,
        report_types=REPORT_TYPES,
        filters=filters,
        partners=partners_list,
    )


@reports_bp.route("/print")
@admin_required
def print_view():
    report, filters = _extract_report()
    return render_template("reports/print_report.html", report=report, filters=filters)


@reports_bp.route("/export/csv")
@admin_required
def export_csv():
    report, _ = _extract_report()
    csv_data = export_report_csv(report)
    filename = f"{report['report_type']}_report.csv"
    return Response(
        "\ufeff" + csv_data,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@reports_bp.route("/export/pdf")
@admin_required
def export_pdf():
    try:
        report, _ = _extract_report()
        pdf_bytes = export_report_pdf(report, current_app.config["BUSINESS_NAME"])
        filename = f"{report['report_type']}_report.pdf"
        return Response(
            pdf_bytes,
            mimetype="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception:
        flash("PDF export requires ReportLab to be installed from requirements.txt.", "danger")
        return index()
