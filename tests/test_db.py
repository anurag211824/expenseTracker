"""Tests for the SQLite data layer in database/db.py.

Every test runs against a temporary database file. Never import `app` here:
doing so would create and seed the real expense_tracker.db.
"""

import re
import sqlite3
from datetime import date
from pathlib import Path

import pytest
from werkzeug.security import check_password_hash

import database.db as db

REAL_DB_PATH = db.DB_PATH

SPEC_CATEGORIES = {
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
}


# ------------------------------------------------------------------ #
# Fixtures                                                            #
# ------------------------------------------------------------------ #

@pytest.fixture(autouse=True)
def temp_db_path(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setattr(db, "DB_PATH", path)
    return path


@pytest.fixture
def conn():
    db.init_db()
    connection = db.get_db()
    yield connection
    connection.close()


@pytest.fixture
def seeded_conn():
    db.init_db()
    db.seed_db()
    connection = db.get_db()
    yield connection
    connection.close()


def table_columns(connection, table):
    rows = connection.execute(
        'SELECT name, type, "notnull", pk FROM pragma_table_info(?)', (table,)
    ).fetchall()
    return {row["name"]: (row["type"], row["notnull"], row["pk"]) for row in rows}


COUNT_QUERIES = {
    "users": "SELECT COUNT(*) FROM users",
    "expenses": "SELECT COUNT(*) FROM expenses",
}


def count(connection, table):
    return connection.execute(COUNT_QUERIES[table]).fetchone()[0]


# ------------------------------------------------------------------ #
# Connection and schema                                               #
# ------------------------------------------------------------------ #

def test_default_db_path_is_project_root():
    project_root = Path(__file__).resolve().parent.parent
    assert REAL_DB_PATH == project_root / "expense_tracker.db"


def test_init_db_creates_db_file(temp_db_path):
    assert not temp_db_path.exists()
    db.init_db()
    assert temp_db_path.exists()


def test_get_db_row_factory_and_foreign_keys(conn):
    assert conn.row_factory is sqlite3.Row
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_users_table_columns(conn):
    assert table_columns(conn, "users") == {
        "id": ("INTEGER", 0, 1),
        "name": ("TEXT", 1, 0),
        "email": ("TEXT", 1, 0),
        "password_hash": ("TEXT", 1, 0),
        "created_at": ("TEXT", 0, 0),
    }


def test_expenses_table_columns(conn):
    assert table_columns(conn, "expenses") == {
        "id": ("INTEGER", 0, 1),
        "user_id": ("INTEGER", 1, 0),
        "amount": ("REAL", 1, 0),
        "category": ("TEXT", 1, 0),
        "date": ("TEXT", 1, 0),
        "description": ("TEXT", 0, 0),
        "created_at": ("TEXT", 0, 0),
    }


def test_expenses_foreign_key_to_users(conn):
    fks = conn.execute(
        'SELECT "table", "from", "to" FROM pragma_foreign_key_list(?)', ("expenses",)
    ).fetchall()
    assert [tuple(fk) for fk in fks] == [("users", "user_id", "id")]


def test_created_at_default_populated(conn):
    conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("A", "a@example.com", "x"),
    )
    created_at = conn.execute("SELECT created_at FROM users").fetchone()[0]
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", created_at)


# ------------------------------------------------------------------ #
# Idempotency                                                         #
# ------------------------------------------------------------------ #

def test_init_db_is_idempotent():
    db.init_db()
    first = db.get_db()
    try:
        first.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Keep Me", "keep@example.com", "x"),
        )
        first.commit()
    finally:
        first.close()

    db.init_db()

    connection = db.get_db()
    try:
        assert count(connection, "users") == 1
    finally:
        connection.close()


def test_seed_db_no_duplicates_on_rerun():
    db.init_db()
    db.seed_db()
    db.seed_db()
    db.seed_db()

    connection = db.get_db()
    try:
        assert count(connection, "users") == 1
        assert count(connection, "expenses") == 8
    finally:
        connection.close()


def test_seed_db_skips_when_users_exist(conn):
    conn.execute(
        "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
        ("Someone", "someone@example.com", "x"),
    )
    conn.commit()

    db.seed_db()

    assert count(conn, "users") == 1
    assert count(conn, "expenses") == 0
    demo = conn.execute(
        "SELECT 1 FROM users WHERE email = ?", ("demo@spendly.com",)
    ).fetchone()
    assert demo is None


