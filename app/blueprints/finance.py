"""Finance Blueprint: deliveries, earnings, incentives, deductions, adjustments, payments, receipts, ledger."""

import secrets
from datetime import date

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for

from app.extensions import db
from app.models import (
    Adjustment,
    Deduction,
    DeliveryPartner,
    DeliveryRecord,
    Incentive,
    LedgerEntry,
    Payment,
)
from app.services.finance_service import (
    approve_adjustment,
    approve_deduction,
    approve_delivery_record,
    approve_incentive,
    create_and_approve_adjustment,
    create_deduction,
    create_delivery_record,
    create_incentive,
    record_payment,
    reject_deduction,
    reject_delivery_record,
    reject_incentive,
    reverse_payment,
    void_delivery_record,
)
from app.services.ledger_service import get_partner_financial_summary, get_partner_ledger_balance
from app.utils.auth import admin_required, get_current_user
from app.utils.dates import parse_date_input
from app.utils.validators import (
    validate_positive_amount,
    validate_positive_int,
    validate_required_text,
)

finance_bp = Blueprint("finance", __name__, url_prefix="/admin")


# ---------------------------------------------------------------------------
# Delivery Records
# ---------------------------------------------------------------------------

@finance_bp.route("/deliveries", methods=["GET", "POST"])
@admin_required
def deliveries():
    actor = get_current_user()
    if request.method == "POST":
        try:
            partner_id = int(request.form.get("partner_id", "0"))
            delivery_date = parse_date_input(request.form.get("delivery_date")) or date.today()
            qty = validate_positive_int(request.form.get("completed_deliveries"), "Completed deliveries")
            # Frontend earnings preview is intentionally IGNORED; backend computes authoritatively.
            batch_ref = request.form.get("batch_reference")
            notes = request.form.get("notes")
            rec = create_delivery_record(
                partner_id=partner_id,
                delivery_date=delivery_date,
                completed_deliveries=qty,
                actor_user_id=actor.id,
                batch_reference=batch_ref,
                notes=notes,
            )
            flash(
                f"Delivery record {rec.record_code} saved (Pending Approval). "
                f"Calculated earnings: ₹{rec.calculated_earnings:.2f}.",
                "success",
            )
            return redirect(url_for("finance.deliveries"))
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")

    partner_filter = request.args.get("partner_id", type=int)
    status_filter = request.args.get("status", "")
    start_raw = request.args.get("start_date", "")
    end_raw = request.args.get("end_date", "")
    page = max(1, request.args.get("page", 1, type=int))

    q = db.session.query(DeliveryRecord).join(DeliveryPartner)
    if partner_filter:
        q = q.filter(DeliveryRecord.partner_id == partner_filter)
    if status_filter in ("pending", "approved", "rejected", "voided"):
        q = q.filter(DeliveryRecord.status == status_filter)
    if start_raw:
        q = q.filter(DeliveryRecord.delivery_date >= parse_date_input(start_raw))
    if end_raw:
        q = q.filter(DeliveryRecord.delivery_date <= parse_date_input(end_raw))

    pagination = q.order_by(DeliveryRecord.delivery_date.desc(), DeliveryRecord.id.desc()).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )
    partners_list = db.session.query(DeliveryPartner).order_by(DeliveryPartner.full_name.asc()).all()
    return render_template(
        "finance/deliveries.html",
        pagination=pagination,
        records=pagination.items,
        partners=partners_list,
        partner_filter=partner_filter,
        status_filter=status_filter,
        start_date=start_raw,
        end_date=end_raw,
        today=date.today().isoformat(),
    )


@finance_bp.route("/deliveries/<int:record_id>")
@admin_required
def delivery_detail(record_id: int):
    record = db.session.get(DeliveryRecord, record_id)
    if not record:
        abort(404)
    ledger_entries = (
        db.session.query(LedgerEntry)
        .filter_by(source_type="delivery_record", source_id=record.id)
        .order_by(LedgerEntry.id.asc())
        .all()
    )
    return render_template("finance/delivery_detail.html", record=record, ledger_entries=ledger_entries)


