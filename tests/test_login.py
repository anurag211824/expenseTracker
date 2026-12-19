"""Tests for login and logout (Spec 03).

Never import `app` at module level: its import-time init_db()/seed_db() would
run against the real expense_tracker.db during collection. The `flask_app`
fixture points DB_PATH at a temporary file first, then imports `app`.
"""

import hashlib
import importlib
import re
import sqlite3
from pathlib import Path

import pytest

import database.db as db

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REAL_DB_PATH = db.DB_PATH

DEMO_EMAIL = db.DEMO_USER["email"]
DEMO_PASSWORD = db.DEMO_USER["password"]
DEMO_NAME = db.DEMO_USER["name"]


def _fingerprint(path):
    if not path.exists():
        return None
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


# Taken before any test in this file runs.
REAL_DB_FINGERPRINT = _fingerprint(REAL_DB_PATH)


# ------------------------------------------------------------------ #
# Fixtures and helpers                                                #
# ------------------------------------------------------------------ #

@pytest.fixture
def flask_app(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "test.db")
    assert db.DB_PATH != REAL_DB_PATH
    app_module = importlib.import_module("app")  # first import: init/seed hit the temp DB
    db.init_db()
    db.seed_db()  # fresh DB with demo@spendly.com for every test
    app_module.app.config.update(TESTING=True)
    return app_module


@pytest.fixture
def client(flask_app):
    return flask_app.app.test_client()


def text(response):
    return response.get_data(as_text=True)


def login(client, email=DEMO_EMAIL, password=DEMO_PASSWORD, follow=False):
    return client.post(
        "/login", data={"email": email, "password": password}, follow_redirects=follow
    )


def session_of(client):
    with client.session_transaction() as sess:
        return dict(sess)


def password_input(body):
    return re.search(r'<input type="password"[^>]*>', body, re.S).group(0)


def user_count():
    conn = db.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()


def redirects_to_landing(response):
    return response.status_code == 302 and response.headers["Location"].endswith("/")


def redirects_to_profile(response):
    return response.status_code == 302 and response.headers["Location"].endswith("/profile")


# ------------------------------------------------------------------ #
# GET /login                                                          #
# ------------------------------------------------------------------ #

def test_get_login_renders_form(client):
    response = client.get("/login")
    body = text(response)
    assert response.status_code == 200
    assert "<form" in body
    assert 'name="email"' in body
    assert 'name="password"' in body
    assert "auth-error" not in body


# ------------------------------------------------------------------ #
# Successful login                                                    #
# ------------------------------------------------------------------ #

def test_demo_login_redirects_and_sets_session(client):
    response = login(client)
    assert redirects_to_profile(response)

    sess = session_of(client)
    assert sess["user_id"] == db.get_user_by_email(DEMO_EMAIL)["id"]
    assert isinstance(sess["user_id"], int)
    assert sess["user_name"] == DEMO_NAME
    stored_hash = db.get_user_by_email(DEMO_EMAIL)["password_hash"]
    for value in sess.values():
        assert DEMO_PASSWORD not in str(value)
        assert stored_hash not in str(value)


def test_login_email_trimmed_and_lowercased(client):
    response = login(client, email="  DEMO@Spendly.com ")
    assert response.status_code == 302
    assert "user_id" in session_of(client)


def test_welcome_message_shown_once(client):
    response = login(client, follow=True)
    body = text(response)
    assert response.status_code == 200
    assert response.request.path == "/profile"
    assert f"Welcome back, {DEMO_NAME}!" in body
    assert "flash-success" in body

    second = text(client.get("/profile"))
    assert f"Welcome back, {DEMO_NAME}!" not in second
    assert "flash-success" not in second


# ------------------------------------------------------------------ #
# Failed login                                                        #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize(
    "data",
    [
        {"email": "", "password": DEMO_PASSWORD},
        {"email": "   ", "password": DEMO_PASSWORD},
        {"email": DEMO_EMAIL, "password": ""},
        {"password": DEMO_PASSWORD},
        {"email": DEMO_EMAIL},
        {},
    ],
)
def test_empty_fields_rejected(flask_app, client, data):
    response = client.post("/login", data=data)
    assert response.status_code == 200
    assert flask_app.LOGIN_REQUIRED_ERROR in text(response)
    assert "user_id" not in session_of(client)


def test_unknown_email_and_wrong_password_same_response(flask_app, client):
    unknown = login(client, email="nobody@example.com", password=DEMO_PASSWORD)
    wrong = login(client, email=DEMO_EMAIL, password="wrong-password")

    for response in (unknown, wrong):
        assert response.status_code == 200
        assert flask_app.LOGIN_INVALID_ERROR in text(response)
    assert "user_id" not in session_of(client)

    unknown_body = text(unknown).replace("nobody@example.com", "EMAIL")
    wrong_body = text(wrong).replace(DEMO_EMAIL, "EMAIL")
    assert unknown_body == wrong_body


def test_whitespace_password_is_invalid_not_missing(flask_app, client):
    response = login(client, password="   ")
    assert flask_app.LOGIN_INVALID_ERROR in text(response)
    assert "user_id" not in session_of(client)


