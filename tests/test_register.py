"""Tests for the registration route (Spec 02).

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
from werkzeug.security import check_password_hash

import database.db as db

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REAL_DB_PATH = db.DB_PATH


def _fingerprint(path):
    if not path.exists():
        return None
    data = path.read_bytes()
    return len(data), hashlib.sha256(data).hexdigest()


# Taken before any test in this file runs.
REAL_DB_FINGERPRINT = _fingerprint(REAL_DB_PATH)

VALID = {"name": "Asha Rao", "email": "asha@example.com", "password": "secret123"}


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


def user_count():
    conn = db.get_db()
    try:
        return conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    finally:
        conn.close()


def fetch_user(email):
    return db.get_user_by_email(email)


def post(client, follow_redirects=False, **fields):
    return client.post("/register", data=fields, follow_redirects=follow_redirects)


def text(response):
    return response.get_data(as_text=True)


# ------------------------------------------------------------------ #
# GET                                                                 #
# ------------------------------------------------------------------ #

def test_get_register_renders_form(client):
    response = client.get("/register")
    body = text(response)
    assert response.status_code == 200
    assert "<form" in body
    for field in ("name", "email", "password"):
        assert f'name="{field}"' in body
    assert 'minlength="8"' in body
    assert "auth-error" not in body


# ------------------------------------------------------------------ #
# Happy path                                                          #
# ------------------------------------------------------------------ #

def test_register_creates_user(client):
    before = user_count()
    response = post(client, name="  Asha Rao  ", email="  Asha@Example.COM ",
                    password="secret123")
    assert response.status_code == 302
    assert user_count() == before + 1
    user = fetch_user("asha@example.com")
    assert user["name"] == "Asha Rao"
    assert user["email"] == "asha@example.com"
    assert user["password_hash"] != "secret123"
    assert check_password_hash(user["password_hash"], "secret123")


def test_register_redirects_to_login(client):
    response = post(client, **VALID)
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")


def test_success_message_shown_once(flask_app, client):
    response = post(client, follow_redirects=True, **VALID)
    body = text(response)
    assert response.status_code == 200
    assert body.count(flask_app.REGISTER_SUCCESS_MESSAGE) == 1
    assert "flash-success" in body

    second = text(client.get("/login"))
    assert flask_app.REGISTER_SUCCESS_MESSAGE not in second
    assert "flash-success" not in second


# ------------------------------------------------------------------ #
# Validation                                                          #
# ------------------------------------------------------------------ #

def assert_rejected(response, message, before):
    assert response.status_code == 200
    assert message in text(response)
    assert user_count() == before


@pytest.mark.parametrize("name", ["", "   "])
def test_empty_name_rejected(flask_app, client, name):
    before = user_count()
    response = post(client, name=name, email=VALID["email"], password=VALID["password"])
    assert_rejected(response, flask_app.NAME_REQUIRED_ERROR, before)


def test_empty_email_rejected(flask_app, client):
    before = user_count()
    response = post(client, name=VALID["name"], email="  ", password=VALID["password"])
    assert_rejected(response, flask_app.EMAIL_REQUIRED_ERROR, before)


@pytest.mark.parametrize(
    "email",
    ["plainaddress", "a@@b.com", "@example.com", "user@", "user@localhost", "a@b"],
)
def test_malformed_email_rejected(flask_app, client, email):
    before = user_count()
    response = post(client, name=VALID["name"], email=email, password=VALID["password"])
    assert_rejected(response, flask_app.EMAIL_INVALID_ERROR, before)


def test_password_7_chars_rejected(flask_app, client):
    before = user_count()
    response = post(client, name=VALID["name"], email=VALID["email"], password="1234567")
    assert_rejected(response, flask_app.PASSWORD_SHORT_ERROR, before)


def test_password_8_chars_accepted(client):
    response = post(client, name=VALID["name"], email=VALID["email"], password="12345678")
    assert response.status_code == 302
    assert fetch_user(VALID["email"]) is not None


def test_password_not_trimmed(client):
    post(client, name=VALID["name"], email=VALID["email"], password=" pass 12 ")
    password_hash = fetch_user(VALID["email"])["password_hash"]
    assert check_password_hash(password_hash, " pass 12 ")
    assert not check_password_hash(password_hash, "pass 12")


@pytest.mark.parametrize("email", ["demo@spendly.com", "Demo@Spendly.COM"])
def test_existing_email_rejected(flask_app, client, email):
    before = user_count()
    response = post(client, name="Someone", email=email, password="secret123")
    assert_rejected(response, flask_app.EMAIL_TAKEN_ERROR, before)


def test_error_keeps_name_and_email(client):
    response = post(client, name="Asha Rao", email="Asha@Example.com", password="short")
    body = text(response)
    assert 'value="Asha Rao"' in body
    assert 'value="asha@example.com"' in body
    password_input = re.search(r'<input type="password"[^>]*>', body, re.S).group(0)
    assert "value=" not in password_input
    assert "short" not in body


def test_multiple_invalid_fields_shows_first_error(flask_app, client):
    body = text(post(client, name=" ", email="bad", password="x"))
    assert flask_app.NAME_REQUIRED_ERROR in body
    assert flask_app.EMAIL_INVALID_ERROR not in body
    assert flask_app.PASSWORD_SHORT_ERROR not in body

    body = text(post(client, name="Asha", email="bad", password="x"))
    assert flask_app.EMAIL_INVALID_ERROR in body
    assert flask_app.PASSWORD_SHORT_ERROR not in body


def test_taken_email_with_short_password_shows_password_error(flask_app, client):
    body = text(post(client, name="Asha", email="demo@spendly.com", password="x"))
    assert flask_app.PASSWORD_SHORT_ERROR in body
    assert flask_app.EMAIL_TAKEN_ERROR not in body


def test_integrity_error_handled(flask_app, client, monkeypatch):
    monkeypatch.setattr(flask_app, "get_user_by_email", lambda email: None)
    response = post(client, name="Copycat", email="demo@spendly.com", password="secret123")
    assert_rejected(response, flask_app.EMAIL_TAKEN_ERROR, 1)


@pytest.mark.parametrize(
    "missing, error_name",
    [
        ("name", "NAME_REQUIRED_ERROR"),
        ("email", "EMAIL_REQUIRED_ERROR"),
        ("password", "PASSWORD_SHORT_ERROR"),
    ],
)
def test_missing_field_does_not_500(flask_app, client, missing, error_name):
    fields = {k: v for k, v in VALID.items() if k != missing}
    response = post(client, **fields)
    assert response.status_code == 200
    assert getattr(flask_app, error_name) in text(response)


def test_empty_body_shows_name_error(flask_app, client):
    response = client.post("/register", data={})
    assert response.status_code == 200
    assert flask_app.NAME_REQUIRED_ERROR in text(response)


# ------------------------------------------------------------------ #
# Code rules                                                          #
# ------------------------------------------------------------------ #

def test_templates_use_url_for_actions():
    register_html = (PROJECT_ROOT / "templates" / "register.html").read_text(encoding="utf-8")
    login_html = (PROJECT_ROOT / "templates" / "login.html").read_text(encoding="utf-8")
    assert 'action="/register"' not in register_html
    assert "url_for('register')" in register_html
    assert 'action="/login"' not in login_html
    assert "url_for('login')" in login_html


def test_app_has_no_sql():
    source = (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")
    assert not re.search(r"\b(SELECT|INSERT|UPDATE|DELETE)\b", source)


# ------------------------------------------------------------------ #
# Real database isolation (keep these last)                           #
# ------------------------------------------------------------------ #

def test_registration_does_not_reach_real_db(client):
    post(client, name="Check", email="untouched-check@example.com", password="secret123")
    assert fetch_user("untouched-check@example.com") is not None
    if not REAL_DB_PATH.exists():
        return
    real = sqlite3.connect(f"file:{REAL_DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        row = real.execute(
            "SELECT 1 FROM users WHERE email = ?", ("untouched-check@example.com",)
        ).fetchone()
    finally:
        real.close()
    assert row is None


def test_real_db_file_unchanged():
    assert _fingerprint(REAL_DB_PATH) == REAL_DB_FINGERPRINT