@finance_bp.route("/deliveries/<int:record_id>/approve", methods=["POST"])
@admin_required
def delivery_approve(record_id: int):
    actor = get_current_user()
    try:
        rec = approve_delivery_record(record_id, actor.id)
        flash(f"Delivery {rec.record_code} approved and posted to ledger (₹{rec.calculated_earnings:.2f}).", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(request.referrer or url_for("finance.deliveries"))


@finance_bp.route("/deliveries/<int:record_id>/reject", methods=["POST"])
@admin_required
def delivery_reject(record_id: int):
    actor = get_current_user()
    try:
        rec = reject_delivery_record(record_id, request.form.get("reason", ""), actor.id)
        flash(f"Delivery {rec.record_code} rejected.", "info")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(request.referrer or url_for("finance.deliveries"))


@finance_bp.route("/deliveries/<int:record_id>/void", methods=["POST"])
@admin_required
def delivery_void(record_id: int):
    actor = get_current_user()
    try:
        rec = void_delivery_record(record_id, request.form.get("reason", ""), actor.id)
        flash(f"Delivery {rec.record_code} voided with a traceable reversal entry.", "warning")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("finance.delivery_detail", record_id=record_id))


# ---------------------------------------------------------------------------
# Earnings Overview
# ---------------------------------------------------------------------------

@finance_bp.route("/earnings")
@admin_required
def earnings():
    start_raw = request.args.get("start_date", "")
    end_raw = request.args.get("end_date", "")
    start_date = parse_date_input(start_raw) if start_raw else None
    end_date = parse_date_input(end_raw) if end_raw else None

    overall = get_partner_financial_summary(start_date=start_date, end_date=end_date)
    partners_list = db.session.query(DeliveryPartner).order_by(DeliveryPartner.partner_code.asc()).all()
    breakdown = [
        {"partner": p, "summary": get_partner_financial_summary(p.id, start_date, end_date)}
        for p in partners_list
    ]
    return render_template(
        "finance/earnings.html",
        overall=overall,
        breakdown=breakdown,
        start_date=start_raw,
        end_date=end_raw,
    )


# ---------------------------------------------------------------------------
# Incentives
# ---------------------------------------------------------------------------

@finance_bp.route("/incentives", methods=["GET", "POST"])
@admin_required
def incentives():
    actor = get_current_user()
    if request.method == "POST":
        try:
            partner_id = int(request.form.get("partner_id", "0"))
            inc_date = parse_date_input(request.form.get("incentive_date")) or date.today()
            amount = validate_positive_amount(request.form.get("amount"), "Incentive amount")
            category = validate_required_text(request.form.get("category"), "Category", 60)
            description = validate_required_text(request.form.get("description"), "Description", 255)
            item = create_incentive(
                partner_id=partner_id,
                incentive_date=inc_date,
                amount=amount,
                category=category,
                description=description,
                actor_user_id=actor.id,
            )
            flash(f"Incentive {item.incentive_code} added (Pending Approval).", "success")
            return redirect(url_for("finance.incentives"))
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")

    items = db.session.query(Incentive).order_by(Incentive.incentive_date.desc(), Incentive.id.desc()).all()
    partners_list = db.session.query(DeliveryPartner).order_by(DeliveryPartner.full_name.asc()).all()
    return render_template("finance/incentives.html", items=items, partners=partners_list, today=date.today().isoformat())


