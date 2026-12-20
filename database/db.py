"""SQLite data layer for Spendly: connection, schema and development seed data."""

import sqlite3
from datetime import date
from pathlib import Path

from werkzeug.security import generate_password_hash

# Project-root database file. Tests monkeypatch this, so always read it at call time.
DB_PATH = Path(__file__).resolve().parent.parent / "expense_tracker.db"

CATEGORIES = (
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    amount      REAL    NOT NULL,
    category    TEXT    NOT NULL,
    date        TEXT    NOT NULL,
    description TEXT,
    created_at  TEXT    DEFAULT (datetime('now')),
    FOREIGN KEY (user_id) REFERENCES users (id)
);
"""

DEMO_USER = {
    "name": "Demo User",
    "email": "demo@spendly.com",
    "password": "demo123",
}

# (category, amount in INR, description) — in date order.
SAMPLE_EXPENSES = (
    ("Food", 1850.50, "Monthly groceries"),
    ("Transport", 500.00, "Metro card recharge"),
    ("Bills", 2340.00, "Electricity bill"),
    ("Health", 385.75, "Pharmacy - cough syrup and vitamins"),
    ("Food", 420.00, "Lunch at a South Indian restaurant"),
    ("Entertainment", 649.00, "Movie tickets for two"),
    ("Shopping", 1299.00, "Cotton kurta"),
    ("Other", 750.00, "Birthday gift for a friend"),
)


def get_db():
    """Return a new SQLite connection with dict-style rows and foreign keys on.

    The caller is responsible for closing the connection.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create all tables if they don't exist. Safe to call repeatedly."""
    conn = get_db()
    try:
        conn.executescript(SCHEMA)
    finally:
        conn.close()


def _sample_expense_dates(today):
    """Return one YYYY-MM-DD string per sample expense, spread from the 1st to today."""
    last = len(SAMPLE_EXPENSES) - 1
    return [
        today.replace(day=1 + (i * (today.day - 1)) // last).isoformat()
        for i in range(len(SAMPLE_EXPENSES))
    ]


def seed_db():
    """Insert the demo user and sample expenses, only if no users exist yet."""
    conn = get_db()
    try:
        if conn.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None:
            return

        dates = _sample_expense_dates(date.today())
        with conn:  # one transaction: commit on success, roll back on error
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (
                    DEMO_USER["name"],
                    DEMO_USER["email"],
                    generate_password_hash(DEMO_USER["password"]),
                ),
            )
            user_id = cursor.lastrowid
            conn.executemany(
                "INSERT INTO expenses (user_id, amount, category, date, description) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (user_id, amount, category, expense_date, description)
                    for (category, amount, description), expense_date in zip(
                        SAMPLE_EXPENSES, dates
                    )
                ],
            )
    finally:
        conn.close()


def get_user_by_email(email):
    """Return the users row (sqlite3.Row) for this email, or None.

    The caller must pass an already-normalized (trimmed, lowercased) email.
    """
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, password_hash, created_at FROM users WHERE email = ?",
            (email,),
        ).fetchone()
    finally:
        conn.close()


def get_user_by_id(user_id):
    """Return the user's id, name, email and created_at (sqlite3.Row), or None.

    The password hash is left out on purpose.
    """
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, name, email, created_at FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()
    finally:
        conn.close()


def get_recent_expenses(user_id, limit=10):
    """Return the user's latest expenses as a list of sqlite3.Row, newest first.

    Expenses with the same date are ordered by highest id first.
    """
    conn = get_db()
    try:
        return conn.execute(
            "SELECT id, date, description, category, amount FROM expenses "
            "WHERE user_id = ? ORDER BY date DESC, id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
    finally:
        conn.close()


def get_category_totals(user_id):
    """Return one sqlite3.Row (category, total, expense_count) per category used.

    Covers all of the user's expenses, highest total first, ties in alphabetical order.
    """
    conn = get_db()
    try:
        # ROUND removes float noise, so equal totals really compare as equal
        return conn.execute(
            "SELECT category, ROUND(SUM(amount), 2) AS total, COUNT(*) AS expense_count "
            "FROM expenses WHERE user_id = ? "
            "GROUP BY category ORDER BY total DESC, category ASC",
            (user_id,),
        ).fetchall()
    finally:
        conn.close()


def create_user(name, email, password):
    """Hash the password, insert the user and return the new user's id.

    The caller must pass an already-normalized email.
    Raises sqlite3.IntegrityError if the email is already registered.
    """
    conn = get_db()
    try:
        with conn:  # commit on success, roll back on error
            cursor = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            )
        return cursor.lastrowid
    finally:
        conn.close()
