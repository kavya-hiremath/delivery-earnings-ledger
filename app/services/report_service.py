"""Real SQL-backed reporting engine with safe CSV and ReportLab PDF export."""

import csv
import io
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import func

from app.extensions import db
from app.models import (
    Deduction,
    DeliveryPartner,
    DeliveryRecord,
    Incentive,
    LedgerEntry,
    Payment,
)
from app.services.ledger_service import get_partner_financial_summary
from app.utils.dates import format_date_in
from app.utils.money import ZERO, format_inr, to_decimal
from app.utils.validators import sanitize_csv_cell

REPORT_TYPES = {
    "daily_delivery": "Daily Delivery Report",
    "monthly_delivery": "Monthly Delivery Report",
    "partner_earnings": "Partner-Wise Earnings Report",
    "incentives": "Incentive Report",
    "deductions": "Deduction Report",
    "payments": "Payment Report",
    "outstanding": "Outstanding Balance Report",
    "ledger": "Complete Transaction Ledger Report",
}


def build_report(
    report_type: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    partner_id: Optional[int] = None,
    tx_type: Optional[str] = None,
    status: Optional[str] = None,
    include_demo: bool = True,
) -> dict:
    """Return structured headers, rows, and totals directly from MySQL records."""
    if report_type not in REPORT_TYPES:
        raise ValueError("Unsupported report type requested.")

    title = REPORT_TYPES[report_type]
    headers: list[str] = []
    rows: list[list[str]] = []
    totals: dict[str, str] = {}

    if report_type == "daily_delivery":
        q = db.session.query(
            DeliveryRecord.delivery_date,
            func.count(DeliveryRecord.id),
            func.coalesce(func.sum(DeliveryRecord.completed_deliveries), 0),
            func.coalesce(func.sum(DeliveryRecord.calculated_earnings), 0),
        )
        if start_date:
            q = q.filter(DeliveryRecord.delivery_date >= start_date)
        if end_date:
            q = q.filter(DeliveryRecord.delivery_date <= end_date)
        if partner_id:
            q = q.filter(DeliveryRecord.partner_id == partner_id)
        if status:
            q = q.filter(DeliveryRecord.status == status)
        if not include_demo:
            q = q.filter(DeliveryRecord.is_demo.is_(False))
        data = q.group_by(DeliveryRecord.delivery_date).order_by(DeliveryRecord.delivery_date.desc()).all()
        headers = ["Date", "Entries", "Completed Deliveries", "Calculated Earnings"]
        sum_qty, sum_amt = 0, ZERO
        for d_date, cnt, qty, amt in data:
            sum_qty += int(qty or 0)
            sum_amt += to_decimal(amt)
            rows.append([format_date_in(d_date), str(cnt), str(int(qty or 0)), format_inr(amt)])
        totals = {"Total Deliveries": str(sum_qty), "Total Earnings": format_inr(sum_amt)}

    elif report_type == "monthly_delivery":
        ym_expr = func.date_format(DeliveryRecord.delivery_date, "%Y-%m")
        q = db.session.query(
            ym_expr.label("ym"),
            func.count(DeliveryRecord.id),
            func.coalesce(func.sum(DeliveryRecord.completed_deliveries), 0),
            func.coalesce(func.sum(DeliveryRecord.calculated_earnings), 0),
        )
        if start_date:
            q = q.filter(DeliveryRecord.delivery_date >= start_date)
        if end_date:
            q = q.filter(DeliveryRecord.delivery_date <= end_date)
        if partner_id:
            q = q.filter(DeliveryRecord.partner_id == partner_id)
        if status:
            q = q.filter(DeliveryRecord.status == status)
        else:
            q = q.filter(DeliveryRecord.status == "approved")
        if not include_demo:
            q = q.filter(DeliveryRecord.is_demo.is_(False))
        data = q.group_by(ym_expr).order_by(ym_expr.desc()).all()
        headers = ["Month", "Records", "Completed Deliveries", "Total Earnings"]
        sum_qty, sum_amt = 0, ZERO
        for ym, cnt, qty, amt in data:
            sum_qty += int(qty or 0)
            sum_amt += to_decimal(amt)
            rows.append([ym, str(cnt), str(int(qty or 0)), format_inr(amt)])
        totals = {"Total Deliveries": str(sum_qty), "Total Earnings": format_inr(sum_amt)}

    elif report_type in ("partner_earnings", "outstanding"):
        pq = db.session.query(DeliveryPartner).order_by(DeliveryPartner.partner_code.asc())
        if partner_id:
            pq = pq.filter(DeliveryPartner.id == partner_id)
        if not include_demo:
            pq = pq.filter(DeliveryPartner.is_demo.is_(False))
        partners = pq.all()
        if report_type == "partner_earnings":
            headers = [
                "Partner ID", "Name", "Deliveries", "Delivery Earnings",
                "Incentives", "Deductions", "Net Earnings", "Paid", "Balance",
            ]
        else:
            headers = ["Partner ID", "Name", "Phone", "Net Earnings", "Total Paid", "Outstanding Balance"]
        sum_net, sum_paid, sum_bal = ZERO, ZERO, ZERO
        for p in partners:
            s = get_partner_financial_summary(p.id, start_date, end_date, include_demo=include_demo)
            if report_type == "outstanding" and s["outstanding_balance"] <= ZERO:
                continue
            sum_net += s["net_earnings"]
            sum_paid += s["payments"]
            sum_bal += s["outstanding_balance"]
            if report_type == "partner_earnings":
                rows.append([
                    p.partner_code, p.full_name, str(s["completed_deliveries"]),
                    format_inr(s["delivery_earnings"]), format_inr(s["incentives"]),
                    format_inr(s["deductions"]), format_inr(s["net_earnings"]),
                    format_inr(s["payments"]), format_inr(s["outstanding_balance"]),
                ])
            else:
                rows.append([
                    p.partner_code, p.full_name, p.phone,
                    format_inr(s["net_earnings"]), format_inr(s["payments"]),
                    format_inr(s["outstanding_balance"]),
                ])
        totals = {
            "Total Net Earnings": format_inr(sum_net),
            "Total Paid": format_inr(sum_paid),
            "Total Outstanding": format_inr(sum_bal),
        }

    elif report_type == "incentives":
        q = db.session.query(Incentive).join(DeliveryPartner)
        if start_date:
            q = q.filter(Incentive.incentive_date >= start_date)
        if end_date:
            q = q.filter(Incentive.incentive_date <= end_date)
        if partner_id:
            q = q.filter(Incentive.partner_id == partner_id)
        if status:
            q = q.filter(Incentive.status == status)
        if not include_demo:
            q = q.filter(Incentive.is_demo.is_(False))
        headers = ["Code", "Date", "Partner", "Category", "Description", "Status", "Amount"]
        total_amt = ZERO
        for item in q.order_by(Incentive.incentive_date.desc(), Incentive.id.desc()).all():
            total_amt += to_decimal(item.amount) if item.status == "approved" else ZERO
            rows.append([
                item.incentive_code, format_date_in(item.incentive_date),
                f"{item.partner.partner_code} - {item.partner.full_name}",
                item.category, item.description, item.status.title(), format_inr(item.amount),
            ])
        totals = {"Approved Incentives Total": format_inr(total_amt)}

    elif report_type == "deductions":
        q = db.session.query(Deduction).join(DeliveryPartner)
        if start_date:
            q = q.filter(Deduction.deduction_date >= start_date)
        if end_date:
            q = q.filter(Deduction.deduction_date <= end_date)
        if partner_id:
            q = q.filter(Deduction.partner_id == partner_id)
        if status:
            q = q.filter(Deduction.status == status)
        if not include_demo:
            q = q.filter(Deduction.is_demo.is_(False))
        headers = ["Code", "Date", "Partner", "Category", "Description", "Status", "Amount"]
        total_amt = ZERO
        for item in q.order_by(Deduction.deduction_date.desc(), Deduction.id.desc()).all():
            total_amt += to_decimal(item.amount) if item.status == "approved" else ZERO
            rows.append([
                item.deduction_code, format_date_in(item.deduction_date),
                f"{item.partner.partner_code} - {item.partner.full_name}",
                item.category, item.description, item.status.title(), format_inr(item.amount),
            ])
        totals = {"Approved Deductions Total": format_inr(total_amt)}

    elif report_type == "payments":
        q = db.session.query(Payment).join(DeliveryPartner)
        if start_date:
            q = q.filter(Payment.payment_date >= start_date)
        if end_date:
            q = q.filter(Payment.payment_date <= end_date)
        if partner_id:
            q = q.filter(Payment.partner_id == partner_id)
        if status:
            q = q.filter(Payment.status == status)
        if not include_demo:
            q = q.filter(Payment.is_demo.is_(False))
        headers = ["Payment ID", "Date", "Partner", "Method", "Reference", "Status", "Amount"]
        total_amt = ZERO
        for item in q.order_by(Payment.payment_date.desc(), Payment.id.desc()).all():
            total_amt += to_decimal(item.amount) if item.status == "paid" else ZERO
            rows.append([
                item.payment_code, format_date_in(item.payment_date),
                f"{item.partner.partner_code} - {item.partner.full_name}",
                item.payment_method, item.reference_number or "-",
                item.status.title(), format_inr(item.amount),
            ])
        totals = {"Recorded Payments Total": format_inr(total_amt)}

    elif report_type == "ledger":
        q = db.session.query(LedgerEntry).join(DeliveryPartner)
        if start_date:
            q = q.filter(LedgerEntry.transaction_date >= start_date)
        if end_date:
            q = q.filter(LedgerEntry.transaction_date <= end_date)
        if partner_id:
            q = q.filter(LedgerEntry.partner_id == partner_id)
        if tx_type:
            q = q.filter(LedgerEntry.transaction_type == tx_type)
        if not include_demo:
            q = q.filter(LedgerEntry.is_demo.is_(False))
        headers = [
            "TXN ID", "Date", "Partner", "Type", "Description",
            "Source", "Credit", "Debit", "Running Balance",
        ]
        sum_cr, sum_dr = ZERO, ZERO
        for e in q.order_by(LedgerEntry.transaction_date.asc(), LedgerEntry.id.asc()).all():
            sum_cr += to_decimal(e.credit_amount)
            sum_dr += to_decimal(e.debit_amount)
            rows.append([
                e.transaction_code, format_date_in(e.transaction_date),
                e.partner.partner_code, e.transaction_type.replace("_", " ").title(),
                e.description, e.source_code,
                format_inr(e.credit_amount), format_inr(e.debit_amount),
                format_inr(e.running_balance),
            ])
        totals = {
            "Total Credits": format_inr(sum_cr),
            "Total Debits": format_inr(sum_dr),
            "Net Movement": format_inr((sum_cr - sum_dr).quantize(Decimal("0.01"))),
        }

    return {
        "report_type": report_type,
        "title": title,
        "headers": headers,
        "rows": rows,
        "totals": totals,
        "generated_on": format_date_in(date.today()),
    }


