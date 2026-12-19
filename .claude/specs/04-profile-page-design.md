# Spec 04: Profile Page Design

## Overview
Replace the `/profile` placeholder with a real, designed page for signed-in
users. The page shows who the user is, a summary of their spending, their recent
transactions and a breakdown by category. This step is about the design: apart
from the user's name, which comes from the session, everything on the page is
fixed sample data in INR. It settles the layout and the template variables, so a
later step can swap in real database queries without redesigning the page. It is
also the first page that requires login.

## Depends on
- Spec 03 (Login and Logout): the session keys `user_id` and `user_name`,
  `_is_logged_in()` in `app.py`, the session-aware navbar and the shared flash
  block in `base.html`.
- Spec 01 (Database Setup): only for the category names in `CATEGORIES`. No
  queries are made.
- Existing design tokens (colours, fonts, radii) in `static/css/style.css`.

## Scope
- In scope:
  - `GET /profile` rendering a new `profile.html` for logged-in users
  - Redirecting logged-out visitors to `/login` with a message
  - Four page sections: user card, summary stats, recent transactions, category
    breakdown
  - Fixed sample data for those sections, labelled as sample data on the page
  - Responsive styles in a new `profile.css`
  - Making the user's name in the navbar a link to `/profile`
  - Tests for access, content, escaping and the navbar link
- Out of scope:
  - Any database query, new `database/db.py` helper or schema change
  - Real values for email, member-since date, totals or transactions
  - Editing the profile, changing the password, uploading a picture, deleting
    the account
  - Adding, editing or deleting expenses (Steps 7 to 9), or links to those pages
  - Filters, search, sorting, pagination, date ranges
  - Chart libraries and any JavaScript
  - Changing where login redirects to (it stays `/`)
  - Returning users to `/profile` after they sign in (no `next` parameter)

## Functional requirements
- FR-1: `GET /profile` for a logged-in user returns 200 and renders
  `profile.html`, which extends `base.html`.
- FR-2: `GET /profile` for a logged-out visitor returns a 302 to
  `url_for("login")`. The login page then shows "Please sign in to view your
  profile." once. No profile content is sent.
- FR-3: The user card shows the name from `session["user_name"]`, an avatar with
  the user's initials, and a sample email address and member-since date.
- FR-4: Initials are the uppercase first letters of the first and last words of
  the name ("Demo User" gives "DU"). A one-word name gives one letter.
- FR-5: The summary section shows three stats: total spent, number of
  transactions, and top category.
- FR-6: The recent transactions section is a table with the columns Date,
  Description, Category and Amount, newest first. It has one row per sample
  transaction, and the amounts are right-aligned.
- FR-7: The category breakdown lists each category in the sample data with its
  total, its percentage of total spending as a whole number, and a proportional
  bar, ordered from highest to lowest.
- FR-8: The sample figures agree with each other. Total spent equals the sum of
  the transactions and the sum of the category totals, the transaction count
  equals the number of rows, and the top category is the first one in the
  breakdown.
- FR-9: All amounts are shown as `₹` with a thousands separator and two decimals,
  for example `₹8,194.25`. No `$` or `USD` appears on the page.
- FR-10: The page shows a short visible note that the figures are sample data.
- FR-11: When logged in, the user's name in the navbar links to
  `url_for("profile")` on every page, and stays visible on narrow screens.
- FR-12: The layout works from 360px wide upwards. Sections stack in one column
  on narrow screens. The page itself never scrolls sideways; only the
  transactions table may scroll inside its own container.

### Sample data
The same eight expenses as the seeded demo data, so the page looks realistic:

| Category | Description | Amount |
| --- | --- | --- |
| Food | Monthly groceries | ₹1,850.50 |
| Transport | Metro card recharge | ₹500.00 |
| Bills | Electricity bill | ₹2,340.00 |
| Health | Pharmacy - cough syrup and vitamins | ₹385.75 |
| Food | Lunch at a South Indian restaurant | ₹420.00 |
| Entertainment | Movie tickets for two | ₹649.00 |
| Shopping | Cotton kurta | ₹1,299.00 |
| Other | Birthday gift for a friend | ₹750.00 |

Totals: ₹8,194.25 over 8 transactions. Top category: Bills (₹2,340.00), just
ahead of Food (₹2,270.50). Dates are fixed and different from each other.

## Interfaces
- Routes:
  - `GET /profile`: show the profile page. Logged-in users only. No input.
    Renders `profile.html` (200), or redirects to `/login` (302) with a flashed
    message if logged out.
- Data passed to `profile.html`. This is what a later step must supply from the
  database:
  - the user: name, initials, email, member-since date
  - the summary: total spent, transaction count, top category
  - the transactions: date, description, category, amount
  - the categories: name, total, percentage
- `POST /login` and all other routes: unchanged.
- Public functions in `database/db.py`: no changes.

## Data changes
No data changes. The existing `users` (`name`, `email`, `created_at`) and
`expenses` (`amount`, `category`, `date`, `description`) tables already hold
everything this page will need when it is connected later. I checked this against
`SCHEMA` in `database/db.py`.

## UI changes
- Create:
  - `templates/profile.html`: the profile page, with the four sections and the
    sample-data note.
  - `static/css/profile.css`: styles for this page only, loaded through the
    `head` block.
- Modify:
  - `templates/base.html`: the `.nav-user` element becomes a link to the profile.
  - `static/css/style.css`: adjust `.nav-user` for being a link. The existing
    600px rule hides every navbar link except `.nav-cta`, so it must leave
    `.nav-user` visible.

