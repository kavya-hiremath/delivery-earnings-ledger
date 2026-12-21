"""Administrator Blueprint: dashboard, partner CRUD, rates, audit logs, reconciliation."""

from datetime import date, timedelta

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from sqlalchemy import func, or_

from app.extensions import db
from app.models import (
    AuditLog,
    Deduction,
    DeliveryPartner,
    DeliveryRate,
    DeliveryRecord,
    Incentive,
    LedgerEntry,
    Payment,
    User,
)
from app.services.audit_service import log_audit
from app.services.ledger_service import get_partner_financial_summary, reconcile_all_partners
from app.utils.auth import admin_required, get_current_user
from app.utils.dates import parse_date_input
from app.utils.validators import (
    validate_email,
    validate_non_negative_amount,
    validate_password_strength,
    validate_phone,
    validate_required_text,
    validate_username,
)

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _generate_partner_code() -> str:
    last = (
        db.session.query(DeliveryPartner)
        .filter(DeliveryPartner.partner_code.like("DP-%"))
        .order_by(DeliveryPartner.id.desc())
        .first()
    )
    if last and last.partner_code.split("-")[-1].isdigit():
        num = int(last.partner_code.split("-")[-1]) + 1
    else:
        num = 1001
    while db.session.query(DeliveryPartner).filter_by(partner_code=f"DP-{num}").first():
        num += 1
    return f"DP-{num}"


@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    start_raw = request.args.get("start_date", "")
    end_raw = request.args.get("end_date", "")
    data_scope = request.args.get("scope", "all")
    include_demo = data_scope != "real"

    start_date = None
    end_date = None
    try:
        start_date = parse_date_input(start_raw) if start_raw else None
        end_date = parse_date_input(end_raw) if end_raw else None
    except ValueError as exc:
        flash(str(exc), "warning")

    partners_q = db.session.query(DeliveryPartner)
    if not include_demo:
        partners_q = partners_q.filter(DeliveryPartner.is_demo.is_(False))
    total_partners = partners_q.count()
    active_partners = partners_q.filter(DeliveryPartner.is_active.is_(True)).count()

    summary = get_partner_financial_summary(
        start_date=start_date, end_date=end_date, include_demo=include_demo
    )

    demo_count = db.session.query(DeliveryPartner).filter(DeliveryPartner.is_demo.is_(True)).count()

    pending_deliveries = (
        db.session.query(DeliveryRecord)
        .filter(DeliveryRecord.status == "pending")
        .order_by(DeliveryRecord.delivery_date.desc())
        .limit(8)
        .all()
    )
    pending_incentives = (
        db.session.query(Incentive)
        .filter(Incentive.status == "pending")
        .order_by(Incentive.incentive_date.desc())
        .limit(5)
        .all()
    )
    pending_deductions = (
        db.session.query(Deduction)
        .filter(Deduction.status == "pending")
        .order_by(Deduction.deduction_date.desc())
        .limit(5)
        .all()
    )

    recent_del_q = db.session.query(DeliveryRecord).join(DeliveryPartner)
    recent_pay_q = db.session.query(Payment).join(DeliveryPartner)
    if not include_demo:
        recent_del_q = recent_del_q.filter(DeliveryRecord.is_demo.is_(False))
        recent_pay_q = recent_pay_q.filter(Payment.is_demo.is_(False))

    recent_deliveries = recent_del_q.order_by(DeliveryRecord.id.desc()).limit(6).all()
    recent_payments = recent_pay_q.order_by(Payment.id.desc()).limit(6).all()

    return render_template(
        "admin/dashboard.html",
        total_partners=total_partners,
        active_partners=active_partners,
        summary=summary,
        demo_count=demo_count,
        data_scope=data_scope,
        start_date=start_raw,
        end_date=end_raw,
        pending_deliveries=pending_deliveries,
        pending_incentives=pending_incentives,
        pending_deductions=pending_deductions,
        recent_deliveries=recent_deliveries,
        recent_payments=recent_payments,
    )


@admin_bp.route("/partners")
@admin_required
def partners():
    q = (request.args.get("q") or "").strip()
    status = request.args.get("status", "all")
    page = max(1, request.args.get("page", 1, type=int))

    query = db.session.query(DeliveryPartner)
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                DeliveryPartner.partner_code.ilike(like),
                DeliveryPartner.full_name.ilike(like),
                DeliveryPartner.phone.ilike(like),
            )
        )
    if status == "active":
        query = query.filter(DeliveryPartner.is_active.is_(True))
    elif status == "inactive":
        query = query.filter(DeliveryPartner.is_active.is_(False))

    pagination = query.order_by(DeliveryPartner.id.desc()).paginate(
        page=page, per_page=current_app.config["ITEMS_PER_PAGE"], error_out=False
    )

    summaries = {
        p.id: get_partner_financial_summary(partner_id=p.id) for p in pagination.items
    }
    return render_template(
        "admin/partners.html",
        pagination=pagination,
        partners=pagination.items,
        summaries=summaries,
        q=q,
        status=status,
    )