def export_report_csv(report: dict) -> str:
    """Export report dictionary to formula-safe UTF-8 CSV."""
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow([sanitize_csv_cell(report["title"])])
    writer.writerow([f"Generated On: {report['generated_on']}"])
    writer.writerow([])
    writer.writerow([sanitize_csv_cell(h) for h in report["headers"]])
    for row in report["rows"]:
        writer.writerow([sanitize_csv_cell(cell) for cell in row])
    writer.writerow([])
    for label, val in report["totals"].items():
        writer.writerow([sanitize_csv_cell(label), sanitize_csv_cell(val)])
    return output.getvalue()


def export_report_pdf(report: dict, business_name: str = "Delivery Earnings and Payment Ledger") -> bytes:
    """Generate a clean A4 landscape PDF report using ReportLab."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "LedgerTitle",
        parent=styles["Heading1"],
        fontSize=15,
        textColor=colors.HexColor("#0F1F3D"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "LedgerSub",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    cell_style = ParagraphStyle("Cell", parent=styles["Normal"], fontSize=7.5, leading=9.5)

    def _pdf_safe(text: str) -> str:
        # Built-in Helvetica lacks the ₹ glyph, so substitute "Rs. " cleanly for PDF compatibility
        return str(text).replace("₹", "Rs. ")

    elements = [
        Paragraph(_pdf_safe(business_name), sub_style),
        Paragraph(_pdf_safe(report["title"]), title_style),
        Paragraph(_pdf_safe(f"Generated on: {report['generated_on']}"), sub_style),
    ]

    table_data = [[Paragraph(f"<b>{_pdf_safe(h)}</b>", cell_style) for h in report["headers"]]]
    if report["rows"]:
        for r in report["rows"]:
            table_data.append([Paragraph(_pdf_safe(c), cell_style) for c in r])
    else:
        empty_row = ["No records matched the selected filters."] + [""] * (len(report["headers"]) - 1)
        table_data.append([Paragraph(c, cell_style) for c in empty_row])

    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F1F3D")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    elements.append(table)
    elements.append(Spacer(1, 10))

    summary_rows = [[_pdf_safe(k), _pdf_safe(v)] for k, v in report["totals"].items()]
    if summary_rows:
        st = Table(summary_rows, colWidths=[65 * mm, 45 * mm])
        st.setStyle(
            TableStyle([
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ])
        )
        elements.append(st)

    doc.build(elements)
    return buffer.getvalue()
