"""Protected JSON API Blueprint for Chart.js analytics and live backend lookups."""

from datetime import date, timedelta

from flask import Blueprint, abort, jsonify, request
from sqlalchemy import func

from app.extensions import db
from app.models import DeliveryPartner, DeliveryRecord, Payment
from app.services.ledger_service import get_partner_ledger_balance
from app.services.rate_service import get_applicable_rate
from app.utils.auth import admin_required
from app.utils.dates import parse_date_input
from app.utils.money import format_inr

api_bp = Blueprint("api", __name__, url_prefix="/api")


@api_bp.route("/partner/<int:partner_id>/balance")
@admin_required
def partner_balance(partner_id: int):
    partner = db.session.get(DeliveryPartner, partner_id)
    if not partner:
        abort(404)
    balance = get_partner_ledger_balance(partner.id)
    return jsonify(
        {
            "partner_id": partner.id,
            "partner_code": partner.partner_code,
            "full_name": partner.full_name,
            "payable_balance": str(balance),
            "payable_balance_formatted": format_inr(balance),
        }
    )


@api_bp.route("/partner/<int:partner_id>/rate")
@admin_required
def partner_rate(partner_id: int):
    if not db.session.get(DeliveryPartner, partner_id):
        abort(404)
    date_raw = request.args.get("date", "")
    try:
        as_of = parse_date_input(date_raw) or date.today()
    except ValueError:
        as_of = date.today()
    rate = get_applicable_rate(partner_id, as_of)
    return jsonify({"rate": str(rate), "effective_for": as_of.isoformat()})


@api_bp.route("/charts/daily-deliveries")
@admin_required
def chart_daily_deliveries():
    scope = request.args.get("scope", "all")
    days = min(90, max(7, request.args.get("days", 14, type=int)))
    since = date.today() - timedelta(days=days - 1)
    q = db.session.query(
        DeliveryRecord.delivery_date,
        func.coalesce(func.sum(DeliveryRecord.completed_deliveries), 0),
    ).filter(DeliveryRecord.status == "approved", DeliveryRecord.delivery_date >= since)
    if scope == "real":
        q = q.filter(DeliveryRecord.is_demo.is_(False))
    rows = q.group_by(DeliveryRecord.delivery_date).order_by(DeliveryRecord.delivery_date.asc()).all()
    data_map = {r[0]: int(r[1] or 0) for r in rows}

    labels, values = [], []
    for i in range(days):
        d = since + timedelta(days=i)
        labels.append(d.strftime("%d-%m"))
        values.append(data_map.get(d, 0))
    return jsonify({"labels": labels, "values": values})


@api_bp.route("/charts/monthly-overview")
@admin_required
def chart_monthly_overview():
    scope = request.args.get("scope", "all")
    ym_del = func.date_format(DeliveryRecord.delivery_date, "%Y-%m")
    del_q = db.session.query(
        ym_del.label("ym"),
        func.coalesce(func.sum(DeliveryRecord.calculated_earnings), 0),
    ).filter(DeliveryRecord.status == "approved")
    if scope == "real":
        del_q = del_q.filter(DeliveryRecord.is_demo.is_(False))
    del_map = {ym: float(amt) for ym, amt in del_q.group_by(ym_del).all()}

    ym_pay = func.date_format(Payment.payment_date, "%Y-%m")
    pay_q = db.session.query(
        ym_pay.label("ym"),
        func.coalesce(func.sum(Payment.amount), 0),
    ).filter(Payment.status == "paid")
    if scope == "real":
        pay_q = pay_q.filter(Payment.is_demo.is_(False))
    pay_map = {ym: float(amt) for ym, amt in pay_q.group_by(ym_pay).all()}

    months = sorted(set(del_map.keys()) | set(pay_map.keys()))[-6:]
    if not months:
        months = [date.today().strftime("%Y-%m")]
    return jsonify(
        {
            "labels": months,
            "earnings": [del_map.get(m, 0.0) for m in months],
            "payments": [pay_map.get(m, 0.0) for m in months],
        }
    )
