# Spec 03: Login and Logout

## Overview
Make sign-in and sign-out work. A registered user submits their email and
password on `/login`. The app checks the password against the stored hash,
starts a Flask session and redirects to the landing page with a welcome
message. `/logout` ends the session. The navbar shows whether the user is signed
in. This step uses the accounts created in Step 2 (Registration) and adds the
session that later steps need: Step 4 (Profile) and the expense CRUD steps will
rely on a logged-in user.

## Depends on
- Spec 01 (Database Setup): `get_db()`, the `users` table, and the seeded demo
  user (`demo@spendly.com` / `demo123`).
- Spec 02 (Registration): `get_user_by_email()`, Werkzeug password hashes in
  `users.password_hash`, `app.secret_key`, and the flash message shown on `/login`.
- Existing `templates/login.html`, `templates/base.html` and `static/css/auth.css`.

## Scope
- In scope:
  - Handling `POST /login`: checking the credentials, starting a session, redirecting
  - Implementing `GET /logout`: clearing the session and redirecting
  - Sending already-logged-in users away from `/login` and `/register`
  - Making the navbar in `base.html` show the login state
  - Showing flashed messages on every page (they are needed on `/` now)
  - Tests for login, logout, the redirects and the navbar
- Out of scope:
  - "Remember me" or persistent sessions. The session cookie lasts until the browser closes.
  - Protecting other routes with a login-required check (Step 4 and later)
  - Implementing `/profile` or any expense route
  - Password reset, account lockout, rate limiting, CAPTCHA
  - CSRF protection (no new packages allowed)
  - Changing how registration works

## Functional requirements
- FR-1: `GET /login` renders `login.html` with an empty form when no user is logged in.
- FR-2: `POST /login` accepts the form fields `email` and `password`. The email is
  trimmed and lowercased before the lookup. The password is used exactly as typed.
- FR-3: If either field is empty, `login.html` is re-rendered with the error
  "Please enter your email and password." and no session is started.
- FR-4: If no user has that email, or the password does not match the stored hash
  (`check_password_hash`), `login.html` is re-rendered with the same generic error
  "Invalid email or password." and no session is started. The response must not
  say which of the two was wrong.
- FR-5: On a failed login, the submitted email is kept in the email input and the
  password input is left empty.
- FR-6: On a successful login, the session is cleared and then holds the user's
  `user_id` and `user_name`. The response is a 302 redirect to `url_for("landing")`,
  and the landing page shows a one-time message: "Welcome back, <name>!"
- FR-7: Login does not enforce the registration password rules. For example, the
  seeded demo user (`demo123`, 7 characters) can log in.
- FR-8: `GET /logout` clears the session, flashes "You have been signed out." and
  redirects (302) to `url_for("landing")`. If no one was logged in, it just
  redirects to `/`, with no message and no error.
- FR-9: A logged-in user who requests `GET` or `POST /login` or `/register` is
  redirected (302) to `url_for("landing")`. The form is not shown or processed.
- FR-10: When logged in, the navbar shows the user's name and a "Sign out" link to
  `url_for("logout")`, instead of "Sign in" and "Get started". When logged out, the
  navbar stays as it is now.
- FR-11: Flashed messages are shown on every page that extends `base.html` and
  disappear after they are shown once. They are not shown twice on `/login`.

## Interfaces
- Routes:
  - `GET /login`: show the sign-in form. Public, and redirects to `/` if already
    logged in. No input. Renders `login.html`.
  - `POST /login`: sign in. Public, and redirects to `/` if already logged in.
    Form fields `email` and `password`. On success, a 302 to `/`, a session with
    `user_id` and `user_name`, and a flashed welcome message. On failure, a 200
    and `login.html` with `error` and `email`.
  - `GET /logout`: sign out. Works for anyone. No input. A 302 to `/`, the session
    cleared, and a flashed message if a user was logged in.
  - `GET, POST /register`: behaviour unchanged, except that logged-in users are
    redirected to `/`.
- Session keys (Flask signed-cookie session): `user_id` (int) and `user_name` (str).
- Public functions in `database/db.py`: no new ones. `get_user_by_email()` is enough.

## Data changes
No data changes. `users.email` (UNIQUE) and `users.password_hash` already
support credential lookup. I checked this against `SCHEMA` in `database/db.py`.

## UI changes
- Create: none.
- Modify:
  - `templates/base.html`: render the navbar from the session state (FR-10), and
    add one shared flash-message block above `{% block content %}` (FR-11).
  - `templates/login.html`: remove its own flash block (now in `base.html`), and
    pre-fill the email input from an `email` template variable when present.
  - `static/css/style.css`: global styles for flash messages (success and info)
    and for the user's name in the navbar, because flashes now show on pages that
    don't load `auth.css`.

## Files to change
- `app.py`: handle `POST /login`, implement `/logout`, add the logged-in
  redirects to `/login` and `/register`, and add the login messages as constants
  (like the registration messages).
- `templates/base.html`: as described under UI changes.
- `templates/login.html`: as described under UI changes.
- `static/css/style.css`: as described under UI changes.
- `.claude/CLAUDE.md`: in the routes table, mark `/login` as GET + POST
  implemented and `/logout` as implemented, and update the note that says the
  navbar is static.

## Files to create
- `tests/test_login.py`: route tests for login success and failure, logout, the
  logged-in redirects, the navbar state and the one-time flash messages.

## New dependencies
No new dependencies. Flask's `session` and `werkzeug.security.check_password_hash`
are already available.