@admin_bp.route("/partners/new", methods=["GET", "POST"])
@admin_required
def partner_create():
    actor = get_current_user()
    suggested_code = _generate_partner_code()

    if request.method == "POST":
        try:
            partner_code = validate_required_text(
                request.form.get("partner_code") or suggested_code, "Partner ID", 20
            ).upper()
            full_name = validate_required_text(request.form.get("full_name"), "Full name", 120)
            phone = validate_phone(request.form.get("phone"))
            email = validate_email(request.form.get("email"))
            address = (request.form.get("address") or "").strip()[:255]
            joining_date = parse_date_input(request.form.get("joining_date")) or date.today()
            username = validate_username(request.form.get("username"))
            password = request.form.get("password") or ""
            validate_password_strength(password)
            is_active = request.form.get("is_active", "1") == "1"

            if db.session.query(DeliveryPartner).filter_by(partner_code=partner_code).first():
                raise ValueError(f"Partner ID '{partner_code}' already exists.")
            if db.session.query(User).filter_by(username=username).first():
                raise ValueError(f"Username '{username}' is already taken.")
            if db.session.query(User).filter_by(email=email).first():
                raise ValueError(f"Email '{email}' is already registered.")

            user = User(
                username=username,
                email=email,
                full_name=full_name,
                role="partner",
                is_active=is_active,
            )
            user.set_password(password)
            db.session.add(user)
            db.session.flush()

            partner = DeliveryPartner(
                user_id=user.id,
                partner_code=partner_code,
                full_name=full_name,
                phone=phone,
                email=email,
                address=address,
                joining_date=joining_date,
                is_active=is_active,
                notes=(request.form.get("notes") or "").strip() or None,
            )
            db.session.add(partner)
            db.session.flush()

            log_audit(
                "PARTNER_CREATED",
                "delivery_partner",
                partner.partner_code,
                actor.id,
                new_value={"full_name": full_name, "username": username, "active": is_active},
            )
            db.session.commit()
            flash(f"Delivery partner {partner.partner_code} created successfully.", "success")
            return redirect(url_for("admin.partner_detail", partner_id=partner.id))
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")
        except Exception:
            db.session.rollback()
            flash("Could not create partner. Please check for duplicate details and retry.", "danger")

    return render_template(
        "admin/partner_form.html",
        partner=None,
        suggested_code=suggested_code,
        today=date.today().isoformat(),
    )


@admin_bp.route("/partners/<int:partner_id>")
@admin_required
def partner_detail(partner_id: int):
    partner = db.session.get(DeliveryPartner, partner_id)
    if not partner:
        abort(404)
    summary = get_partner_financial_summary(partner_id=partner.id)
    deliveries = (
        db.session.query(DeliveryRecord)
        .filter_by(partner_id=partner.id)
        .order_by(DeliveryRecord.delivery_date.desc(), DeliveryRecord.id.desc())
        .limit(15)
        .all()
    )
    payments = (
        db.session.query(Payment)
        .filter_by(partner_id=partner.id)
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
        .limit(15)
        .all()
    )
    ledger = (
        db.session.query(LedgerEntry)
        .filter_by(partner_id=partner.id)
        .order_by(LedgerEntry.transaction_date.desc(), LedgerEntry.id.desc())
        .limit(20)
        .all()
    )
    return render_template(
        "admin/partner_detail.html",
        partner=partner,
        summary=summary,
        deliveries=deliveries,
        payments=payments,
        ledger=ledger,
    )


