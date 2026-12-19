"""Tests for the profile page (Spec 04).

Never import `app` at module level: its import-time init_db()/seed_db() would
run against the real expense_tracker.db during collection. The `flask_app`
fixture points DB_PATH at a temporary file first, then imports `app`.
"""

import hashlib
import importlib
import re
from pathlib import Path

import pytest

import database.db as db

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REAL_DB_PATH = db.DB_PATH

DEMO_EMAIL = db.DEMO_USER["email"]
DEMO_PASSWORD = db.DEMO_USER["password"]
DEMO_NAME = db.DEMO_USER["name"]

# Written out rather than read from app.py, so a changed value fails the tests.
SIGN_IN_MESSAGE = "Please sign in to view your profile."
SAMPLE_EMAIL = "sample@example.com"

# (date, description, category, amount), newest first.
EXPECTED_ROWS = [
    ["27 Nov 2026", "Birthday gift for a friend", "Other", "₹750.00"],
    ["23 Nov 2026", "Cotton kurta", "Shopping", "₹1,299.00"],
    ["19 Nov 2026", "Movie tickets for two", "Entertainment", "₹649.00"],
    ["15 Nov 2026", "Lunch at a South Indian restaurant", "Food", "₹420.00"],
    ["12 Nov 2026", "Pharmacy - cough syrup and vitamins", "Health", "₹385.75"],
    ["08 Nov 2026", "Electricity bill", "Bills", "₹2,340.00"],
    ["05 Nov 2026", "Metro card recharge", "Transport", "₹500.00"],
    ["02 Nov 2026", "Monthly groceries", "Food", "₹1,850.50"],
]

# (name, total, percentage) from highest to lowest, worked out by hand.
EXPECTED_CATEGORIES = [
    ("Bills", "₹2,340.00", 29),
    ("Food", "₹2,270.50", 28),
    ("Shopping", "₹1,299.00", 16),
    ("Other", "₹750.00", 9),
    ("Entertainment", "₹649.00", 8),
    ("Transport", "₹500.00", 6),
    ("Health", "₹385.75", 5),
]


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


def login(client, email=DEMO_EMAIL, password=DEMO_PASSWORD):
    response = client.post("/login", data={"email": email, "password": password})
    assert response.status_code == 302
    client.get("/")  # consume the welcome message, which also contains the name


def register_and_login(client, name, email="new@example.com", password="secret123"):
    client.post("/register", data={"name": name, "email": email, "password": password})
    client.get("/login")  # consume the registration message
    login(client, email, password)


def profile_body(client):
    response = client.get("/profile")
    assert response.status_code == 200
    return text(response)


def strip_tags(html):
    return re.sub(r"<[^>]+>", "", html).strip()


def by_class(body, tag, class_name):
    """Return the inner text of every <tag> whose class list contains class_name."""
    pattern = rf'<{tag}\b[^>]*class="[^"]*(?<![\w-]){class_name}(?![\w-])[^"]*"[^>]*>(.*?)</{tag}>'
    return [strip_tags(match) for match in re.findall(pattern, body, re.S)]


def table_rows(body):
    """Return the transactions table's body rows as lists of cell HTML."""
    tbody = re.search(r"<tbody[^>]*>(.*?)</tbody>", body, re.S).group(1)
    rows = re.findall(r"<tr[^>]*>(.*?)</tr>", tbody, re.S)
    return [re.findall(r"<td[^>]*>.*?</td>", row, re.S) for row in rows]


# ------------------------------------------------------------------ #
# Access                                                              #
# ------------------------------------------------------------------ #

def test_profile_renders_for_logged_in_user(client):
    login(client)
    body = profile_body(client)
    for heading in ("Summary", "Recent transactions", "Spending by category"):
        assert heading in by_class(body, "h2", "profile-heading")
    assert "profile-user" in body
    assert "css/profile.css" in body
    assert "coming in Step 4" not in body


def assert_sent_to_login(client):
    response = client.get("/profile")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/login")
    assert "₹" not in text(response)
    assert "profile-card" not in text(response)

    assert text(client.get("/login")).count(SIGN_IN_MESSAGE) == 1
    assert SIGN_IN_MESSAGE not in text(client.get("/login"))


def test_logged_out_visitor_redirected(client):
    assert_sent_to_login(client)


