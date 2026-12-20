# Spec 05: Backend Route for Profile Page

## Overview
Connect `/profile` to the database. Step 4 built the page's design with fixed
sample data, so every user currently sees the same email, join date and figures.
After this step, a signed-in user sees their own account details, spending
summary, recent transactions and category breakdown, read from the `users` and
`expenses` tables. Users with no expenses get a clear empty state. This is the
first step that reads expenses in the web app. It comes before adding, editing
and deleting expenses (Steps 7 to 9), whose results will show up on this page.

## Depends on
- Spec 01 (Database Setup): `get_db()`, the `users` and `expenses` tables,
  `CATEGORIES`, and the seeded demo user with 8 expenses.
- Spec 03 (Login and Logout): `session["user_id"]`, `_is_logged_in()` and the
  flash messages in `base.html`.
- Spec 04 (Profile Page Design): `profile.html`, `profile.css`, the `inr` and
  `display_date` filters, and the template variables `user`, `summary`,
  `transactions` and `categories`.

## Scope
- In scope:
  - Reading the signed-in user's account details and expenses from the database
  - New read-only query helpers in `database/db.py`
  - An empty state for users with no expenses
  - Signing out a user whose account no longer exists
  - Removing the sample data from `app.py` and the sample-data note from the page
  - Indian digit grouping in the `inr` filter
  - Updating the profile tests that expect sample data, and adding new tests
- Out of scope:
  - Adding, editing or deleting expenses (Steps 7 to 9), or links to those pages
  - Date filters, search, sorting controls, pagination, or a "view all" page
  - Budgets
  - Editing the profile, changing the password, or deleting the account
  - Redesigning the page, chart libraries, or any JavaScript
  - Schema changes
  - Changing the demo data that `seed_db()` inserts

## Functional requirements
- FR-1: `GET /profile` for a signed-in user returns 200 and shows data read from
  the database on that request. A changed expense shows after a page reload.
- FR-2: The page shows only data that belongs to `session["user_id"]`. The user id
  never comes from the URL, query string or form.
- FR-3: The user card shows the user's name, initials and email, and "Member
  since" with the date from `users.created_at`, for example "16 Dec 2026".
- FR-4: The summary covers all of the user's expenses, with no date limit. It
  shows total spent, number of transactions, and top category, which is the
  category with the highest total.
- FR-5: The recent transactions table shows the user's 10 latest expenses, newest
  date first. Expenses with the same date are ordered by highest `id` first. If the
  user has fewer than 10, all are shown.
- FR-6: The category breakdown covers all of the user's expenses, not only the 10
  in the table. It lists each category the user has spent in, with its total, its
  whole-number percentage of total spending and a proportional bar. Categories run
  from highest to lowest total, and ties are in alphabetical order.
- FR-7: For a user with no expenses, the summary shows ₹0.00, 0 transactions and
  "—" as the top category. The transactions and breakdown sections keep their
  headings, and each shows "No expenses yet." instead of a table or list.
- FR-8: If the session's user no longer exists in the database, the session is
  cleared and the response is a 302 to `url_for("login")`. The login page shows
  "Please sign in to view your profile." once.
- FR-9: Logged-out visitors are still redirected to `/login` with the same message,
  and no expense data is read for them.
- FR-10: The sample-data note is gone, and no sample email, date or figure is left
  in `app.py`.
- FR-11: The `inr` filter uses Indian digit grouping with two decimals:
  `₹1,850.50`, `₹1,00,000.00`, `₹1,23,45,678.90`. Amounts below one lakh look the
  same as before.

## Interfaces
- Routes:
  - `GET /profile`: show the signed-in user's profile. Logged-in users only. No
    input. Renders `profile.html` (200), or redirects to `/login` (302) with a
    flashed message if nobody is signed in or the account no longer exists.
  - All other routes: unchanged.
- New public functions in `database/db.py` (all read-only):
  - `get_user_by_id(user_id)`: returns the `id`, `name`, `email` and `created_at`
    of the user as a `sqlite3.Row`, or `None`. It does not return `password_hash`.
  - `get_recent_expenses(user_id, limit=10)`: returns the user's latest expenses
    (`id`, `date`, `description`, `category`, `amount`) in the order given in FR-5.
    Returns an empty list if there are none.
  - `get_category_totals(user_id)`: returns one row per category the user has spent
    in, with the category name, total amount and number of expenses, in the order
    given in FR-6. Returns an empty list if there are none.
- Data passed to `profile.html`: the same four variables as Step 4 (`user`,
  `summary`, `transactions`, `categories`). `transactions` and `categories` can now
  be empty, and the top category can be missing.

## Data changes
No data changes. Checked against `SCHEMA` in `database/db.py`: `users` has `name`,
`email` and `created_at`, and `expenses` has `user_id`, `amount`, `category`,
`date` and `description`. Two columns the page shows can be null:
`expenses.description` and `users.created_at`.

## UI changes
- Create: none.
- Modify:
  - `templates/profile.html`: remove the sample-data note, and add the empty states
    and the fallbacks for missing values. The layout stays the same.
  - `static/css/profile.css`: remove the unused `.profile-note` rules, and add a
    style for the "No expenses yet." text.

## Files to change
- `app.py`: make `/profile` use the new helpers, handle a missing account, build the
  summary from real data (including none), change the `inr` filter, and remove the
  sample constants, `_sample_transactions()` and the `SAMPLE_EXPENSES` import.
- `database/db.py`: add the three helpers. `SAMPLE_EXPENSES` stays, because
  `seed_db()` uses it.
- `templates/profile.html` and `static/css/profile.css`: as described under UI changes.
- `tests/test_profile.py`: replace the tests that rely on sample data, including
  `test_profile_makes_no_database_calls`, `test_renders_when_account_was_deleted`,
  `test_new_user_sees_own_name_and_sample_figures` and `test_sample_figures_agree`.
  Add the new cases.