## Rules for implementation
- Flask only, SQLite only (no ORM), vanilla JS only (none is needed for this step).
- No new pip packages. Keep `requirements.txt` unchanged.
- All routes stay in `app.py` (no blueprints).
- No SQL in route functions. Use `get_user_by_email()` from `database/db.py`.
  If any new query is needed, it goes in `database/db.py` with `?` placeholders.
- Verify passwords with `werkzeug.security.check_password_hash`. Never log or
  store plain passwords, and never put them in the session.
- Use `url_for()` for every internal link, form action and redirect. Never hardcode URLs.
- Page styles go in `.css` files in `static/css/`, never in inline `<style>` tags.
- Use `abort()` for HTTP errors. Validation errors re-render the template instead.
- Templates extend `base.html`.
- PEP 8, snake_case. Keep route functions focused on one job.
- Keep the app on port 5001.
- Do not implement `/profile`, `/expenses/add`, `/expenses/<id>/edit` or
  `/expenses/<id>/delete`.
- Replace the raw string return in `/logout` with real behaviour (CLAUDE.md:
  no raw string returns once a step is implemented).
- Tests must not touch the real `expense_tracker.db`. Never import `app` at module
  level. Monkeypatch `database.db.DB_PATH` to a temporary file first, as
  `tests/test_register.py` does.

## Edge cases and error handling
| Situation | Expected behaviour |
| --- | --- |
| Email or password empty, or a field missing from the POST | Re-render with "Please enter your email and password."; no session; no 400 or 500 |
| Email not registered | Re-render with "Invalid email or password."; email kept |
| Wrong password for an existing email | Same generic error as an unknown email; email kept |
| Email typed with uppercase letters or surrounding spaces | Normalized before lookup; login succeeds if the password is right |
| Password with leading or trailing spaces | Used exactly as typed (it must match what was registered) |
| Seeded demo user with a 7-character password | Login succeeds (no length rule at login) |
| Logged-in user opens `/login` or `/register` (GET or POST) | 302 to `/`; form not shown or processed |
| `/logout` when not logged in | 302 to `/`; no message; no error |
| Logging in while a different user's session exists | Can't happen through the form (FR-9 redirects first). The session is still cleared before the new user's ids are set. |
| Session cookie tampered with | Flask rejects the bad signature, so the user is treated as logged out |
| Welcome or sign-out message | Shown once on `/`, gone after a refresh |
| Registration success message on `/login` | Still shown exactly once (now from the shared block in `base.html`) |

## Definition of done
- [ ] `GET /login` returns 200 with the form when logged out (FR-1)
- [ ] Logging in as `demo@spendly.com` / `demo123` returns a 302 to `/`, and the
      session then holds that user's `user_id` and `user_name` (FR-2, FR-6, FR-7)
- [ ] Logging in with `  DEMO@Spendly.com ` (uppercase letters and spaces) works (FR-2)
- [ ] After login, following the redirect shows "Welcome back, Demo User!", and a
      second `GET /` doesn't (FR-6, FR-11)
- [ ] Empty email, empty password and a missing field each give a 200 with
      "Please enter your email and password." and no `user_id` in the session (FR-3)
- [ ] An unknown email and a wrong password give the same "Invalid email or
      password." response and no `user_id` in the session (FR-4)
- [ ] Failed-login responses keep the submitted email in the input, and the
      password input has no value (FR-5)
- [ ] After login, `GET /logout` returns a 302 to `/`, removes `user_id` and
      `user_name` from the session, and `/` then shows "You have been signed out." (FR-8)
- [ ] `GET /logout` while logged out returns a 302 to `/` with no message (FR-8)
- [ ] While logged in, `GET /login`, `POST /login`, `GET /register` and
      `POST /register` each return a 302 to `/`, and the POST creates no user (FR-9)
- [ ] While logged in, the page HTML contains the user's name and a link to
      `/logout`, and does not contain the "Get started" link. While logged out, it
      contains "Sign in" and "Get started" (FR-10)
- [ ] The registration success message still appears exactly once on `/login` (FR-11)
- [ ] `login.html` and `base.html` contain no hardcoded internal URLs
- [ ] `/logout` no longer returns the placeholder string
- [ ] No SQL in `app.py`
- [ ] Tests use a temporary DB, and the test run leaves `expense_tracker.db` untouched
- [ ] `venv/Scripts/python -m pytest` passes, including the existing
      `tests/test_db.py` and `tests/test_register.py`
- [ ] The app starts with `venv/Scripts/python app.py` on port 5001, and signing
      in, seeing the navbar change and signing out work in the browser

## Open questions and assumptions
1. Assumed (you confirmed it): a successful login redirects to `/`, because
   `/profile` is still a Step 4 stub. Step 4 may change this to `/profile`.
2. Assumed (you confirmed it): the navbar shows the user's name and a "Sign out"
   link when logged in.
3. Assumed (you confirmed it): logged-in users are redirected from `/login` and
   `/register` to `/`.
4. Assumed (you confirmed it): no "remember me". The session cookie lasts until
   the browser closes.
5. Assumed: logout stays `GET /logout`, as the existing route table in CLAUDE.md
   lists it, not a POST form. Without CSRF protection, anyone could link a user to
   `/logout`. That is accepted for this learning project.
6. Assumed: the user's name is stored in the session (`user_name`) when they log
   in, so the navbar doesn't need a database lookup on every page. If the name
   changes later, the session keeps the old one until the next login.
7. Assumed: the exact message text ("Invalid email or password.", "Please enter
   your email and password.", "Welcome back, <name>!", "You have been signed out.")
   can be adjusted during implementation if needed.
8. Assumed: flash messages move from `login.html` into a shared block in
   `base.html`, styled globally in `style.css`, so they appear on `/` too.
