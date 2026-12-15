# Spec — Step 1: Database Setup

Replace the stub in `database/db.py` with a working SQLite data layer for Spendly.

---

## 1. Overview

Replace the comment-only stub in `database/db.py` with a working SQLite implementation.

This step lays the data layer foundation for the Spendly application. Every later feature (authentication, profile, expense tracking) depends on it being implemented correctly.

## 2. Depends on

Nothing. This is the first step.

## 3. Routes

- No new routes.
- Existing placeholder routes in `app.py` stay unchanged.

---

## 4. Database schema

### A. `users`

| Column          | Type      | Constraints                  |
| --------------- | --------- | ---------------------------- |
| `id`            | `INTEGER` | Primary key, autoincrement   |
| `name`          | `TEXT`    | Not null                     |
| `email`         | `TEXT`    | Unique, not null             |
| `password_hash` | `TEXT`    | Not null                     |
| `created_at`    | `TEXT`    | Default `datetime('now')`    |

### B. `expenses`

| Column        | Type      | Constraints                         |
| ------------- | --------- | ----------------------------------- |
| `id`          | `INTEGER` | Primary key, autoincrement          |
| `user_id`     | `INTEGER` | Foreign key → `users.id`, not null  |
| `amount`      | `REAL`    | Not null                            |
| `category`    | `TEXT`    | Not null                            |
| `date`        | `TEXT`    | Not null (`YYYY-MM-DD` format)      |
| `description` | `TEXT`    | Nullable                            |
| `created_at`  | `TEXT`    | Default `datetime('now')`           |

---

## 5. Functions to implement (`database/db.py`)

### A. `get_db()`

- Opens a connection to `spendly.db` (or `expense_tracker.db`) in the project root.
- Sets:
  - `row_factory = sqlite3.Row`
  - `PRAGMA foreign_keys = ON`
- Returns the connection.

### B. `init_db()`

- Creates both tables using `CREATE TABLE IF NOT EXISTS`.
- Is safe to call multiple times.
- Makes sure the schema is ready before the app is used.

### C. `seed_db()`

- Checks whether the `users` table already contains data.
  - If it does → return early (no duplication).
- Inserts one demo user:

  | Field    | Value                            |
  | -------- | -------------------------------- |
  | name     | `Demo User`                      |
  | email    | `demo@spendly.com`               |
  | password | `demo123` (hashed with Werkzeug) |

- Inserts **8** sample expenses that:
  - are all linked to the demo user
  - cover multiple categories, with **at least one expense per category**
  - have dates spread across the current month

---

## 6. Changes to `app.py`

- Import `get_db`, `init_db` and `seed_db` from `database.db`.
- Call `init_db()` and `seed_db()` inside `app.app_context()` on startup.
- Make sure the database is ready before any route is used.

## 7. Files to change

| File             | Change                        |
| ---------------- | ----------------------------- |
| `database/db.py` | Implement all three functions |
| `app.py`         | Add imports and startup calls |

## 8. Files to create

None.

## 9. Dependencies

No new pip packages. Use only:

- `sqlite3` (standard library)
- `werkzeug.security` (already installed)

---

## 10. Categories (fixed list)

Use **exactly** these values:

1. Food
2. Transport
3. Bills
4. Health
5. Entertainment
6. Shopping
7. Other

## 11. Rules for implementation

- No ORMs (no SQLAlchemy).
- Use parameterized queries (`?` placeholders) only. **Never** use string formatting in SQL.
- Enable `PRAGMA foreign_keys = ON` on **every** connection.
- Store `amount` as `REAL` (float), not `INTEGER`.
- Hash passwords with:

  ```python
  from werkzeug.security import generate_password_hash
  ```

- `seed_db()` must prevent duplicate inserts.
- Dates must follow the `YYYY-MM-DD` format consistently.

---

## 12. Expected behavior

- **`get_db()`** returns a working connection with:
  - dictionary-like row access
  - foreign key enforcement enabled
- **`init_db()`**:
  - creates tables safely
  - does not fail on repeated runs
- **`seed_db()`**:
  - inserts demo data only once
  - does not duplicate records on repeated runs
- **The database enforces**:
  - the unique email constraint
  - valid foreign key relationships

## 13. Error handling expectations

| Action                                    | Expected result                           |
| ----------------------------------------- | ----------------------------------------- |
| Inserting a duplicate email               | Fails with a `UNIQUE` constraint error    |
| Inserting an expense with a bad `user_id` | Fails with a foreign key constraint error |
| Running an invalid query                  | Raises a clear error for debugging        |

---

## 14. Definition of done

- [ ] Database file is created on app startup
- [ ] Both tables exist with the correct schema and constraints
- [ ] Demo user exists with a hashed password
- [ ] 8 sample expenses exist across categories
- [ ] No duplicate seed data on repeated runs
- [ ] App starts without errors
- [ ] Foreign key enforcement works
- [ ] All queries use parameterized SQL
