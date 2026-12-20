"""Tests for the profile page (Specs 04 and 05).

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

# One date per db.SAMPLE_EXPENSES entry, oldest first. Seeded dates depend on
# today's date and can repeat, so tests that check dates use these instead.
FIXED_DATES = [
    "2026-11-02",
    "2026-11-05",
    "2026-11-08",
    "2026-11-12",
    "2026-11-15",
    "2026-11-19",
    "2026-11-23",
    "2026-11-27",
]

# The sample expenses on those dates: (date, description, category, amount), newest first.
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


def run_sql(query, params=()):
    """Run one statement on the temporary database and commit it."""
    conn = db.get_db()
    try:
        with conn:
            conn.execute(query, params)
    finally:
        conn.close()


def add_expense(email, amount, category="Food", date="2026-11-02", description="Lunch"):
    run_sql(
        "INSERT INTO expenses (user_id, amount, category, date, description) "
        "VALUES (?, ?, ?, ?, ?)",
        (db.get_user_by_email(email)["id"], amount, category, date, description),
    )


def login_with_fixed_expenses(client):
    """Sign in as a new user who has the sample expenses on FIXED_DATES."""
    register_and_login(client, "Asha Rao", "asha@example.com")
    for (category, amount, description), date in zip(
        db.SAMPLE_EXPENSES, FIXED_DATES, strict=True
    ):
        add_expense("asha@example.com", amount, category, date, description)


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


def row_texts(body):
    return [[strip_tags(cell) for cell in row] for row in table_rows(body)]


def stats(body):
    """Return the summary values: [total spent, transactions, top category]."""
    labels = by_class(body, "dt", "profile-stat-label")
    assert labels == ["Total spent", "Transactions", "Top category"]
    return by_class(body, "dd", "profile-stat-value")


def breakdown(body):
    """Return the category breakdown as (name, total, share) text."""
    return list(
        zip(
            by_class(body, "span", "profile-category-name"),
            by_class(body, "span", "profile-category-total"),
            by_class(body, "span", "profile-category-share"),
            strict=True,
        )
    )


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


def test_deleted_account_is_signed_out(client):
    login(client)
    run_sql("DELETE FROM expenses")
    run_sql("DELETE FROM users")
    assert_sent_to_login(client)  # /login shows its form, so there is no redirect loop
    with client.session_transaction() as session:
        assert "user_id" not in session
        assert "user_name" not in session


def test_no_expenses_read_when_not_signed_in(flask_app, client, monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("expenses must not be read for this visitor")

    monkeypatch.setattr(flask_app, "get_recent_expenses", fail)
    monkeypatch.setattr(flask_app, "get_category_totals", fail)
    assert_sent_to_login(client)


# ------------------------------------------------------------------ #
# User card and summary                                               #
# ------------------------------------------------------------------ #

def test_demo_user_card_and_summary(client):
    run_sql("UPDATE users SET created_at = ?", ("2026-03-09 10:30:00",))
    login(client)
    body = profile_body(client)
    assert by_class(body, "h1", "profile-name") == [DEMO_NAME]
    assert by_class(body, "div", "profile-avatar") == ["DU"]

    email, member_since = by_class(body, "p", "profile-meta")
    assert email == DEMO_EMAIL
    assert " ".join(member_since.split()) == "Member since 09 Mar 2026"
    assert stats(body) == ["₹8,194.25", "8", "Bills"]


def test_new_user_sees_own_details_and_empty_state(client):
    register_and_login(client, "Asha Rao")
    body = profile_body(client)
    assert by_class(body, "h1", "profile-name") == ["Asha Rao"]
    assert by_class(body, "div", "profile-avatar") == ["AR"]
    assert by_class(body, "p", "profile-meta")[0] == "new@example.com"
    assert DEMO_NAME not in body
    assert DEMO_EMAIL not in body

    assert stats(body) == ["₹0.00", "0", "—"]
    assert by_class(body, "p", "profile-empty") == ["No expenses yet."] * 2
    for heading in ("Recent transactions", "Spending by category"):
        assert heading in by_class(body, "h2", "profile-heading")
    assert "<table" not in body
    assert "profile-table-wrap" not in body  # no empty region left to focus
    assert "profile-breakdown" not in body


def test_card_name_comes_from_database(client):
    login(client)
    run_sql("UPDATE users SET name = ?", ("Asha Rao",))  # the session keeps the old name
    body = profile_body(client)
    assert by_class(body, "h1", "profile-name") == ["Asha Rao"]
    assert by_class(body, "div", "profile-avatar") == ["AR"]


def test_missing_created_at_hides_member_since(client):
    run_sql("UPDATE users SET created_at = NULL")
    login(client)
    body = profile_body(client)
    assert by_class(body, "p", "profile-meta") == [DEMO_EMAIL]
    assert "Member since" not in body


def test_sample_data_is_gone(client):
    login(client)
    body = profile_body(client)
    assert "Sample data" not in body
    assert "sample@example.com" not in body
    assert "profile-note" not in body
    assert "SAMPLE_" not in (PROJECT_ROOT / "app.py").read_text(encoding="utf-8")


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
    login_with_fixed_expenses(client)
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

    assert row_texts(body) == EXPECTED_ROWS


def test_new_expense_shows_on_next_request(client):
    register_and_login(client, "Asha Rao")
    assert stats(profile_body(client)) == ["₹0.00", "0", "—"]

    add_expense("new@example.com", 100000, "Bills", "2026-11-03", "Rent")
    body = profile_body(client)
    assert stats(body) == ["₹1,00,000.00", "1", "Bills"]
    assert row_texts(body) == [["03 Nov 2026", "Rent", "Bills", "₹1,00,000.00"]]
    assert breakdown(body) == [("Bills", "₹1,00,000.00", "100%")]


def test_users_only_see_their_own_expenses(client):
    login_with_fixed_expenses(client)
    add_expense(DEMO_EMAIL, 99999, "Health", "2026-11-30", "Belongs to the demo user")
    demo_id = db.get_user_by_email(DEMO_EMAIL)["id"]

    for path in ("/profile", f"/profile?user_id={demo_id}"):
        body = text(client.get(path))
        assert "Belongs to the demo user" not in body
        assert row_texts(body) == EXPECTED_ROWS
        assert stats(body) == ["₹8,194.25", "8", "Bills"]

    client.get("/logout")
    login(client)
    body = profile_body(client)
    assert "Belongs to the demo user" in body
    assert stats(body) == ["₹1,08,193.25", "9", "Health"]


def test_table_shows_latest_10_but_figures_count_all(client):
    register_and_login(client, "Asha Rao")
    add_expense("new@example.com", 5000, "Bills", "2026-10-01", "too old 1")
    add_expense("new@example.com", 5000, "Bills", "2026-10-02", "too old 2")
    for day in range(1, 9):
        add_expense("new@example.com", 100, "Food", f"2026-11-{day:02d}", f"day {day}")
    add_expense("new@example.com", 100, "Food", "2026-11-08", "day 8, second")
    add_expense("new@example.com", 100, "Food", "2026-11-08", "day 8, third")

    body = profile_body(client)
    assert [row[1] for row in row_texts(body)] == [
        "day 8, third", "day 8, second", "day 8",
        "day 7", "day 6", "day 5", "day 4", "day 3", "day 2", "day 1",
    ]
    assert stats(body) == ["₹11,000.00", "12", "Bills"]
    assert breakdown(body) == [("Bills", "₹10,000.00", "91%"), ("Food", "₹1,000.00", "9%")]


def test_tied_categories_are_alphabetical(client):
    register_and_login(client, "Asha Rao")
    for category in ("Transport", "Food", "Shopping"):
        add_expense("new@example.com", 250, category)
    body = profile_body(client)
    assert [name for name, _, _ in breakdown(body)] == ["Food", "Shopping", "Transport"]
    assert stats(body)[2] == "Food"


def test_zero_amounts(client):
    register_and_login(client, "Asha Rao")
    add_expense("new@example.com", 0, "Food")
    add_expense("new@example.com", 0, "Bills")
    body = profile_body(client)
    assert stats(body) == ["₹0.00", "2", "Bills"]
    assert breakdown(body) == [("Bills", "₹0.00", "0%"), ("Food", "₹0.00", "0%")]


@pytest.mark.parametrize("description", [None, "", "  "])
def test_missing_description_shows_dash(client, description):
    register_and_login(client, "Asha Rao")
    add_expense("new@example.com", 50, description=description)
    assert row_texts(profile_body(client))[0][1] == "—"


def test_description_is_escaped(client):
    register_and_login(client, "Asha Rao")
    add_expense("new@example.com", 50, description="<script>alert(1)</script>")
    body = profile_body(client)
    assert "<script>alert" not in body
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in body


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
    assert breakdown(body) == [(name, total, f"{pct}%") for name, total, pct in EXPECTED_CATEGORIES]

    bar_widths = re.findall(r'class="profile-bar" style="--share: (\d+)%"', body)
    assert [int(width) for width in bar_widths] == [pct for _, _, pct in EXPECTED_CATEGORIES]


def test_category_colours(client):
    css = (PROJECT_ROOT / "static" / "css" / "profile.css").read_text(encoding="utf-8")
    colours = dict(re.findall(r"^\.profile-cat-(\w+)\s*\{ --category: (#[0-9a-f]{6}); \}", css, re.M))
    assert set(colours) == {category.lower() for category in db.CATEGORIES}
    assert len(set(colours.values())) == len(db.CATEGORIES)  # no two share a colour

    login_with_fixed_expenses(client)
    body = profile_body(client)
    badges = re.findall(r'class="profile-badge profile-cat-(\w+)">([^<]+)<', body)
    assert [name for _, name in badges] == [row[2] for row in EXPECTED_ROWS]
    assert all(css_name == name.lower() for css_name, name in badges)

    # The breakdown's class sits on the <li>, so the name and bar share its colour
    items = re.findall(r'<li class="profile-cat-(\w+)">', body)
    assert items == [name.lower() for name, _, _ in EXPECTED_CATEGORIES]


# ------------------------------------------------------------------ #
# Section builders (plain dicts stand in for database rows)           #
# ------------------------------------------------------------------ #

def expense_row(**changes):
    row = {
        "id": 1,
        "date": "2026-11-02",
        "description": "Monthly groceries",
        "category": "Food",
        "amount": 1850.5,
    }
    return row | changes


def total_row(category, total, expense_count=1):
    return {"category": category, "total": total, "expense_count": expense_count}


def test_build_transactions_keeps_order_and_fields(flask_app):
    rows = [expense_row(id=2, category="Bills"), expense_row(id=9), expense_row(id=5)]
    built = flask_app._build_transactions(rows)
    assert [t["category"] for t in built] == ["Bills", "Food", "Food"]
    assert built[1] == {
        "date": "2026-11-02",
        "description": "Monthly groceries",
        "category": "Food",
        "amount": 1850.5,
    }


@pytest.mark.parametrize("description", [None, "", "   "])
def test_build_transactions_blank_description_is_none(flask_app, description):
    built = flask_app._build_transactions([expense_row(description=description)])
    assert built[0]["description"] is None


def test_build_transactions_empty(flask_app):
    assert flask_app._build_transactions([]) == []


def test_build_summary_totals(flask_app):
    rows = [total_row("Bills", 2340.0), total_row("Food", 2270.5, 2)]
    assert flask_app._build_summary(rows) == {
        "total_spent": 4610.5,
        "transaction_count": 3,
        "top_category": "Bills",
    }


def test_build_summary_empty(flask_app):
    assert flask_app._build_summary([]) == {
        "total_spent": 0,
        "transaction_count": 0,
        "top_category": None,
    }


def test_build_category_breakdown_percentages(flask_app):
    rows = [total_row("Bills", 600.0), total_row("Food", 300.0, 4), total_row("Other", 100.0)]
    assert flask_app._build_category_breakdown(rows) == [
        {"name": "Bills", "total": 600.0, "percentage": 60},
        {"name": "Food", "total": 300.0, "percentage": 30},
        {"name": "Other", "total": 100.0, "percentage": 10},
    ]


def test_build_category_breakdown_zero_total(flask_app):
    built = flask_app._build_category_breakdown([total_row("Bills", 0.0), total_row("Food", 0.0)])
    assert [(c["name"], c["percentage"]) for c in built] == [("Bills", 0), ("Food", 0)]


def test_build_category_breakdown_empty(flask_app):
    assert flask_app._build_category_breakdown([]) == []


# ------------------------------------------------------------------ #
# Formatting                                                          #
# ------------------------------------------------------------------ #

@pytest.mark.parametrize(
    "amount, expected",
    [
        (0, "₹0.00"),
        (500, "₹500.00"),
        (1850.5, "₹1,850.50"),
        (8194.25, "₹8,194.25"),
        (99999.99, "₹99,999.99"),
        (99999.999, "₹1,00,000.00"),  # rounds up into the next group
        (100000, "₹1,00,000.00"),
        (12345678.9, "₹1,23,45,678.90"),
    ],
)
def test_format_inr(flask_app, amount, expected):
    assert flask_app.format_inr(amount) == expected


def test_display_date_accepts_date_and_timestamp(flask_app):
    assert flask_app.format_display_date("2026-11-02") == "02 Nov 2026"
    # users.created_at format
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