# ------------------------------------------------------------------ #
# Seed content                                                        #
# ------------------------------------------------------------------ #

def test_seed_db_inserts_demo_user_and_8_expenses(seeded_conn):
    users = seeded_conn.execute("SELECT id, name, email FROM users").fetchall()
    assert len(users) == 1
    demo = users[0]
    assert demo["name"] == "Demo User"
    assert demo["email"] == "demo@spendly.com"

    user_ids = seeded_conn.execute("SELECT user_id FROM expenses").fetchall()
    assert len(user_ids) == 8
    assert {row["user_id"] for row in user_ids} == {demo["id"]}


def test_demo_password_is_hashed(seeded_conn):
    password_hash = seeded_conn.execute(
        "SELECT password_hash FROM users WHERE email = ?", ("demo@spendly.com",)
    ).fetchone()["password_hash"]
    assert password_hash != "demo123"
    assert check_password_hash(password_hash, "demo123")
    assert not check_password_hash(password_hash, "wrong-password")


def test_seed_covers_all_categories(seeded_conn):
    rows = seeded_conn.execute("SELECT DISTINCT category FROM expenses").fetchall()
    assert {row["category"] for row in rows} == SPEC_CATEGORIES


def test_seed_dates_iso_and_current_month(seeded_conn):
    today = date.today()
    rows = seeded_conn.execute("SELECT date FROM expenses").fetchall()
    for row in rows:
        value = row["date"]
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", value)
        parsed = date.fromisoformat(value)
        assert parsed.isoformat() == value
        assert (parsed.year, parsed.month) == (today.year, today.month)
        assert parsed <= today


@pytest.mark.parametrize(
    "today",
    [
        date(2026, 2, 1),
        date(2026, 2, 28),
        date(2024, 2, 29),
        date(2026, 12, 31),
    ],
)
def test_sample_expense_dates_edge_cases(today):
    dates = [date.fromisoformat(d) for d in db._sample_expense_dates(today)]
    assert len(dates) == 8
    assert dates == sorted(dates)
    assert dates[0] == today.replace(day=1)
    assert dates[-1] == today
    assert all((d.year, d.month) == (today.year, today.month) for d in dates)
    assert all(d <= today for d in dates)


def test_amount_stored_as_real(seeded_conn):
    rows = seeded_conn.execute("SELECT DISTINCT typeof(amount) FROM expenses").fetchall()
    assert [row[0] for row in rows] == ["real"]


# ------------------------------------------------------------------ #
# Constraints and errors                                              #
# ------------------------------------------------------------------ #

def test_duplicate_email_raises_integrity_error(seeded_conn):
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        seeded_conn.execute(
            "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
            ("Copycat", "demo@spendly.com", "x"),
        )


def test_expense_with_bad_user_id_raises_integrity_error(conn):
    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date) VALUES (?, ?, ?, ?)",
            (9999, 100.0, "Food", "2026-12-01"),
        )


def test_invalid_query_raises_operational_error(conn):
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("SELECT * FROM no_such_table")


def test_rows_support_dict_access(seeded_conn):
    row = seeded_conn.execute("SELECT id, name, email FROM users").fetchone()
    assert row["email"] == "demo@spendly.com"
    assert set(row.keys()) == {"id", "name", "email"}
    assert dict(row)["name"] == "Demo User"


# ------------------------------------------------------------------ #
# User helpers                                                        #
# ------------------------------------------------------------------ #

def test_get_user_by_email_returns_row(seeded_conn):
    user = db.get_user_by_email("demo@spendly.com")
    assert isinstance(user, sqlite3.Row)
    assert user["name"] == "Demo User"
    assert user["email"] == "demo@spendly.com"
    assert check_password_hash(user["password_hash"], "demo123")


def test_get_user_by_email_returns_none_for_unknown(seeded_conn):
    assert db.get_user_by_email("nobody@example.com") is None


def test_get_user_by_email_on_empty_db_returns_none(conn):
    assert db.get_user_by_email("demo@spendly.com") is None


def test_create_user_returns_new_id(conn):
    user_id = db.create_user("Asha Rao", "asha@example.com", "secret123")
    assert count(conn, "users") == 1
    row = conn.execute(
        "SELECT id, name, email FROM users WHERE email = ?", ("asha@example.com",)
    ).fetchone()
    assert row["id"] == user_id
    assert row["name"] == "Asha Rao"