@finance_bp.route("/incentives/<int:incentive_id>/approve", methods=["POST"])
@admin_required
def incentive_approve(incentive_id: int):
    try:
        item = approve_incentive(incentive_id, get_current_user().id)
        flash(f"Incentive {item.incentive_code} approved and credited to ledger.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(request.referrer or url_for("finance.incentives"))


@finance_bp.route("/incentives/<int:incentive_id>/reject", methods=["POST"])
@admin_required
def incentive_reject(incentive_id: int):
    try:
        item = reject_incentive(incentive_id, request.form.get("reason", ""), get_current_user().id)
        flash(f"Incentive {item.incentive_code} rejected.", "info")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(request.referrer or url_for("finance.incentives"))


# ---------------------------------------------------------------------------
# Deductions
# ---------------------------------------------------------------------------

@finance_bp.route("/deductions", methods=["GET", "POST"])
@admin_required
def deductions():
    actor = get_current_user()
    if request.method == "POST":
        try:
            partner_id = int(request.form.get("partner_id", "0"))
            ded_date = parse_date_input(request.form.get("deduction_date")) or date.today()
            amount = validate_positive_amount(request.form.get("amount"), "Deduction amount")
            category = validate_required_text(request.form.get("category"), "Category", 60)
            description = validate_required_text(request.form.get("description"), "Description", 255)
            item = create_deduction(
                partner_id=partner_id,
                deduction_date=ded_date,
                amount=amount,
                category=category,
                description=description,
                actor_user_id=actor.id,
            )
            flash(f"Deduction {item.deduction_code} added (Pending Approval).", "success")
            return redirect(url_for("finance.deductions"))
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")

    items = db.session.query(Deduction).order_by(Deduction.deduction_date.desc(), Deduction.id.desc()).all()
    partners_list = db.session.query(DeliveryPartner).order_by(DeliveryPartner.full_name.asc()).all()
    return render_template("finance/deductions.html", items=items, partners=partners_list, today=date.today().isoformat())


@finance_bp.route("/deductions/<int:deduction_id>/approve", methods=["POST"])
@admin_required
def deduction_approve(deduction_id: int):
    try:
        item = approve_deduction(deduction_id, get_current_user().id)
        flash(f"Deduction {item.deduction_code} approved and debited in ledger.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(request.referrer or url_for("finance.deductions"))


@finance_bp.route("/deductions/<int:deduction_id>/reject", methods=["POST"])
@admin_required
def deduction_reject(deduction_id: int):
    try:
        item = reject_deduction(deduction_id, request.form.get("reason", ""), get_current_user().id)
        flash(f"Deduction {item.deduction_code} rejected.", "info")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(request.referrer or url_for("finance.deductions"))


# ---------------------------------------------------------------------------
# Adjustments
# ---------------------------------------------------------------------------

@finance_bp.route("/adjustments", methods=["GET", "POST"])
@admin_required
def adjustments():
    actor = get_current_user()
    if request.method == "POST":
        try:
            partner_id = int(request.form.get("partner_id", "0"))
            adj_date = parse_date_input(request.form.get("adjustment_date")) or date.today()
            direction = request.form.get("direction", "")
            amount = validate_positive_amount(request.form.get("amount"), "Adjustment amount")
            reason = validate_required_text(request.form.get("reason"), "Adjustment reason", 255)
            adj = create_and_approve_adjustment(
                partner_id=partner_id,
                adjustment_date=adj_date,
                direction=direction,
                amount=amount,
                reason=reason,
                actor_user_id=actor.id,
                auto_approve=False,
            )
            flash(f"Adjustment {adj.adjustment_code} created (Pending Approval).", "success")
            return redirect(url_for("finance.adjustments"))
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")

    items = db.session.query(Adjustment).order_by(Adjustment.adjustment_date.desc(), Adjustment.id.desc()).all()
    partners_list = db.session.query(DeliveryPartner).order_by(DeliveryPartner.full_name.asc()).all()
    return render_template("finance/adjustments.html", items=items, partners=partners_list, today=date.today().isoformat())


@finance_bp.route("/adjustments/<int:adjustment_id>/approve", methods=["POST"])
@admin_required
def adjustment_approve(adjustment_id: int):
    try:
        adj = approve_adjustment(adjustment_id, get_current_user().id)
        flash(f"Adjustment {adj.adjustment_code} approved and posted to ledger.", "success")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("finance.adjustments"))


# ---------------------------------------------------------------------------
# Payments & Receipts
# ---------------------------------------------------------------------------

@finance_bp.route("/payments", methods=["GET", "POST"])
@admin_required
def payments():
    actor = get_current_user()
    if request.method == "POST":
        try:
            partner_id = int(request.form.get("partner_id", "0"))
            pay_date = parse_date_input(request.form.get("payment_date")) or date.today()
            amount = validate_positive_amount(request.form.get("amount"), "Payment amount")
            method = request.form.get("payment_method", "")
            ref = request.form.get("reference_number")
            notes = request.form.get("notes")
            token = request.form.get("idempotency_token")

            payment = record_payment(
                partner_id=partner_id,
                payment_date=pay_date,
                amount=amount,
                payment_method=method,
                actor_user_id=actor.id,
                reference_number=ref,
                notes=notes,
                idempotency_token=token,
            )
            flash(f"Payment {payment.payment_code} of ₹{payment.amount:.2f} recorded.", "success")
            return redirect(url_for("finance.payment_receipt", payment_id=payment.id))
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")

    partner_filter = request.args.get("partner_id", type=int)
    q = db.session.query(Payment).join(DeliveryPartner)
    if partner_filter:
        q = q.filter(Payment.partner_id == partner_filter)
    payment_rows = q.order_by(Payment.payment_date.desc(), Payment.id.desc()).all()

    partners_list = db.session.query(DeliveryPartner).order_by(DeliveryPartner.full_name.asc()).all()
    balances = {p.id: get_partner_ledger_balance(p.id) for p in partners_list}

    return render_template(
        "finance/payments.html",
        payments=payment_rows,
        partners=partners_list,
        balances=balances,
        partner_filter=partner_filter,
        idempotency_token=secrets.token_hex(16),
        today=date.today().isoformat(),
    )


@finance_bp.route("/payments/<int:payment_id>/receipt")
@admin_required
def payment_receipt(payment_id: int):
    payment = db.session.get(Payment, payment_id)
    if not payment:
        abort(404)
    current_balance = get_partner_ledger_balance(payment.partner_id)
    return render_template(
        "finance/payment_receipt.html",
        payment=payment,
        current_balance=current_balance,
        back_url=url_for("finance.payments"),
    )


@finance_bp.route("/payments/<int:payment_id>/reverse", methods=["POST"])
@admin_required
def payment_reverse(payment_id: int):
    try:
        payment = reverse_payment(payment_id, request.form.get("reason", ""), get_current_user().id)
        flash(f"Payment {payment.payment_code} reversed with an offsetting ledger credit.", "warning")
    except ValueError as exc:
        flash(str(exc), "danger")
    return redirect(url_for("finance.payments"))


# ---------------------------------------------------------------------------
# Individual Financial Ledger
# ---------------------------------------------------------------------------

@finance_bp.route("/ledger")
@admin_required
def ledger():
    partner_id = request.args.get("partner_id", type=int)
    tx_type = request.args.get("tx_type", "")
    start_raw = request.args.get("start_date", "")
    end_raw = request.args.get("end_date", "")

    partners_list = db.session.query(DeliveryPartner).order_by(DeliveryPartner.partner_code.asc()).all()
    selected_partner = db.session.get(DeliveryPartner, partner_id) if partner_id else None

    q = db.session.query(LedgerEntry).join(DeliveryPartner)
    if partner_id:
        q = q.filter(LedgerEntry.partner_id == partner_id)
    if tx_type:
        q = q.filter(LedgerEntry.transaction_type == tx_type)
    if start_raw:
        q = q.filter(LedgerEntry.transaction_date >= parse_date_input(start_raw))
    if end_raw:
        q = q.filter(LedgerEntry.transaction_date <= parse_date_input(end_raw))

    entries = q.order_by(LedgerEntry.transaction_date.asc(), LedgerEntry.id.asc()).all()
    summary = get_partner_financial_summary(partner_id=partner_id) if partner_id else None
    return render_template(
        "finance/ledger.html",
        partners=partners_list,
        selected_partner=selected_partner,
        entries=entries,
        summary=summary,
        partner_id=partner_id,
        tx_type=tx_type,
        start_date=start_raw,
        end_date=end_raw,
    )