def test_redirected_after_logout(client):
    login(client)
    client.get("/logout")
    client.get("/")  # consume the sign-out message
    assert_sent_to_login(client)


def test_tampered_session_cookie_redirected(client):
    client.set_cookie("session", "garbage")
    assert_sent_to_login(client)


def test_post_not_allowed(client):
    login(client)
    assert client.post("/profile").status_code == 405


def test_renders_when_account_was_deleted(client):
    login(client)
    conn = db.get_db()
    try:
        with conn:
            conn.execute("DELETE FROM expenses")
            conn.execute("DELETE FROM users")
    finally:
        conn.close()
    assert by_class(profile_body(client), "h1", "profile-name") == [DEMO_NAME]


def test_profile_makes_no_database_calls(client, monkeypatch):
    login(client)

    def fail(*args, **kwargs):
        raise AssertionError("the profile page must not open a database connection")

    monkeypatch.setattr(db.sqlite3, "connect", fail)
    profile_body(client)


# ------------------------------------------------------------------ #
# User card and note                                                  #
# ------------------------------------------------------------------ #

def assert_sample_content(body):
    email, member_since = by_class(body, "p", "profile-meta")
    assert email == SAMPLE_EMAIL
    assert " ".join(member_since.split()) == "Member since 15 Jan 2026"

    assert len(by_class(body, "div", "profile-note")) == 1
    assert "Sample data" in by_class(body, "div", "profile-note")[0]

    labels = by_class(body, "dt", "profile-stat-label")
    values = by_class(body, "dd", "profile-stat-value")
    assert list(zip(labels, values, strict=True)) == [
        ("Total spent", "₹8,194.25"),
        ("Transactions", "8"),
        ("Top category", "Bills"),
    ]


def test_demo_user_card(client):
    login(client)
    body = profile_body(client)
    assert by_class(body, "h1", "profile-name") == [DEMO_NAME]
    assert by_class(body, "div", "profile-avatar") == ["DU"]
    assert_sample_content(body)


def test_new_user_sees_own_name_and_sample_figures(client):
    register_and_login(client, "Asha Rao")
    body = profile_body(client)
    assert by_class(body, "h1", "profile-name") == ["Asha Rao"]
    assert by_class(body, "div", "profile-avatar") == ["AR"]
    assert DEMO_NAME not in body
    assert DEMO_EMAIL not in body
    assert_sample_content(body)


@pytest.mark.parametrize(
    "name, expected",
    [
        ("Asha", "A"),
        ("Demo User", "DU"),
        ("Asha Devi Rao", "AR"),
        ("  Asha   Devi   Rao ", "AR"),
        ("asha rao", "AR"),
        ("", ""),
    ],
)
def test_initials(flask_app, name, expected):
    assert flask_app._initials(name) == expected


def test_name_is_escaped(client):
    register_and_login(client, "<script>alert(1)</script>")
    body = profile_body(client)
    assert "<script>alert" not in body
    # once in the navbar, once in the card
    assert body.count("&lt;script&gt;alert(1)&lt;/script&gt;") == 2


# ------------------------------------------------------------------ #
# Transactions and breakdown                                          #
# ------------------------------------------------------------------ #

def test_transactions_table(client):
    login(client)
    body = profile_body(client)

    headers = re.findall(r'<th scope="col"[^>]*>(.*?)</th>', body)
    assert headers == ["Date", "Description", "Category", "Amount"]

    rows = table_rows(body)
    assert len(rows) == 8
    assert all(len(row) == 4 for row in rows)
    assert all('class="profile-amount"' in row[3] for row in rows)

    dates = [re.search(r'datetime="([^"]+)"', row[0]).group(1) for row in rows]
    assert len(set(dates)) == 8
    assert dates == sorted(dates, reverse=True)

    assert [[strip_tags(cell) for cell in row] for row in rows] == EXPECTED_ROWS


@pytest.mark.parametrize(
    "selector, declaration",
    [
        (r"\.profile-table \.profile-amount", "text-align: right"),
        (r"\.profile-bar", "width: var(--share)"),  # makes the bars proportional
    ],
)
def test_css_rules_the_page_depends_on(selector, declaration):
    css = (PROJECT_ROOT / "static" / "css" / "profile.css").read_text(encoding="utf-8")
    rule = re.search(rf"^{selector} \{{(.*?)\}}", css, re.S | re.M).group(1)
    assert declaration in rule


