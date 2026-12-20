import os
import sqlite3
from datetime import datetime

from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import (
    create_user,
    get_category_totals,
    get_db,
    get_recent_expenses,
    get_user_by_email,
    get_user_by_id,
    init_db,
    seed_db,
)

app = Flask(__name__)
# Needed for flash(). The fallback is for local development only.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-insecure-key")


# ------------------------------------------------------------------ #
# Registration messages                                               #
# ------------------------------------------------------------------ #

NAME_REQUIRED_ERROR = "Please enter your name."
EMAIL_REQUIRED_ERROR = "Please enter your email address."
EMAIL_INVALID_ERROR = "Please enter a valid email address."
PASSWORD_SHORT_ERROR = "Password must be at least 8 characters."
EMAIL_TAKEN_ERROR = "That email is already registered."
REGISTER_SUCCESS_MESSAGE = "Account created — please sign in."

MIN_PASSWORD_LENGTH = 8


# ------------------------------------------------------------------ #
# Login messages                                                      #
# ------------------------------------------------------------------ #

LOGIN_REQUIRED_ERROR = "Please enter your email and password."
LOGIN_INVALID_ERROR = "Invalid email or password."
LOGIN_WELCOME_MESSAGE = "Welcome back, {name}!"
LOGOUT_MESSAGE = "You have been signed out."


# ------------------------------------------------------------------ #
# Profile message                                                     #
# ------------------------------------------------------------------ #

PROFILE_LOGIN_REQUIRED_MESSAGE = "Please sign in to view your profile."


# ------------------------------------------------------------------ #
# Database setup                                                      #
# ------------------------------------------------------------------ #

with app.app_context():
    init_db()
    seed_db()


# ------------------------------------------------------------------ #
# Validation helpers                                                  #
# ------------------------------------------------------------------ #

def _is_valid_email(email):
    """Simple structural check: one @, text on both sides, a dot in the domain."""
    if email.count("@") != 1:
        return False
    local, domain = email.split("@")
    return bool(local) and "." in domain and not domain.startswith(".") \
        and not domain.endswith(".")


def _validate_registration(name, email, password):
    """Return the first validation error message, or None if the input is valid."""
    if not name:
        return NAME_REQUIRED_ERROR
    if not email:
        return EMAIL_REQUIRED_ERROR
    if not _is_valid_email(email):
        return EMAIL_INVALID_ERROR
    if len(password) < MIN_PASSWORD_LENGTH:
        return PASSWORD_SHORT_ERROR
    return None


# ------------------------------------------------------------------ #
# Session helpers                                                     #
# ------------------------------------------------------------------ #

def _is_logged_in():
    return "user_id" in session


def _authenticate(email, password):
    """Return (user, None) if the credentials match, otherwise (None, error message)."""
    if not email or not password:
        return None, LOGIN_REQUIRED_ERROR
    user = get_user_by_email(email)
    if user is None or not check_password_hash(user["password_hash"], password):
        return None, LOGIN_INVALID_ERROR
    return user, None


# ------------------------------------------------------------------ #
# Template filters                                                    #
# ------------------------------------------------------------------ #

@app.template_filter("inr")
def format_inr(amount):
    """Format rupees with Indian digit grouping, e.g. 12345678.9 -> ₹1,23,45,678.90."""
    sign = "-" if amount < 0 else ""
    whole, paise = f"{abs(amount):.2f}".split(".")  # round before grouping
    head, groups = whole[:-3], [whole[-3:]]
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return f"₹{sign}{','.join(groups)}.{paise}"


@app.template_filter("display_date")
def format_display_date(value):
    """Format an ISO date string for display, e.g. 2026-11-02 -> 02 Nov 2026."""
    return datetime.fromisoformat(value).strftime("%d %b %Y")


# ------------------------------------------------------------------ #
# Profile helpers                                                     #
# ------------------------------------------------------------------ #

def _initials(name):
    """Return the uppercase first letters of the first and last words of the name."""
    words = name.split()
    if not words:
        return ""
    letters = words[0][0]
    if len(words) > 1:
        letters += words[-1][0]
    return letters.upper()


# ------------------------------------------------------------------ #
# Profile section 1: transaction history                              #
# ------------------------------------------------------------------ #