## Files to change
- `app.py`: replace the `/profile` stub, move it out of the placeholder section,
  and add the sample data and the sign-in message as constants.
- `templates/base.html`: as described under UI changes.
- `static/css/style.css`: as described under UI changes.
- `.claude/CLAUDE.md`: mark `/profile` as implemented with sample data, add
  `profile.css` to the architecture tree and `tests/test_profile.py` to the test
  list, and note that the navbar name links to the profile.

## Files to create
- `templates/profile.html`
- `static/css/profile.css`
- `tests/test_profile.py`

## New dependencies
No new dependencies.

## Rules for implementation
- Flask only, vanilla JS only (none is needed for this step), no new pip packages.
- The route stays in `app.py`. No blueprints.
- No SQL and no database calls in the route.
- Keep the route function to one job: check access, pass the data, render.
- `profile.html` extends `base.html`. Never add a `get_flashed_messages()` loop to it.
- Use `url_for()` for every internal link and redirect. Never hardcode URLs.
- Page styles go in `static/css/profile.css`, never in inline `<style>` tags.
- No raw string return from `/profile` any more.
- PEP 8, snake_case.
- Keep the app on port 5001.
- Do not implement the `/expenses/...` stub routes.
- Amounts are in INR (`₹`), never dollars.
- Use the existing colour, font and radius variables from `style.css`. The
  `frontend-design` skill says to follow existing tokens over its own defaults.
- Keep Jinja's automatic escaping on for the user's name. Never use `|safe` on it.
- Tests must not touch the real `expense_tracker.db`. Never import `app` at module
  level. Monkeypatch `database.db.DB_PATH` to a temporary file first, as
  `tests/test_login.py` does.

## Edge cases and error handling
| Situation | Expected behaviour |
| --- | --- |
| Logged-out visitor opens `/profile` | 302 to `/login`, with "Please sign in to view your profile." shown once |
| Visitor opens `/profile` after signing out | Same as logged out |
| Session cookie tampered with | Flask rejects it, so the user is treated as logged out |
| Name contains HTML, such as `<script>` | Shown as plain text in the card and navbar, never run |
| One-word name | Avatar shows one letter |
| Name with three or more words, or extra spaces between words | Initials come from the first and last words only |
| Very long name or description | Wraps or is shortened; the layout doesn't break or scroll sideways |
| Any user signs in, not only the demo user | Own name in the card, the same sample figures, and the sample-data note |
| `POST /profile` | 405 (Flask's default, because only GET is registered) |
| The account was deleted while its session is still active | The page still renders, because no database lookup is made in this step |

## Definition of done
- [ ] Logged in, `GET /profile` returns 200 with the profile page and no
      "coming in Step 4" text (FR-1)
- [ ] Logged out, `GET /profile` returns a 302 to `/login`. The login page shows
      the sign-in message once, and it is gone after a refresh (FR-2)
- [ ] The page shows the logged-in user's name and initials, for the demo user
      and for a newly registered user (FR-3)
- [ ] Initials are correct for names of one, two and three words (FR-4)
- [ ] The page shows ₹8,194.25, 8 transactions and Bills as the top category (FR-5)
- [ ] The table has 8 rows, newest first, with all four columns (FR-6)
- [ ] The breakdown lists all 7 categories from highest to lowest, each with a
      total, a percentage and a bar (FR-7)
- [ ] A test adds up the sample data and confirms that the totals, count and top
      category agree (FR-8)
- [ ] The page contains `₹` amounts in the required format, and no `$` or `USD` (FR-9)
- [ ] The sample-data note is visible on the page (FR-10)
- [ ] Logged in, the navbar name links to `/profile`. Logged out, the navbar has
      no profile link (FR-11)
- [ ] In the browser at 360px, 768px and 1280px wide, the page doesn't scroll
      sideways, and the navbar name is visible at all three widths (FR-11, FR-12)
- [ ] A user named `<script>alert(1)</script>` appears as escaped text
- [ ] `POST /profile` returns 405
- [ ] `profile.html` has no hardcoded internal URLs and no `<style>` tag
- [ ] No SQL in `app.py`, and no changes to `database/db.py` or `requirements.txt`
- [ ] Tests use a temporary DB, and the test run leaves `expense_tracker.db` untouched
- [ ] `venv/Scripts/python -m pytest` passes, including the existing `test_db.py`,
      `test_register.py` and `test_login.py`

## Open questions and assumptions
1. Assumed: this step is design only, based on the feature name. Real data from
   the database comes in a later step.
2. Assumed: the name comes from the session, so the card matches the navbar. The
   email and member-since date are sample values, because the session doesn't hold
   them and reading them would need a new database helper.
3. Assumed: the page says that its figures are sample data, so that newly
   registered users don't mistake them for their own. Remove the note when real
   data is connected.
4. Assumed: login still redirects to `/`. Spec 03 left open changing this to
   `/profile`. That makes more sense once the page shows real data, and it would
   change existing login tests.
5. Assumed: the navbar name is the way to reach the profile, with no separate
   "Profile" link.
6. Resolved during implementation: the page uses a few Lucide icons as inline SVGs
   in `profile.html`. The `frontend-design` skill loads them from a CDN, but
   CLAUDE.md rules out npm packages, so no script or CDN is added.
7. Assumed: the page has these four sections, and the exact wording of headings
   and messages can be adjusted during implementation.