def test_password_not_trimmed(flask_app):
    register_client = flask_app.app.test_client()
    register_client.post(
        "/register",
        data={"name": "Spacey", "email": "spacey@example.com", "password": " pass 1234 "},
    )

    trimmed = flask_app.app.test_client()
    assert login(trimmed, "spacey@example.com", "pass 1234").status_code == 200
    assert "user_id" not in session_of(trimmed)

    exact = flask_app.app.test_client()
    assert login(exact, "spacey@example.com", " pass 1234 ").status_code == 302


def test_failed_login_keeps_email_clears_password(client):
    body = text(login(client, email="nobody@example.com", password="typed-secret"))
    assert 'value="nobody@example.com"' in body
    assert "value=" not in password_input(body)
    assert "typed-secret" not in body

    body = text(login(client, email="  Demo@Spendly.com ", password="typed-secret"))
    assert f'value="{DEMO_EMAIL}"' in body
    assert "value=" not in password_input(body)


# ------------------------------------------------------------------ #
# Logout                                                              #
# ------------------------------------------------------------------ #

def test_logout_clears_session_and_flashes(flask_app, client):
    login(client)
    client.get("/")  # consume the welcome message

    response = client.get("/logout")
    assert redirects_to_landing(response)
    sess = session_of(client)
    assert "user_id" not in sess
    assert "user_name" not in sess

    body = text(client.get("/"))
    assert body.count(flask_app.LOGOUT_MESSAGE) == 1
    assert flask_app.LOGOUT_MESSAGE not in text(client.get("/"))


def test_logout_when_logged_out_is_silent(flask_app, client):
    response = client.get("/logout")
    assert redirects_to_landing(response)
    body = text(client.get("/"))
    assert flask_app.LOGOUT_MESSAGE not in body
    assert "flash-messages" not in body


def test_logout_not_placeholder(client):
    response = client.get("/logout")
    assert response.status_code == 302
    assert "coming in Step 3" not in text(response)


# ------------------------------------------------------------------ #
# Logged-in redirects                                                 #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize(
    "method, path",
    [("get", "/login"), ("post", "/login"), ("get", "/register"), ("post", "/register")],
)
def test_logged_in_redirected_from_auth_pages(client, method, path):
    login(client)
    demo_id = session_of(client)["user_id"]
    before = user_count()

    data = {"name": "New Person", "email": "new@example.com", "password": "secret123"}
    response = getattr(client, method)(path, data=data if method == "post" else None)

    assert redirects_to_profile(response)
    assert user_count() == before
    assert db.get_user_by_email("new@example.com") is None
    assert session_of(client)["user_id"] == demo_id


# ------------------------------------------------------------------ #
# Navbar and flash rendering                                          #
# ------------------------------------------------------------------ #

def test_navbar_logged_in(client):
    login(client)
    body = text(client.get("/"))
    assert DEMO_NAME in body
    assert 'href="/logout"' in body
    assert "Sign out" in body
    assert "Get started" not in body


def test_navbar_logged_out(client):
    body = text(client.get("/"))
    assert "Sign in" in body
    assert "Get started" in body
    assert "/logout" not in body


def test_register_flash_shown_once_on_login(flask_app, client):
    response = client.post(
        "/register",
        data={"name": "Asha Rao", "email": "asha@example.com", "password": "secret123"},
        follow_redirects=True,
    )
    assert text(response).count(flask_app.REGISTER_SUCCESS_MESSAGE) == 1
    assert text(client.get("/login")).count(flask_app.REGISTER_SUCCESS_MESSAGE) == 0


def test_tampered_session_cookie_treated_as_logged_out(client):
    client.set_cookie("session", "garbage")
    response = client.get("/")
    assert response.status_code == 200
    assert "Sign in" in text(response)


# ------------------------------------------------------------------ #
# Code rules                                                          #
# ------------------------------------------------------------------ #

def test_templates_have_no_hardcoded_urls():
    for name in ("login.html", "base.html"):
        source = (PROJECT_ROOT / "templates" / name).read_text(encoding="utf-8")
        assert not re.search(r'(href|action|src)="/', source), name
    base_html = (PROJECT_ROOT / "templates" / "base.html").read_text(encoding="utf-8")
    assert "url_for('logout')" in base_html


def test_app_has_no_sql():
    source = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    assert not re.search(r"\b(SELECT|INSERT|UPDATE|DELETE)\b", source)


# ------------------------------------------------------------------ #
# Real database isolation (keep these last)                           #
# ------------------------------------------------------------------ #

def test_login_does_not_reach_real_db(client):
    client.post(
        "/register",
        data={"name": "Check", "email": "login-check@example.com", "password": "secret123"},
    )
    assert login(client, "login-check@example.com", "secret123").status_code == 302
    if not REAL_DB_PATH.exists():
        return
    real = sqlite3.connect(f"file:{REAL_DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        row = real.execute(
            "SELECT 1 FROM users WHERE email = ?", ("login-check@example.com",)
        ).fetchone()
    finally:
        real.close()
    assert row is None


def test_real_db_file_unchanged():
    assert _fingerprint(REAL_DB_PATH) == REAL_DB_FINGERPRINT
