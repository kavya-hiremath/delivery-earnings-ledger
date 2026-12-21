"""Authentication Blueprint: login, logout, profile settings, and password change.

Security note:
- No public admin registration route exists.
- Passwords are verified with Werkzeug salted scrypt hashes.
- Repeated failed attempts are throttled per IP + identifier.
"""

from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import or_

from app.extensions import db
from app.models import User
from app.services.audit_service import log_audit
from app.utils.auth import (
    clear_failed_logins,
    get_current_user,
    is_login_locked,
    login_required,
    record_failed_login,
)
from app.utils.validators import validate_password_strength, validate_required_text

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def root():
    user = get_current_user()
    if not user:
        return redirect(url_for("auth.login"))
    if user.role == "admin":
        return redirect(url_for("admin.dashboard"))
    return redirect(url_for("partner.dashboard"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    existing = get_current_user()
    if existing:
        return redirect(
            url_for("admin.dashboard") if existing.role == "admin" else url_for("partner.dashboard")
        )

    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip().lower()
        password = request.form.get("password") or ""
        remember = request.form.get("remember") == "on"

        if not identifier or not password:
            flash("Please enter both your username/email and password.", "danger")
            return render_template("auth/login.html", identifier=identifier), 400

        locked, remaining = is_login_locked(identifier)
        if locked:
            flash(
                f"Too many failed sign-in attempts. Please wait {remaining} seconds before trying again.",
                "danger",
            )
            return render_template("auth/login.html", identifier=identifier), 429

        user = (
            db.session.query(User)
            .filter(or_(User.username == identifier, User.email == identifier))
            .first()
        )
        if not user or not user.check_password(password):
            record_failed_login(identifier)
            flash("Invalid username/email or password.", "danger")
            return render_template("auth/login.html", identifier=identifier), 401

        if not user.is_active:
            flash("This account has been deactivated. Please contact the administrator.", "warning")
            return render_template("auth/login.html", identifier=identifier), 403

        if user.role == "partner" and (not user.partner or not user.partner.is_active):
            flash("Your delivery partner profile is inactive. Please contact the administrator.", "warning")
            return render_template("auth/login.html", identifier=identifier), 403

        clear_failed_logins(identifier)
        session.clear()
        session["user_id"] = user.id
        session["role"] = user.role
        session.permanent = remember
        user.last_login_at = datetime.utcnow()
        log_audit("LOGIN_SUCCESS", "user", user.id, user.id, new_value={"role": user.role}, is_demo=user.is_demo)
        db.session.commit()

        next_url = request.args.get("next", "")
        if next_url.startswith("/") and not next_url.startswith("//"):
            if user.role == "admin" and next_url.startswith("/admin"):
                return redirect(next_url)
            if user.role == "partner" and next_url.startswith("/partner"):
                return redirect(next_url)

        return redirect(
            url_for("admin.dashboard") if user.role == "admin" else url_for("partner.dashboard")
        )

    return render_template("auth/login.html", identifier="")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    user = get_current_user()
    if user:
        log_audit("LOGOUT", "user", user.id, user.id, is_demo=user.is_demo)
        db.session.commit()
    session.clear()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("auth.login"))


@auth_bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    user = get_current_user()
    if request.method == "POST":
        action = request.form.get("action")
        try:
            if action == "update_profile":
                new_name = validate_required_text(request.form.get("full_name"), "Full name", 120)
                old_name = user.full_name
                user.full_name = new_name
                log_audit(
                    "PROFILE_UPDATED",
                    "user",
                    user.id,
                    user.id,
                    previous_value={"full_name": old_name},
                    new_value={"full_name": new_name},
                    is_demo=user.is_demo,
                )
                db.session.commit()
                flash("Account name updated successfully.", "success")

            elif action == "change_password":
                current_pw = request.form.get("current_password") or ""
                new_pw = request.form.get("new_password") or ""
                confirm_pw = request.form.get("confirm_password") or ""
                if not user.check_password(current_pw):
                    raise ValueError("Your current password is incorrect.")
                if new_pw != confirm_pw:
                    raise ValueError("New password and confirmation do not match.")
                validate_password_strength(new_pw)
                user.set_password(new_pw)
                log_audit("PASSWORD_CHANGED", "user", user.id, user.id, is_demo=user.is_demo)
                db.session.commit()
                flash("Password changed successfully.", "success")
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc), "danger")
        return redirect(url_for("auth.settings"))

    return render_template("auth/settings.html", user=user)