def test_create_user_hashes_password(conn):
    db.create_user("Asha Rao", "asha@example.com", "secret123")
    password_hash = conn.execute(
        "SELECT password_hash FROM users WHERE email = ?", ("asha@example.com",)
    ).fetchone()["password_hash"]
    assert password_hash != "secret123"
    assert check_password_hash(password_hash, "secret123")


def test_create_user_duplicate_raises_integrity_error(seeded_conn):
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE"):
        db.create_user("Copycat", "demo@spendly.com", "secret123")
    assert count(seeded_conn, "users") == 1


def test_get_user_by_id_returns_row_without_password_hash(conn):
    user_id = db.create_user("Asha Rao", "asha@example.com", "secret123")
    user = db.get_user_by_id(user_id)
    assert isinstance(user, sqlite3.Row)
    assert set(user.keys()) == {"id", "name", "email", "created_at"}
    assert (user["id"], user["name"], user["email"]) == (
        user_id, "Asha Rao", "asha@example.com",
    )
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", user["created_at"])


def test_get_user_by_id_returns_none_for_unknown(seeded_conn):
    assert db.get_user_by_id(9999) is None


# ------------------------------------------------------------------ #
# Expense helpers                                                     #
# ------------------------------------------------------------------ #

def add_expenses(connection, user_id, rows):
    """Insert (amount, category, date, description) rows and return their ids in order."""
    with connection:
        return [
            connection.execute(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                (user_id, *row),
            ).lastrowid
            for row in rows
        ]


@pytest.fixture
def user_id(conn):
    return db.create_user("Asha Rao", "asha@example.com", "secret123")


def test_recent_expenses_order_and_columns(conn, user_id):
    middle, newest_a, oldest, newest_b = add_expenses(conn, user_id, [
        (10.0, "Food", "2026-11-05", "middle"),
        (20.0, "Bills", "2026-11-09", "newest, added first"),
        (30.0, "Other", "2026-10-31", None),
        (40.0, "Health", "2026-11-09", "newest, added last"),
    ])
    rows = db.get_recent_expenses(user_id)
    assert [row["id"] for row in rows] == [newest_b, newest_a, middle, oldest]
    assert set(rows[0].keys()) == {"id", "date", "description", "category", "amount"}
    assert rows[-1]["description"] is None


def test_recent_expenses_limit(conn, user_id):
    ids = add_expenses(conn, user_id, [
        (1.0, "Food", f"2026-11-{day:02d}", None) for day in range(1, 13)
    ])
    newest_first = ids[::-1]
    assert [row["id"] for row in db.get_recent_expenses(user_id)] == newest_first[:10]
    assert [row["id"] for row in db.get_recent_expenses(user_id, limit=3)] == newest_first[:3]


def test_category_totals_cover_all_expenses(conn, user_id):
    add_expenses(conn, user_id, [(10.5, "Food", "2026-11-01", None)] * 12)
    add_expenses(conn, user_id, [(500.0, "Bills", "2020-01-01", None)])
    rows = db.get_category_totals(user_id)
    assert [tuple(row) for row in rows] == [("Bills", 500.0, 1), ("Food", 126.0, 12)]
    assert list(rows[0].keys()) == ["category", "total", "expense_count"]


def test_category_totals_ties_are_alphabetical(conn, user_id):
    # 0.1 + 0.2 is slightly more than 0.3 as a float, so this needs the rounding
    add_expenses(conn, user_id, [
        (0.1, "Food", "2026-11-01", None),
        (0.2, "Food", "2026-11-02", None),
        (0.3, "Bills", "2026-11-03", None),
    ])
    rows = db.get_category_totals(user_id)
    assert [(row["category"], row["total"]) for row in rows] == [("Bills", 0.3), ("Food", 0.3)]


def test_expense_helpers_only_return_own_rows(conn, user_id):
    other_id = db.create_user("Ravi Nair", "ravi@example.com", "secret123")
    own = add_expenses(conn, user_id, [(10.0, "Food", "2026-11-01", None)])
    add_expenses(conn, other_id, [(99.0, "Bills", "2026-11-02", None)])
    assert [row["id"] for row in db.get_recent_expenses(user_id)] == own
    assert [row["category"] for row in db.get_category_totals(user_id)] == ["Food"]


def test_expense_helpers_return_empty_lists(conn, user_id):
    for some_id in (user_id, 9999):  # no expenses, and no such user
        assert db.get_recent_expenses(some_id) == []
        assert db.get_category_totals(some_id) == []
