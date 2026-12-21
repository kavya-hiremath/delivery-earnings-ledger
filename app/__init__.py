"""Flask application factory, security headers, CLI commands, and error handlers."""

import getpass
import os
from datetime import date

import click
from flask import Flask, render_template
from sqlalchemy import text
from sqlalchemy.exc import OperationalError, SQLAlchemyError

from app.config import CONFIG_MAP
from app.extensions import csrf, db, migrate
from app.utils.auth import get_current_user
from app.utils.dates import format_date_in, format_datetime_in
from app.utils.money import format_inr
from app.utils.validators import validate_email, validate_password_strength, validate_username


def create_app(config_name: str | None = None) -> Flask:
    env = (config_name or os.getenv("FLASK_ENV") or "development").lower()
    app = Flask(__name__)
    app.config.from_object(CONFIG_MAP.get(env, CONFIG_MAP["development"]))

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)

    # Import models so SQLAlchemy and Flask-Migrate discover all 10 tables
    from app import models  # noqa: F401

    # Register modular Blueprints
    from app.blueprints.admin import admin_bp
    from app.blueprints.api import api_bp
    from app.blueprints.auth import auth_bp
    from app.blueprints.finance import finance_bp
    from app.blueprints.partner import partner_bp
    from app.blueprints.reports import reports_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(finance_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(partner_bp)
    app.register_blueprint(api_bp)

    # Template filters for Indian currency and DD-MM-YYYY formatting
    app.jinja_env.filters["inr"] = format_inr
    app.jinja_env.filters["date_in"] = format_date_in
    app.jinja_env.filters["datetime_in"] = format_datetime_in

    @app.context_processor
    def inject_globals():
        return {
            "current_user": get_current_user(),
            "business_name": app.config["BUSINESS_NAME"],
            "today_str": date.today().strftime("%d-%m-%Y"),
        }

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    # Friendly error pages (never expose internal stack traces or credentials)
    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def server_error(_err):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    @app.errorhandler(OperationalError)
    def db_unavailable(_err):
        db.session.rollback()
        return render_template("errors/db_error.html"), 503

    @app.errorhandler(SQLAlchemyError)
    def db_generic_error(_err):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    _register_cli_commands(app)
    return app


def _register_cli_commands(app: Flask) -> None:
    """Register beginner-friendly database & bootstrap CLI commands."""

    @app.cli.command("test-db")
    def test_db_command():
        """Verify MySQL connectivity and print server version."""
        try:
            version = db.session.execute(text("SELECT VERSION()")).scalar()
            db_name = db.session.execute(text("SELECT DATABASE()")).scalar()
            click.secho(f"SUCCESS: Connected to database '{db_name}' (Server: {version}).", fg="green")
        except Exception as exc:
            click.secho("ERROR: Could not connect to MySQL.", fg="red")
            click.echo(f"Details: {exc}")
            click.echo("Tip: Make sure MySQL/XAMPP is running and DB_* values in .env match your server.")
            raise SystemExit(1)

    @app.cli.command("init-db")
    def init_db_command():
        """Create database tables via SQLAlchemy metadata if they do not exist."""
        try:
            db.create_all()
            click.secho("SUCCESS: All 10 InnoDB tables verified/created.", fg="green")
        except Exception as exc:
            click.secho(f"ERROR initializing database tables: {exc}", fg="red")
            raise SystemExit(1)

    @app.cli.command("create-admin")
    def create_admin_command():
        """Interactively create the first Administrator account (no hardcoded password)."""
        from app.models import User

        click.echo("=== Create Administrator Account ===")
        username_raw = click.prompt("Admin username")
        email_raw = click.prompt("Admin email")
        full_name = click.prompt("Admin full name", default="System Administrator")
        password = getpass.getpass("Admin password (min 8 chars, letter + number): ")
        confirm = getpass.getpass("Confirm password: ")

        try:
            username = validate_username(username_raw)
            email = validate_email(email_raw)
            if password != confirm:
                raise ValueError("Passwords do not match.")
            validate_password_strength(password)
            if db.session.query(User).filter((User.username == username) | (User.email == email)).first():
                raise ValueError("A user with that username or email already exists.")

            admin = User(
                username=username,
                email=email,
                full_name=full_name.strip(),
                role="admin",
                is_active=True,
                is_demo=False,
            )
            admin.set_password(password)
            db.session.add(admin)
            db.session.commit()
            click.secho(f"SUCCESS: Administrator '{username}' created securely.", fg="green")
        except ValueError as exc:
            db.session.rollback()
            click.secho(f"Validation Error: {exc}", fg="red")
            raise SystemExit(1)

    @app.cli.command("seed-demo")
    @click.option("--password", default=None, help="Optional demo partner password (otherwise randomly generated).")
    def seed_demo_command(password: str | None):
        """Optionally load isolated demo data (is_demo=True) for exploration/viva."""
        from app.models import User
        from app.services.demo_service import seed_demo_data

        admin = db.session.query(User).filter_by(role="admin", is_active=True).first()
        if not admin:
            click.secho("ERROR: Create an admin account first using 'flask create-admin'.", fg="red")
            raise SystemExit(1)
        try:
            result = seed_demo_data(admin.id, demo_password=password)
            click.secho("SUCCESS: Isolated demo data loaded (clearly marked is_demo=True).", fg="green")
            for c in result["credentials"]:
                click.echo(f"  Partner {c['partner_code']} | username: {c['username']} | email: {c['email']}")
            click.echo(f"  Demo partner password (save now, shown once): {result['generated_password']}")
            click.echo("Tip: Run 'flask clear-demo' anytime to remove ONLY demo records.")
        except ValueError as exc:
            click.secho(str(exc), fg="yellow")

    @app.cli.command("clear-demo")
    def clear_demo_command():
        """Safely remove ONLY optional demo records (real records stay untouched)."""
        from app.services.demo_service import clear_demo_data

        counts = clear_demo_data()
        total = sum(counts.values())
        click.secho(f"SUCCESS: Removed {total} demo record(s). All real data is untouched.", fg="green")

    @app.cli.command("reconcile")
    def reconcile_command():
        """Run authoritative ledger balance reconciliation across all partners."""
        from app.services.ledger_service import reconcile_all_partners

        rows = reconcile_all_partners(include_demo=True)
        if not rows:
            click.echo("No partners found.")
            return
        mismatches = 0
        for r in rows:
            status = "OK" if r["is_balanced"] else "MISMATCH"
            if not r["is_balanced"]:
                mismatches += 1
            click.echo(
                f"[{status}] {r['partner_code']} | Credits: {format_inr(r['ledger_credits'])} | "
                f"Debits: {format_inr(r['ledger_debits'])} | Balance: {format_inr(r['ledger_balance'])} | "
                f"Diff: {format_inr(r['difference'])}"
            )
        if mismatches:
            click.secho(f"WARNING: {mismatches} partner(s) need reconciliation review.", fg="red")
            raise SystemExit(1)
        click.secho("SUCCESS: All partner ledgers reconcile exactly.", fg="green")
