"""Strictly isolated Delivery Partner Blueprint.

Security guarantee:
- EVERY database query is filtered by `current_user.partner.id` from the server session.
- Request query params or URL IDs trying to specify another partner ALWAYS return 403.
- Partners have strictly read-only access to all financial records.
"""

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from app.extensions import db
from app.models import Deduction, DeliveryRecord, Incentive, LedgerEntry, Payment
from app.services.audit_service import log_audit
from app.services.ledger_service import get_partner_financial_summary, get_partner_ledger_balance
from app.utils.auth import get_current_user, partner_required
from app.utils.dates import parse_date_input
from app.utils.validators import validate_password_strength, validate_phone

partner_bp = Blueprint("partner", __name__, url_prefix="/partner")


def _reject_foreign_partner_param() -> None:
    """Explicitly block attempts to query another partner's ID via query strings."""
    requested_pid = request.args.get("partner_id")
    if requested_pid is not None and str(requested_pid).strip() != "":
        own_id = str(get_current_user().partner.id)
        if str(requested_pid).strip() != own_id:
            abort(403)


@partner_bp.route("/dashboard")
@partner_required
def dashboard():
    _reject_foreign_partner_param()
    partner = get_current_user().partner
    start_raw = request.args.get("start_date", "")
    end_raw = request.args.get("end_date", "")
    start_date = parse_date_input(start_raw) if start_raw else None
    end_date = parse_date_input(end_raw) if end_raw else None

    summary = get_partner_financial_summary(
        partner_id=partner.id, start_date=start_date, end_date=end_date
    )
    recent_deliveries = (
        db.session.query(DeliveryRecord)
        .filter_by(partner_id=partner.id)
        .order_by(DeliveryRecord.delivery_date.desc(), DeliveryRecord.id.desc())
        .limit(8)
        .all()
    )
    recent_payments = (
        db.session.query(Payment)
        .filter_by(partner_id=partner.id)
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
        .limit(8)
        .all()
    )
    return render_template(
        "partner/dashboard.html",
        partner=partner,
        summary=summary,
        recent_deliveries=recent_deliveries,
        recent_payments=recent_payments,
        start_date=start_raw,
        end_date=end_raw,
    )


@partner_bp.route("/records/<section>")
@partner_required
def records(section: str):
    _reject_foreign_partner_param()
    if section not in ("deliveries", "incentives", "deductions", "payments", "ledger"):
        abort(404)
    partner = get_current_user().partner
    start_raw = request.args.get("start_date", "")
    end_raw = request.args.get("end_date", "")
    start_date = parse_date_input(start_raw) if start_raw else None
    end_date = parse_date_input(end_raw) if end_raw else None

    rows = []
    if section == "deliveries":
        q = db.session.query(DeliveryRecord).filter_by(partner_id=partner.id)
        if start_date:
            q = q.filter(DeliveryRecord.delivery_date >= start_date)
        if end_date:
            q = q.filter(DeliveryRecord.delivery_date <= end_date)
        rows = q.order_by(DeliveryRecord.delivery_date.desc(), DeliveryRecord.id.desc()).all()
    elif section == "incentives":
        q = db.session.query(Incentive).filter_by(partner_id=partner.id)
        if start_date:
            q = q.filter(Incentive.incentive_date >= start_date)
        if end_date:
            q = q.filter(Incentive.incentive_date <= end_date)
        rows = q.order_by(Incentive.incentive_date.desc(), Incentive.id.desc()).all()
    elif section == "deductions":
        q = db.session.query(Deduction).filter_by(partner_id=partner.id)
        if start_date:
            q = q.filter(Deduction.deduction_date >= start_date)
        if end_date:
            q = q.filter(Deduction.deduction_date <= end_date)
        rows = q.order_by(Deduction.deduction_date.desc(), Deduction.id.desc()).all()
    elif section == "payments":
        q = db.session.query(Payment).filter_by(partner_id=partner.id)
        if start_date:
            q = q.filter(Payment.payment_date >= start_date)
        if end_date:
            q = q.filter(Payment.payment_date <= end_date)
        rows = q.order_by(Payment.payment_date.desc(), Payment.id.desc()).all()
    elif section == "ledger":
        q = db.session.query(LedgerEntry).filter_by(partner_id=partner.id)
        if start_date:
            q = q.filter(LedgerEntry.transaction_date >= start_date)
        if end_date:
            q = q.filter(LedgerEntry.transaction_date <= end_date)
        rows = q.order_by(LedgerEntry.transaction_date.asc(), LedgerEntry.id.asc()).all()

    summary = get_partner_financial_summary(partner_id=partner.id, start_date=start_date, end_date=end_date)
    return render_template(
        "partner/records.html",
        partner=partner,
        section=section,
        rows=rows,
        summary=summary,
        start_date=start_raw,
        end_date=end_raw,
    )


@partner_bp.route("/payments/<int:payment_id>/receipt")
@partner_required
def payment_receipt(payment_id: int):
    """Strictly verify payment ownership before rendering receipt."""
    partner = get_current_user().partner
    payment = db.session.get(Payment, payment_id)
    if not payment:
        abort(404)
    if payment.partner_id != partner.id:
        abort(403)
    current_balance = get_partner_ledger_balance(partner.id)
    return render_template(
        "finance/payment_receipt.html",
        payment=payment,
        current_balance=current_balance,
        back_url=url_for("partner.records", section="payments"),
    )


@partner_bp.route("/profile", methods=["GET", "POST"])
@partner_required
def profile():
    user = get_current_user()
    partner = user.partner

    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "update_contact":
                new_phone = validate_phone(request.form.get("phone"))
                new_address = (request.form.get("address") or "").strip()[:255]
                old = {"phone": partner.phone, "address": partner.address}
                partner.phone = new_phone
                partner.address = new_address
                log_audit(
                    "PARTNER_SELF_UPDATE",
                    "delivery_partner",
                    partner.partner_code,
                    user.id,
                    previous_value=old,
                    new_value={"phone": new_phone, "address": new_address},
                    is_demo=partner.is_demo,
                )
                db.session.commit()
                flash("Your contact details have been updated.", "success")
            elif action == "change_password":
                current_pw = request.form.get("current_password") or ""
                new_pw = request.form.get("new_password") or ""
                confirm_pw = request.form.get("confirm_password") or ""
                if not user.check_password(current_pw):
                    raise ValueError("Your current password is incorrect.")
                if new_pw != confirm_pw:
                    raise ValueError("New passwords do not match.")
                validate_password_strength(new_pw)
                user.set_password(new_pw)
                log_audit("PASSWORD_CHANGED", "user", user.id, user.id, is_demo=user.is_demo)
                db.session.commit()
                flash("Password changed successfully.", "success")
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")
        return redirect(url_for("partner.profile"))

    return render_template("partner/profile.html", user=user, partner=partner)
