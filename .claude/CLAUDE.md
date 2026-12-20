# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

Spendly is a lightweight personal expense tracker built with Flask and SQLite. It is a step-by-step learning project and only partly built: the public pages, auth, the database and the profile page work, while adding, editing and deleting expenses are still stubs.

---

## Architecture

```
expense-tracker/
├── app.py              # All routes — single file, no blueprints
├── database/
│   ├── __init__.py
│   └── db.py           # SQLite helpers: get_db(), init_db(), seed_db(), get_user_by_email(), get_user_by_id(), get_recent_expenses(), get_category_totals(), create_user()
├── templates/
│   ├── base.html       # Shared layout (blocks: title, head, content) — all templates must extend this
│   └── *.html          # One template per page
├── static/
│   ├── css/
│   │   ├── style.css       # Global styles (loaded by base.html)
│   │   ├── landing.css     # Landing-page-only styles
│   │   ├── auth.css        # Login/register styles
│   │   ├── legal.css       # Terms/privacy styles
│   │   └── profile.css     # Profile page styles
│   └── js/
│       ├── main.js         # Global vanilla JS
│       └── landing.js      # Landing page JS (hero video modal)
├── requirements.txt
└── setup.md            # Full local setup guide
```

**Where things belong:**
- New routes → `app.py` only, no blueprints
- DB logic → `database/db.py` only, never inline in routes
- New pages → new `.html` file extending `base.html`
- Page-specific styles → a separate `.css` file in `static/css/` (added through the `head` block), not inline `<style>` tags. This matches recent commits.

---

## Code style

- Python: PEP 8, snake_case for all variables and functions
- Templates: Jinja2 with `url_for()` for every internal link — never hardcode URLs
- Route functions: one responsibility only — fetch data, render template, done
- DB queries: always use parameterized queries (`?` placeholders) — never f-strings in SQL
- Error handling: use `abort()` for HTTP errors, not bare `return "error string"`

---

## Tech constraints

- **Flask only** — no FastAPI, no Django, no other web frameworks
- **SQLite only** — no PostgreSQL, no SQLAlchemy ORM, no external DB
- **Vanilla JS only** — no React, no jQuery, no npm packages
- **No new pip packages** — work within `requirements.txt` as-is (Flask, Werkzeug, pytest, pytest-flask) unless explicitly told otherwise
- Python 3.10+ assumed — f-strings and `match` statements are fine

---

## Subagent Policy

- Always use a builtin explore subagent for codebase exploration before implementing any new feature
- Always use a subagent to verify test results after any implementation
- When asked to plan, delegate codebase research to a subagent before presenting the plan
- Always use a builtin plan subagent in plan mode

---

## Commands

Windows is the primary platform. Shell activation does not persist between tool calls and the global `python` has no Flask, so call the venv interpreter directly.

```bash
# First-time setup
python -m venv venv
venv/Scripts/pip install -r requirements.txt

# Run dev server (port 5001, debug mode with auto-reload)
venv/Scripts/python app.py

# Tests (tests/test_db.py, tests/test_register.py, tests/test_login.py, tests/test_profile.py)
venv/Scripts/python -m pytest
venv/Scripts/python -m pytest tests/test_db.py         # one file
venv/Scripts/python -m pytest -k "test_name"           # one test by name
venv/Scripts/python -m pytest -s                       # show output
```

In a normal activated shell, plain `python app.py` and `pytest` work too (`source venv/Scripts/activate` in Git Bash, `.\venv\Scripts\Activate.ps1` in PowerShell). There is no lint config.

---

## Implemented vs stub routes

| Route | Status |
|---|---|
| `GET /` | Implemented — renders `landing.html` |
| `GET, POST /register` | Implemented (Step 2) — validates, creates the user, flashes and redirects to `/login`; logged-in users are redirected to `/profile` |
| `GET, POST /login` | Implemented (Step 3) — checks the password, starts the session (`user_id`, `user_name`), flashes and redirects to `/profile`; logged-in users are redirected to `/profile` |
| `GET /terms` | Implemented — renders `terms.html` |
| `GET /privacy` | Implemented — renders `privacy.html` |
| `GET /logout` | Implemented (Step 3) — clears the session, flashes "You have been signed out." and redirects to `/` |
| `GET /profile` | Implemented (Steps 4 and 5) — renders `profile.html` with the signed-in user's account, all-time summary, 10 latest expenses and category breakdown from the database; logged-out users, and sessions whose account no longer exists, are flashed a message and redirected to `/login` |
| `GET /expenses/add` | Stub — Step 7 |
| `GET /expenses/<id>/edit` | Stub — Step 8 |
| `GET /expenses/<id>/delete` | Stub — Step 9 |

**Do not implement a stub route unless the active task explicitly targets that step.**

---

## Warnings and things to avoid

- **Never use raw string returns for stub routes** once a step is implemented — always render a template
- **Never hardcode URLs** in templates — always use `url_for()`
- **Never put DB logic in route functions** — it belongs in `database/db.py`
- **Never install new packages** mid-feature without flagging it — keep `requirements.txt` in sync
- **Never use JS frameworks** — the frontend is intentionally vanilla
- **Only the helpers listed above exist in `database/db.py`** — do not assume others (adding, editing or deleting expenses, etc.) exist until the step that implements them
- **Never import `app` at module level in tests** — importing it runs `init_db()`/`seed_db()` on whatever `DB_PATH` is set; monkeypatch `database.db.DB_PATH` to a temp file first (see `tests/test_register.py`)
- **FK enforcement is manual** — SQLite foreign keys are off by default; `get_db()` must run `PRAGMA foreign_keys = ON` on every connection
- **The navbar in `base.html` reads `session`** (`user_id` / `user_name`): the user's name (a link to `/profile`) and "Sign out" when logged in, "Sign in" / "Get started" otherwise
- **Flash messages are rendered once, in `base.html`** — don't add `get_flashed_messages()` loops to individual templates
- **Call `flash()` after `session.clear()`**, never before — flashes live in the session and would be wiped
- The app runs on **port 5001**, not the Flask default 5000 — don't change this
