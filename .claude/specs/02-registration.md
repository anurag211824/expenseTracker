# Spec 02: Registration

## Overview
Turn the display-only `/register` page into working account creation. A visitor
fills in name, email and password; the app validates the input, stores the user
with a hashed password in the `users` table, and redirects to the login page with
a success message. This is the first step that writes user data through the web
app. It builds on the SQLite data layer from Step 1 and prepares for login and
logout handling (Step 3), which will make use of the accounts created here.

## Depends on
- Spec 01 (Database Setup): `get_db()`, the `users` table (`email` is
  `UNIQUE NOT NULL`), `DB_PATH`, and `init_db()`/`seed_db()` running on app startup.
- Existing `templates/register.html`, `templates/login.html` and `static/css/auth.css`.

## Scope
- In scope:
  - Handling `POST /register`: server-side validation, user creation, redirect
  - Database helpers in `database/db.py` to look up a user by email and create a user
  - Showing validation errors on the register page while keeping the name and email the user typed
  - A one-time success message on `/login` after registering
  - Tests for the route and the new DB helpers
- Out of scope:
  - Login form handling, sessions, "remember me", logout (Step 3)
  - Making the navbar reflect login state
  - Email verification, password reset, CAPTCHA, rate limiting
  - CSRF protection (no new packages allowed; to be revisited separately)
  - Password complexity rules beyond minimum length

## Functional requirements
- FR-1: `GET /register` continues to render `register.html` with an empty form.
- FR-2: `POST /register` accepts form fields `name`, `email` and `password`.
- FR-3: `name` is trimmed of surrounding whitespace and must not be empty.
- FR-4: `email` is trimmed and lowercased before validation and storage. It must
  not be empty and must look like an email address (contains one `@` with
  non-empty text on both sides and a `.` in the domain part).
- FR-5: `password` must be at least 8 characters. It is not trimmed. No other
  complexity rules apply.
- FR-6: If the email already belongs to a user (compared case-insensitively),
  registration fails with an error saying that email is already registered.
- FR-7: On any validation failure, the server re-renders `register.html` with a
  single error message, the submitted `name` and `email` pre-filled, the password
  field empty, and no row inserted.
- FR-8: On success, the server inserts one row into `users` with the trimmed name,
  the normalized email and a Werkzeug `generate_password_hash` hash. The plain
  password is never stored or logged.