@admin_bp.route("/partners/<int:partner_id>/edit", methods=["GET", "POST"])
@admin_required
def partner_edit(partner_id: int):
    actor = get_current_user()
    partner = db.session.get(DeliveryPartner, partner_id)
    if not partner:
        abort(404)

    if request.method == "POST":
        try:
            old_state = {
                "full_name": partner.full_name,
                "phone": partner.phone,
                "email": partner.email,
                "address": partner.address,
            }
            partner.full_name = validate_required_text(request.form.get("full_name"), "Full name", 120)
            partner.phone = validate_phone(request.form.get("phone"))
            new_email = validate_email(request.form.get("email"))
            conflict = (
                db.session.query(User)
                .filter(User.email == new_email, User.id != partner.user_id)
                .first()
            )
            if conflict:
                raise ValueError(f"Email '{new_email}' is already used by another account.")
            partner.email = new_email
            partner.address = (request.form.get("address") or "").strip()[:255]
            partner.joining_date = parse_date_input(request.form.get("joining_date")) or partner.joining_date
            partner.notes = (request.form.get("notes") or "").strip() or None

            partner.user.full_name = partner.full_name
            partner.user.email = new_email

            log_audit(
                "PARTNER_UPDATED",
                "delivery_partner",
                partner.partner_code,
                actor.id,
                previous_value=old_state,
                new_value={
                    "full_name": partner.full_name,
                    "phone": partner.phone,
                    "email": partner.email,
                    "address": partner.address,
                },
            )
            db.session.commit()
            flash(f"Partner {partner.partner_code} updated successfully.", "success")
            return redirect(url_for("admin.partner_detail", partner_id=partner.id))
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")

    return render_template("admin/partner_form.html", partner=partner, suggested_code=partner.partner_code)


@admin_bp.route("/partners/<int:partner_id>/toggle", methods=["POST"])
@admin_required
def partner_toggle(partner_id: int):
    actor = get_current_user()
    partner = db.session.get(DeliveryPartner, partner_id)
    if not partner:
        abort(404)
    old_status = partner.is_active
    partner.is_active = not partner.is_active
    partner.user.is_active = partner.is_active
    action = "PARTNER_ACTIVATED" if partner.is_active else "PARTNER_DEACTIVATED"
    log_audit(
        action,
        "delivery_partner",
        partner.partner_code,
        actor.id,
        previous_value={"is_active": old_status},
        new_value={"is_active": partner.is_active},
    )
    db.session.commit()
    flash(
        f"Partner {partner.partner_code} {'activated' if partner.is_active else 'deactivated'}.",
        "info",
    )
    return redirect(url_for("admin.partner_detail", partner_id=partner.id))


@admin_bp.route("/rates", methods=["GET", "POST"])
@admin_required
def rates():
    actor = get_current_user()
    if request.method == "POST":
        try:
            partner_raw = (request.form.get("partner_id") or "").strip()
            partner_id = int(partner_raw) if partner_raw else None
            rate_amount = validate_non_negative_amount(request.form.get("rate_amount"), "Delivery rate")
            effective_from = parse_date_input(request.form.get("effective_from")) or date.today()
            notes = (request.form.get("notes") or "").strip()[:255]

            if partner_id is not None and not db.session.get(DeliveryPartner, partner_id):
                raise ValueError("Selected partner does not exist.")

            rate = DeliveryRate(
                partner_id=partner_id,
                rate_amount=rate_amount,
                effective_from=effective_from,
                notes=notes or None,
                created_by=actor.id,
            )
            db.session.add(rate)
            db.session.flush()
            log_audit(
                "RATE_CONFIGURED",
                "delivery_rate",
                rate.id,
                actor.id,
                new_value={
                    "partner_id": partner_id,
                    "rate_amount": str(rate_amount),
                    "effective_from": effective_from.isoformat(),
                },
            )
            db.session.commit()
            flash("Delivery rate saved. Existing approved deliveries keep their original rates.", "success")
            return redirect(url_for("admin.rates"))
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")

    rate_history = (
        db.session.query(DeliveryRate)
        .order_by(DeliveryRate.effective_from.desc(), DeliveryRate.id.desc())
        .all()
    )
    partners_list = db.session.query(DeliveryPartner).order_by(DeliveryPartner.full_name.asc()).all()
    return render_template(
        "admin/rates.html",
        rate_history=rate_history,
        partners=partners_list,
        today=date.today().isoformat(),
    )


@admin_bp.route("/audit-logs")
@admin_required
def audit_logs():
    page = max(1, request.args.get("page", 1, type=int))
    action_filter = (request.args.get("action") or "").strip()
    query = db.session.query(AuditLog)
    if action_filter:
        query = query.filter(AuditLog.action.ilike(f"%{action_filter}%"))
    pagination = query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).paginate(
        page=page, per_page=30, error_out=False
    )
    return render_template(
        "admin/audit_logs.html",
        pagination=pagination,
        logs=pagination.items,
        action_filter=action_filter,
    )


@admin_bp.route("/reconciliation")
@admin_required
def reconciliation():
    rows = reconcile_all_partners(include_demo=True)
    total_unbalanced = sum(1 for r in rows if not r["is_balanced"])
    return render_template(
        "admin/reconciliation.html",
        rows=rows,
        total_unbalanced=total_unbalanced,
    )
