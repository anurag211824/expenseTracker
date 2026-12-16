import os
import sqlite3

from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

from database.db import create_user, get_db, get_user_by_email, init_db, seed_db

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
# Routes                                                            #
# ------------------------------------------------------------------ #

@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if _is_logged_in():
        return redirect(url_for("landing"))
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
        return redirect(url_for("landing"))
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
    return redirect(url_for("landing"))


@app.route("/logout")
def logout():
    was_logged_in = _is_logged_in()
    session.clear()
    if was_logged_in:
        flash(LOGOUT_MESSAGE, "info")  # after clear(), which would erase it
    return redirect(url_for("landing"))


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #

@app.route("/profile")
def profile():
    return "Profile page — coming in Step 4"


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
