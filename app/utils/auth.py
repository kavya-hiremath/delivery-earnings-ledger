"""Authentication decorators, RBAC enforcement, and login throttling."""

import time
from functools import wraps
from typing import Callable

from flask import abort, current_app, flash, g, redirect, request, session, url_for

from app.extensions import db
from app.models import User

# In-memory failed login tracker: key -> list of epoch timestamps
# Appropriate for single-process academic / small-business deployments.
_FAILED_LOGINS: dict[str, list[float]] = {}


def _throttle_key(identifier: str) -> str:
    ip = request.remote_addr or "local"
    return f"{ip}::{(identifier or '').strip().lower()}"


def is_login_locked(identifier: str) -> tuple[bool, int]:
    """Check if repeated failed attempts temporarily locked this login key."""
    key = _throttle_key(identifier)
    window = current_app.config.get("LOGIN_LOCKOUT_SECONDS", 300)
    limit = current_app.config.get("MAX_LOGIN_ATTEMPTS", 5)
    now = time.time()
    attempts = [ts for ts in _FAILED_LOGINS.get(key, []) if now - ts < window]
    _FAILED_LOGINS[key] = attempts
    if len(attempts) >= limit:
        remaining = max(1, int(window - (now - attempts[0])))
        return True, remaining
    return False, 0


def record_failed_login(identifier: str) -> None:
    key = _throttle_key(identifier)
    _FAILED_LOGINS.setdefault(key, []).append(time.time())


def clear_failed_logins(identifier: str) -> None:
    _FAILED_LOGINS.pop(_throttle_key(identifier), None)


def reset_login_throttle() -> None:
    """Clear all throttle entries (used in automated tests)."""
    _FAILED_LOGINS.clear()


def get_current_user() -> User | None:
    """Load and cache the authenticated active User for this request."""
    if hasattr(g, "_current_user"):
        return g._current_user
    user_id = session.get("user_id")
    if not user_id:
        g._current_user = None
        return None
    user = db.session.get(User, user_id)
    if not user or not user.is_active:
        session.clear()
        g._current_user = None
        return None
    # Extra check: if partner is linked, ensure partner profile stays active
    if user.role == "partner" and (not user.partner or not user.partner.is_active):
        session.clear()
        g._current_user = None
        return None
    g._current_user = user
    return user


def login_required(view: Callable) -> Callable:
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if not user:
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view: Callable) -> Callable:
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if not user:
            flash("Please sign in with an administrator account.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        if user.role != "admin":
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def partner_required(view: Callable) -> Callable:
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = get_current_user()
        if not user:
            flash("Please sign in with your delivery partner account.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        if user.role != "partner" or not user.partner:
            abort(403)
        return view(*args, **kwargs)

    return wrapped