- FR-9: On success, the response is a redirect (302) to `url_for("login")`. The
  login page then shows a one-time success message (e.g. "Account created —
  please sign in.") that disappears on the next page load.
- FR-10: If the database rejects the insert because of the `UNIQUE` email
  constraint (a race between the check and the insert), the user sees the same
  "already registered" error as FR-6, not a server error.

## Interfaces
- Routes:
  - `GET /register`: show the registration form. Public. No input. Renders `register.html`.
  - `POST /register`: create an account. Public. Form fields `name`, `email`, `password`.
    On success, 302 redirect to `/login` plus a flashed success message. On a
    validation error, 200 and `register.html` with `error`, `name` and `email`.
  - `GET /login`: unchanged behaviour, but now also displays flashed messages.
- Public functions in `database/db.py`:
  - `get_user_by_email(email)`: returns the matching `users` row (`sqlite3.Row`) or `None`.
  - `create_user(name, email, password)`: hashes the password, inserts the user
    and returns the new user's `id`. Raises `sqlite3.IntegrityError` on a duplicate email.

## Data changes
No data changes. The existing `users` table (`id`, `name`, `email UNIQUE NOT NULL`,
`password_hash`, `created_at DEFAULT datetime('now')`) already supports registration.

## UI changes
- Create: none.
- Modify:
  - `templates/register.html`: replace the hardcoded `action="/register"` with
    `url_for('register')`. Pre-fill `name` and `email` from template variables when
    present. Add `minlength="8"` to the password input as a client-side hint (the
    server stays the source of truth).
  - `templates/login.html`: render flashed success messages above the form.
  - `static/css/auth.css`: add a success-message style (e.g. `.auth-success`)
    alongside the existing `.auth-error`.

## Files to change
- `app.py`: accept GET and POST on `/register`, handle validation, call the DB
  helpers, flash and redirect. Set `app.secret_key` so `flash()` works.
- `database/db.py`: add `get_user_by_email()` and `create_user()`.
- `templates/register.html`: as described under UI changes.
- `templates/login.html`: as described under UI changes.
- `static/css/auth.css`: add the success style.
- `tests/test_db.py`: tests for the new DB helpers.
- `.claude/CLAUDE.md`: update the routes table to mark `/register` as GET + POST implemented.

## Files to create
- `tests/test_register.py`: route tests for `GET` and `POST /register` and the
  success message on `/login`.

## New dependencies
No new dependencies. Flask's `flash`/`redirect`/`url_for` and `werkzeug.security`
are already available.

## Rules for implementation
- Flask only, SQLite only (no ORM), vanilla JS only (none is needed for this step).
- No new pip packages. Keep `requirements.txt` unchanged.
- All routes stay in `app.py` (no blueprints).
- All SQL lives in `database/db.py`, never in route functions.
- Parameterized queries (`?` placeholders) only. No f-strings or string formatting in SQL.
- Every DB connection comes from `get_db()` (which turns on `PRAGMA foreign_keys`)
  and is closed after use.
- Hash passwords with `werkzeug.security.generate_password_hash`. Never store or
  log plain passwords.
- Use `url_for()` for every internal link and form action. Never hardcode URLs.
- Keep page-specific styles in `static/css/auth.css`, not in inline `<style>` tags.
- Use `abort()` for HTTP errors rather than returning raw error strings.
  Validation errors re-render the template instead.
- Templates extend `base.html`.
- PEP 8, snake_case.
- Keep the app on port 5001.
- Do not implement the other stub routes (`/logout`, `/profile`, `/expenses/...`).
- Tests must not touch the real `expense_tracker.db`. Importing `app` runs
  `init_db()`/`seed_db()` at import time, so route tests must monkeypatch
  `database.db.DB_PATH` to a temporary file before `app` is imported or used.

## Edge cases and error handling
| Situation | Expected behaviour |
| --- | --- |
| Name is empty or only whitespace | Re-render with "Please enter your name."; email kept; no insert |
| Email is empty | Re-render with an email-required error; name kept; no insert |
| Email has no `@` or no `.` in the domain | Re-render with an invalid-email error; fields kept; no insert |
| Email has surrounding spaces or uppercase letters | Normalized (trimmed and lowercased) before checking and storing |
| Email already registered (any case, e.g. `Demo@Spendly.com`) | Re-render with an "already registered" error; no insert |
| Duplicate email slips past the check (race) and hits the `UNIQUE` constraint | `IntegrityError` caught; same "already registered" error; no 500 |
| Password shorter than 8 characters | Re-render with "Password must be at least 8 characters."; no insert |
| Password exactly 8 characters | Accepted |
| Password with leading or trailing spaces | Kept as typed (not trimmed) |
| A form field is missing from the POST entirely | Treated as empty; matching error shown; no 400 or 500 |
| Several fields are invalid at once | One error message shown (the first failing check in name → email → password order) |
| Success message on `/login` | Shown once, gone after a refresh |

## Definition of done
- [ ] `GET /register` returns 200 and renders the form (FR-1)
- [ ] A valid `POST /register` creates exactly one `users` row with a trimmed
      name, a lowercased email and a password hash for which
      `check_password_hash(hash, password)` is true (FR-2, FR-3, FR-4, FR-8)
- [ ] A valid `POST /register` returns a 302 to `/login`; following it shows the
      success message, and a second `GET /login` doesn't (FR-9)
- [ ] An empty or whitespace name is rejected with no row inserted (FR-3)
- [ ] Empty and malformed emails are rejected with no row inserted (FR-4)
- [ ] A 7-character password is rejected; an 8-character one is accepted (FR-5)
- [ ] Registering an existing email, including in different letter case, is
      rejected with the "already registered" error (FR-6)
- [ ] Error responses return 200, show the error and keep the submitted name and
      email in the inputs; the password input is empty (FR-7)
- [ ] An `IntegrityError` raised by `create_user` gives the "already registered"
      error, not a 500 (FR-10)
- [ ] A POST missing a field doesn't return a 500
- [ ] `get_user_by_email` returns the row for an existing email and `None` otherwise
- [ ] `create_user` returns the new id and raises `IntegrityError` on a duplicate email
- [ ] `register.html` has no hardcoded form action (uses `url_for`)
- [ ] No SQL in `app.py`; every query in `database/db.py` uses `?` placeholders
- [ ] Tests use a temporary DB; `expense_tracker.db` is untouched by the test run
- [ ] `venv/Scripts/python -m pytest` passes, including the existing `tests/test_db.py`
- [ ] The app starts with `venv/Scripts/python app.py` on port 5001, and manual
      registration in the browser works end to end

## Open questions and assumptions
1. Assumed: the success message is delivered with Flask `flash()`, which needs
   `app.secret_key`. Assumed: it is read from a `SECRET_KEY` environment variable,
   with a development-only fallback value in `app.py`. Step 3 sessions will reuse it.
2. Assumed: email validity is a simple structural check (FR-4), not full RFC
   validation, since no new packages are allowed.
3. Assumed: emails are stored lowercased. Existing rows (e.g. `demo@spendly.com`
   and seeded users) are already lowercase, so no migration is needed.
4. Assumed: only one error message is shown at a time, matching the single
   `{{ error }}` block already in `register.html`.
5. Assumed: no maximum lengths are enforced for name, email or password in this step.
6. Assumed: CSRF protection is deferred, because adding Flask-WTF would break the
   no-new-packages rule.