def test_category_breakdown(client):
    login(client)
    body = profile_body(client)
    shown = list(
        zip(
            by_class(body, "span", "profile-category-name"),
            by_class(body, "span", "profile-category-total"),
            by_class(body, "span", "profile-category-share"),
            strict=True,
        )
    )
    assert shown == [(name, total, f"{pct}%") for name, total, pct in EXPECTED_CATEGORIES]

    bar_widths = re.findall(r'class="profile-bar" style="--share: (\d+)%"', body)
    assert [int(width) for width in bar_widths] == [pct for _, _, pct in EXPECTED_CATEGORIES]


def test_category_colours(client):
    css = (PROJECT_ROOT / "static" / "css" / "profile.css").read_text(encoding="utf-8")
    colours = dict(re.findall(r"^\.profile-cat-(\w+)\s*\{ --category: (#[0-9a-f]{6}); \}", css, re.M))
    assert set(colours) == {category.lower() for category in db.CATEGORIES}
    assert len(set(colours.values())) == len(db.CATEGORIES)  # no two share a colour

    login(client)
    body = profile_body(client)
    badges = re.findall(r'class="profile-badge profile-cat-(\w+)">([^<]+)<', body)
    assert [name for _, name in badges] == [row[2] for row in EXPECTED_ROWS]
    assert all(css_name == name.lower() for css_name, name in badges)

    # The breakdown's class sits on the <li>, so the name and bar share its colour
    items = re.findall(r'<li class="profile-cat-(\w+)">', body)
    assert items == [name.lower() for name, _, _ in EXPECTED_CATEGORIES]


def test_sample_figures_agree(flask_app):
    before = tuple(db.SAMPLE_EXPENSES)
    transactions = flask_app._sample_transactions()
    summary, categories = flask_app._summarize(transactions)

    assert summary["total_spent"] == pytest.approx(8194.25)
    assert summary["total_spent"] == pytest.approx(sum(t["amount"] for t in transactions))
    assert summary["total_spent"] == pytest.approx(sum(c["total"] for c in categories))
    assert summary["transaction_count"] == len(transactions) == 8
    assert summary["top_category"] == categories[0]["name"] == "Bills"
    assert {c["name"] for c in categories} == set(db.CATEGORIES)
    assert db.SAMPLE_EXPENSES == before


# ------------------------------------------------------------------ #
# Formatting                                                          #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize(
    "amount, expected",
    [(0, "₹0.00"), (500, "₹500.00"), (1850.5, "₹1,850.50"), (8194.25, "₹8,194.25")],
)
def test_format_inr(flask_app, amount, expected):
    assert flask_app.format_inr(amount) == expected


def test_display_date_accepts_date_and_timestamp(flask_app):
    assert flask_app.format_display_date("2026-11-02") == "02 Nov 2026"
    # users.created_at format, for when real data is connected
    assert flask_app.format_display_date("2026-11-02 10:30:00") == "02 Nov 2026"


def test_no_dollar_amounts(client):
    login(client)
    body = profile_body(client)
    assert "$" not in body
    assert "USD" not in body


# ------------------------------------------------------------------ #
# Navbar                                                              #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize("path", ["/", "/terms", "/privacy", "/profile"])
def test_navbar_name_links_to_profile(client, path):
    login(client)
    assert f'<a href="/profile" class="nav-user">{DEMO_NAME}</a>' in text(client.get(path))


@pytest.mark.parametrize("path", ["/", "/terms", "/login"])
def test_no_profile_link_when_logged_out(client, path):
    assert 'href="/profile"' not in text(client.get(path))


# ------------------------------------------------------------------ #
# Code rules                                                          #
# ------------------------------------------------------------------ #

def test_template_follows_project_rules():
    source = (PROJECT_ROOT / "templates" / "profile.html").read_text(encoding="utf-8")
    assert '{% extends "base.html" %}' in source
    assert not re.search(r"""(href|action|src)\s*=\s*["']?/""", source)
    assert "<style" not in source
    assert "get_flashed_messages" not in source
    assert not re.search(r"\|\s*safe\b", source)


# ------------------------------------------------------------------ #
# Real database isolation (keep this last)                            #
# ------------------------------------------------------------------ #

def test_real_db_file_unchanged():
    assert _fingerprint(REAL_DB_PATH) == REAL_DB_FINGERPRINT
