"""Shared pytest fixtures targeting a dedicated MySQL test database.

Safety rule: refuses to run against the main DB_NAME or non-MySQL engines.
"""

import os
import re
import secrets
from datetime import date

import pytest
from dotenv import load_dotenv

load_dotenv()

from app import create_app  # noqa: E402
from app.extensions import db  # noqa: E402
from app.models import DeliveryPartner, DeliveryRate, User  # noqa: E402
from app.utils.auth import reset_login_throttle  # noqa: E402


def extract_csrf(html_bytes: bytes) -> str:
    """Extract Flask-WTF CSRF token from a rendered form."""
    text = html_bytes.decode("utf-8", errors="ignore")
    match = re.search(r'name="csrf_token"\s+(?:type="hidden"\s+)?value="([^"]+)"', text)
    if match:
        return match.group(1)
    meta = re.search(r'<meta\s+name="csrf-token"\s+content="([^"]+)"', text)
    assert meta, "Could not find CSRF token in HTML response."
    return meta.group(1)


@pytest.fixture()
def app():
    main_db = os.getenv("DB_NAME", "delivery_ledger_db").strip()
    test_db = os.getenv("TEST_DB_NAME", "delivery_ledger_test_db").strip()
    assert test_db and test_db != main_db, (
        "Safety block: TEST_DB_NAME must differ from DB_NAME before running destructive pytest resets."
    )

    flask_app = create_app("testing")
    assert flask_app.config["SQLALCHEMY_DATABASE_URI"].startswith("mysql+pymysql://"), (
        "Tests must run against MySQL via PyMySQL (no SQLite fallback)."
    )

    with flask_app.app_context():
        reset_login_throttle()
        db.drop_all()
        db.create_all()
        yield flask_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin_credentials():
    return {
        "username": "test_admin",
        "email": "test.admin@example.invalid",
        "password": f"Adm@{secrets.token_hex(4)}9",
    }


@pytest.fixture()
def admin_user(app, admin_credentials):
    user = User(
        username=admin_credentials["username"],
        email=admin_credentials["email"],
        full_name="Test Administrator",
        role="admin",
        is_active=True,
    )
    user.set_password(admin_credentials["password"])
    db.session.add(user)
    db.session.flush()
    db.session.add(
        DeliveryRate(
            partner_id=None,
            rate_amount="30.00",
            effective_from=date(2025, 1, 1),
            notes="Default test rate",
            created_by=user.id,
        )
    )
    db.session.commit()
    return user


def create_partner_fixture(username: str, email: str, code: str, full_name: str):
    password = f"Ptr@{secrets.token_hex(4)}7"
    user = User(
        username=username,
        email=email,
        full_name=full_name,
        role="partner",
        is_active=True,
    )
    user.set_password(password)
    db.session.add(user)
    db.session.flush()
    partner = DeliveryPartner(
        user_id=user.id,
        partner_code=code,
        full_name=full_name,
        phone="9876543210",
        email=email,
        address="Test Address",
        joining_date=date(2026, 1, 1),
        is_active=True,
    )
    db.session.add(partner)
    db.session.commit()
    return partner, user, password


def login_as(client, identifier: str, password: str):
    page = client.get("/login")
    token = extract_csrf(page.data)
    return client.post(
        "/login",
        data={"csrf_token": token, "identifier": identifier, "password": password},
        follow_redirects=False,
    )
