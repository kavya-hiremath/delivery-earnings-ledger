"""Authentication, password hashing, CSRF, throttling, and RBAC tests (requires MySQL)."""

from tests.conftest import create_partner_fixture, extract_csrf, login_as


def test_password_is_hashed_not_plaintext(app, admin_user, admin_credentials):
    assert admin_user.password_hash != admin_credentials["password"]
    assert admin_user.password_hash.startswith("scrypt:")
    assert admin_user.check_password(admin_credentials["password"])
    assert not admin_user.check_password("WrongPassword9")


def test_no_public_admin_registration_route(client):
    for path in ("/register", "/signup", "/admin/register"):
        resp = client.get(path)
        assert resp.status_code == 404


def test_admin_login_and_role_redirect(client, admin_user, admin_credentials):
    resp = login_as(client, admin_credentials["username"], admin_credentials["password"])
    assert resp.status_code == 302
    assert "/admin/dashboard" in resp.headers["Location"]


def test_partner_login_and_role_redirect(client, app):
    _, user, pw = create_partner_fixture("login_p", "login.p@example.invalid", "DP-2001", "Login Rider")
    resp = login_as(client, user.username, pw)
    assert resp.status_code == 302
    assert "/partner/dashboard" in resp.headers["Location"]
    # Partner must be blocked from admin pages
    assert client.get("/admin/dashboard").status_code == 403


def test_invalid_login_and_brute_force_lockout(client, admin_user, admin_credentials):
    for _ in range(5):
        resp = login_as(client, admin_credentials["username"], "BadPass123")
        assert resp.status_code == 401
    locked_resp = login_as(client, admin_credentials["username"], admin_credentials["password"])
    assert locked_resp.status_code == 429


def test_csrf_required_on_login_post(client, admin_user, admin_credentials):
    resp = client.post(
        "/login",
        data={"identifier": admin_credentials["username"], "password": admin_credentials["password"]},
    )
    assert resp.status_code == 400


def test_logout_clears_session(client, admin_user, admin_credentials):
    login_as(client, admin_credentials["username"], admin_credentials["password"])
    dash = client.get("/admin/dashboard")
    assert dash.status_code == 200
    token = extract_csrf(dash.data)
    out = client.post("/logout", data={"csrf_token": token}, follow_redirects=False)
    assert out.status_code == 302
    assert client.get("/admin/dashboard").status_code == 302