def _build_transactions(expenses):
    """Return the expense rows as dicts for the transactions table, in the same order.

    Each row has date, description, category and amount. A null, empty or blank
    description becomes None.
    """
    transactions = []
    for row in expenses:
        description = row["description"]
        if not description or not description.strip():
            description = None
        transactions.append(
            {
                "date": row["date"],
                "description": description,
                "category": row["category"],
                "amount": row["amount"],
            }
        )
    return transactions


# ------------------------------------------------------------------ #
# Profile section 2: summary stats                                    #
# ------------------------------------------------------------------ #

def _build_summary(category_totals):
    """Return total_spent, transaction_count and top_category for the summary.

    Each row has category, total and expense_count, highest total first.
    With no rows, the numbers are 0 and top_category is None.
    """
    return {
        "total_spent": sum(row["total"] for row in category_totals),
        "transaction_count": sum(row["expense_count"] for row in category_totals),
        "top_category": category_totals[0]["category"] if category_totals else None,
    }


# ------------------------------------------------------------------ #
# Profile section 3: category breakdown                               #
# ------------------------------------------------------------------ #

def _build_category_breakdown(category_totals):
    """Return a name, total and percentage dict per category, in the same order.

    Each row has category, total and expense_count. The percentage is the share of
    all spending as a whole number, or 0 if nothing was spent.
    """
    total_spent = sum(row["total"] for row in category_totals)
    return [
        {
            "name": row["category"],
            "total": row["total"],
            "percentage": round(100 * row["total"] / total_spent) if total_spent else 0,
        }
        for row in category_totals
    ]


# ------------------------------------------------------------------ #
# Routes                                                            #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if _is_logged_in():
        return redirect(url_for("profile"))
    if request.method == "GET":
        return render_template("register.html")

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")  # not trimmed on purpose

    error = _validate_registration(name, email, password)
    if error is None and get_user_by_email(email) is not None:
        error = EMAIL_TAKEN_ERROR
    if error is None:
        try:
            create_user(name, email, password)
        except sqlite3.IntegrityError:  # duplicate slipped past the check
            error = EMAIL_TAKEN_ERROR

    if error is not None:
        return render_template("register.html", error=error, name=name, email=email)

    flash(REGISTER_SUCCESS_MESSAGE, "success")
    return redirect(url_for("login"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if _is_logged_in():
        return redirect(url_for("profile"))
    if request.method == "GET":
        return render_template("login.html")

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")  # not trimmed on purpose

    user, error = _authenticate(email, password)
    if error is not None:
        return render_template("login.html", error=error, email=email)

    session.clear()  # drop any old session data before starting a new one
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    flash(LOGIN_WELCOME_MESSAGE.format(name=user["name"]), "success")  # after clear()
    return redirect(url_for("profile"))


@app.route("/logout")
def logout():
    was_logged_in = _is_logged_in()
    session.clear()
    if was_logged_in:
        flash(LOGOUT_MESSAGE, "info")  # after clear(), which would erase it
    return redirect(url_for("landing"))


@app.route("/profile")
def profile():
    account = get_user_by_id(session["user_id"]) if _is_logged_in() else None
    if account is None:  # signed out, or the account no longer exists
        session.clear()
        flash(PROFILE_LOGIN_REQUIRED_MESSAGE, "info")  # after clear(), which would erase it
        return redirect(url_for("login"))

    user = {
        "name": account["name"],
        "initials": _initials(account["name"]),
        "email": account["email"],
        "member_since": account["created_at"],
    }
    category_totals = get_category_totals(account["id"])
    return render_template(
        "profile.html",
        user=user,
        summary=_build_summary(category_totals),
        transactions=_build_transactions(get_recent_expenses(account["id"])),
        categories=_build_category_breakdown(category_totals),
    )


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/expenses/add")
def add_expense():
    return "Add expense — coming in Step 7"


@app.route("/expenses/<int:id>/edit")
def edit_expense(id):
    return "Edit expense — coming in Step 8"


@app.route("/expenses/<int:id>/delete")
def delete_expense(id):
    return "Delete expense — coming in Step 9"


if __name__ == "__main__":
    app.run(debug=True, port=5001)