- `tests/test_db.py`: add tests for the three helpers.
- `.claude/CLAUDE.md`: update the `/profile` row and the helper list, and correct the
  overview, which still says that auth and the database are stubs.

## Files to create
None. The new tests go in the existing `tests/test_profile.py` and `tests/test_db.py`.

## New dependencies
No new dependencies.

## Rules for implementation
- Flask and SQLite only. No ORM, no new pip packages, no JavaScript needed.
- The route stays in `app.py`. No blueprints.
- All SQL goes in `database/db.py`, never in `app.py`.
- Parameterized queries (`?` placeholders) only. Never build SQL with f-strings.
- Open every connection with `get_db()`, so foreign keys are on, and close it.
- Keep the route to one job: check access, fetch data, render the template.
- Every expense query filters by `user_id`.
- Use `url_for()` for every internal link and redirect.
- Call `flash()` after `session.clear()`, never before.
- Never add a `get_flashed_messages()` loop to `profile.html`.
- Page styles go in `static/css/profile.css`, never in inline `<style>` tags.
- Keep Jinja's automatic escaping on. Never use `|safe` on names, emails or
  descriptions.
- Amounts are in INR (`₹`), never dollars.
- PEP 8, snake_case. Keep the app on port 5001.
- Do not implement the `/expenses/...` stub routes.
- Tests must not touch the real `expense_tracker.db`. Never import `app` at module
  level. Monkeypatch `database.db.DB_PATH` to a temporary file first.
- Tests that check dates or row order insert their own expenses with fixed dates. The
  seeded dates depend on today's date, and on the 1st of a month they are all the same.

## Edge cases and error handling
| Situation | Expected behaviour |
| --- | --- |
| Logged-out visitor, or tampered session cookie | 302 to `/login`, with the sign-in message shown once |
| Account deleted while its session is active | Session cleared, then the same redirect and message. `/login` shows the form and does not redirect back to `/profile` |
| User with no expenses | 200 with the empty state from FR-7, and no division-by-zero or index error |
| User with exactly one expense | One row, and one category at 100% |
| User with more than 10 expenses | 10 rows, while the summary and breakdown count all of them |
| Several expenses on the same date | Highest `id` first |
| Two categories with the same total | Alphabetical order. The first one is the top category |
| All expenses have an amount of 0 | 200, total ₹0.00 and every category at 0% |
| Expense with a null or empty description | "—" in the Description column, never "None" |
| User with a null `created_at` | The "Member since" line is left out |
| Another user has expenses | None of them appear or affect any figure |
| Name or description contains HTML, such as `<script>` | Shown as plain text, never run |
| `/profile?user_id=2` | The parameter is ignored, and the signed-in user's own data is shown |
| `POST /profile` | 405 |

## Definition of done
- [ ] Adding an expense row to the test database changes the page on the next request (FR-1)
- [ ] With two users who both have expenses, each sees only their own rows, totals
      and categories, and `?user_id=` has no effect (FR-2)
- [ ] The demo user's page shows `demo@spendly.com` and the date from their
      `created_at`. A newly registered user sees their own email (FR-3)
- [ ] The demo user's page shows ₹8,194.25, 8 transactions and Bills as the top
      category (FR-4)
- [ ] With 12 expenses, the table has the 10 latest in the right order, including
      same-date rows, and the summary shows 12 transactions (FR-4, FR-5)
- [ ] The breakdown's totals, percentages, bars and order are correct, including a
      tie, and they count expenses outside the latest 10 (FR-6)
- [ ] A newly registered user gets 200 with ₹0.00, 0, "—" and "No expenses yet." in
      both sections (FR-7)
- [ ] After the account is deleted, `GET /profile` returns a 302 to `/login`, the
      session is empty and the message shows once (FR-8)
- [ ] Logged-out and tampered-cookie requests return a 302 to `/login` (FR-9)
- [ ] "Sample data" and `sample@example.com` are not on the page, and `app.py` has no
      `SAMPLE_` names (FR-10)
- [ ] `inr` gives `₹0.00`, `₹500.00`, `₹99,999.99`, `₹1,00,000.00` and
      `₹1,23,45,678.90` for those amounts (FR-11)
- [ ] Null descriptions, a null `created_at`, zero amounts and HTML in descriptions
      behave as in the table above
- [ ] The three helpers have tests for a user with data, without data, and an unknown id
- [ ] `get_user_by_id()` does not return `password_hash`
- [ ] No SQL in `app.py`, and no changes to `SCHEMA` or `requirements.txt`
- [ ] In the browser at 360px, 768px and 1280px wide, the page doesn't scroll sideways,
      for a user with expenses and one without
- [ ] The test run leaves the real `expense_tracker.db` unchanged
- [ ] `venv/Scripts/python -m pytest` passes, including the existing database, login and
      registration tests

## Open questions and assumptions
The all-time period, the 10-row limit, signing out a deleted account and Indian digit
grouping were confirmed with the user. These were not:

1. Assumed: the empty state is the text "No expenses yet." with no "Add expense" link,
   because that page is a stub until Step 7.
2. Assumed: "Member since" uses the stored date as it is. SQLite saves `created_at` in
   UTC, so someone who registers between midnight and 5:30 am IST sees the previous day.
3. Assumed: percentages are rounded one by one, as in Step 4, so they may not add up to
   exactly 100 (the demo data gives 101). A very small category can show 0%.
4. Assumed: the card reads the name from the database, while the navbar keeps reading it
   from the session. They match, because names can't be edited yet.
5. Assumed: stored amounts are not negative and categories come from `CATEGORIES`. Step 7
   should enforce both when it adds the expense form.
