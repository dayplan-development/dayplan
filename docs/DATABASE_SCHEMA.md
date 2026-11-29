# DayPlan database schema

This document describes the SQLite schema implemented in `dayplan/database.py`. It is the source of truth for the database used by the final application, alongside the implementation itself.

## 1. Overview

DayPlan stores users and their private tasks in one SQLite database file. The default file is `instance/dayplan.sqlite3`; `DATABASE_PATH` can select a different path. Each connection enables SQLite foreign-key enforcement before use.

The application creates the schema through:

```powershell
python -m flask --app app init-db
```

Because Flask creates the application for this command, a nonblank `SECRET_KEY` must already be configured. Initialization creates parent directories for the configured database path when necessary.

```mermaid
erDiagram
    USERS ||--o{ TASKS : owns
    USERS {
        INTEGER id PK
        TEXT username UK
        TEXT password_hash
    }
    TASKS {
        INTEGER id PK
        INTEGER user_id FK
        TEXT title
        TEXT description
        TEXT due_date
        TEXT priority
        TEXT status
        TEXT completed_on
        TEXT created_at
        TEXT updated_at
    }
```

## 2. `users` table

| Column | SQLite type | Required / constraint | Meaning |
|---|---|---|---|
| `id` | `INTEGER` | Primary key | Stable user identifier used for ownership checks. |
| `username` | `TEXT` | `NOT NULL`, `UNIQUE` | Login name. |
| `password_hash` | `TEXT` | `NOT NULL` | Werkzeug-generated password hash used by server-side verification. |

Actual table definition:

```sql
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
```

Initialization seeds missing usernames `christiv`, `sanjay`, and `charu` with hashes of the documented demonstration password. It does not insert duplicate users or replace an existing user's password hash when initialization runs again.

## 3. `tasks` table

| Column | SQLite type | Required / default | Meaning |
|---|---|---|---|
| `id` | `INTEGER` | Primary key, `AUTOINCREMENT` | Stable task identifier. |
| `user_id` | `INTEGER` | `NOT NULL`, references `users(id)` | Mandatory task owner. |
| `title` | `TEXT` | `NOT NULL` | Required task title. SQL checks trimmed length from 1 to 100. |
| `description` | `TEXT` | Optional, default `NULL` | Optional task details. SQL permits `NULL` or length up to 500. The application normalizes blank input to `NULL`. |
| `due_date` | `TEXT` | Optional, default `NULL` | Due calendar date in `YYYY-MM-DD` shape. |
| `priority` | `TEXT` | `NOT NULL`, default `Medium` | One of `Low`, `Medium`, or `High`. |
| `status` | `TEXT` | `NOT NULL`, default `Pending` | One of `Pending` or `Completed`. |
| `completed_on` | `TEXT` | Optional, default `NULL` | Local calendar date set when the task is completed. |
| `created_at` | `TEXT` | `NOT NULL`, UTC default | Creation timestamp. |
| `updated_at` | `TEXT` | `NOT NULL`, UTC default | Timestamp of the last actual persisted change. |

Actual table definition:

```sql
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
    description TEXT DEFAULT NULL
        CHECK (description IS NULL OR length(description) BETWEEN 1 AND 500),
    due_date TEXT DEFAULT NULL
        CHECK (due_date IS NULL OR due_date GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    priority TEXT NOT NULL DEFAULT 'Medium'
        CHECK (priority IN ('Low', 'Medium', 'High')),
    status TEXT NOT NULL DEFAULT 'Pending'
        CHECK (status IN ('Pending', 'Completed')),
    completed_on TEXT DEFAULT NULL
        CHECK (completed_on IS NULL OR completed_on GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (
        (status = 'Pending' AND completed_on IS NULL)
        OR (status = 'Completed' AND completed_on IS NOT NULL)
    )
);
```

The implemented secondary index is:

```sql
CREATE INDEX IF NOT EXISTS tasks_by_user ON tasks (user_id, id);
```

There are no documented triggers, summary tables, reminder tables, or `ON DELETE` cascade clause in the implemented schema.

## 4. Relationship and ownership behavior

One user can own zero or more tasks; every task must reference one existing user. SQLite foreign keys are enabled on application connections. The application includes `user_id` in every task lookup, list, update, completion, and delete query, so an authenticated account cannot access another account's task by changing an ID in the URL or form.

The browser never supplies the authoritative owner. Flask derives it from the authenticated session and passes it to the service/database layers.

## 5. Date and timestamp conventions

- `due_date` and `completed_on` hold ISO calendar dates as text: `YYYY-MM-DD`.
- The SQL checks validate the shape only. Python validation additionally rejects impossible dates such as `2026-02-30` and requires the canonical ISO representation.
- The project timezone for deriving “today” and completion dates is `Asia/Kolkata`.
- `created_at` and `updated_at` are UTC text timestamps in `YYYY-MM-DDTHH:MM:SSZ` form, with second precision.
- The table declares SQLite `strftime` defaults for inserts that omit timestamps. Application inserts explicitly bind one UTC value to both timestamps. Actual edits and first completion operations bind a new UTC update timestamp; no-op edits and repeated completion do not change it.

Overdue is not stored. It is derived when reading a task: a task is overdue only when its status is Pending, it has a due date, and that date is before the current `Asia/Kolkata` date. Completed and undated tasks are never overdue.

## 6. Initialization, migration, and repeatability

`initialize_database(database_path)` performs setup in one transaction and closes its own setup connection in a `finally` block.

1. It creates the `users` table if needed.
2. It inserts only missing demonstration users.
3. It creates the current `tasks` table if no table exists or the existing table already contains `user_id`.
4. For a legacy task table without `user_id`, it renames the table, creates the current schema, copies every legacy task with the existing `id`, task fields, and timestamp values, assigns `christiv` as owner, removes the legacy table, and restores the recorded task sequence when present.
5. It ensures `tasks_by_user` exists.

Repeated initialization does not reset task rows or existing password hashes. The legacy migration is intended for the older single-user schema; it preserves legacy tasks rather than deleting or recreating the database file. Back up an existing database before any upgrade.

## 7. Connection and transaction behavior

- `get_connection()` creates a SQLite connection, enables foreign keys, and configures `sqlite3.Row` row access.
- Flask lazily caches one connection in the request/application context and closes it at teardown.
- Database writes use `BEGIN IMMEDIATE`. A successful operation commits; an exception rolls back the active transaction.
- Task insertion, update, completion, and deletion are owner-scoped. The service layer validates fields before writes and translates absent owned rows into its missing-task behavior.
- SQLite constraints complement, but do not replace, Python validation and HTTP error handling.

## 8. CRUD effects

| Operation | Persisted effect |
|---|---|
| Create | Inserts an owned Pending task with `completed_on = NULL`. The application supplies validated values and initial UTC timestamps. |
| Read/list | Reads only rows for the supplied owner ID, ordered by task ID. |
| Update | Changes editable values only. It retains owner, ID, status, completion date, and creation timestamp. Identical normalized values cause no write. |
| Complete | Changes an owned Pending row to Completed, stores the supplied project-local completion date, and updates `updated_at`. A repeated completion leaves stored values unchanged. |
| Delete | Permanently removes only the owned row. There is no soft-delete column. |

## 9. Example rows

The following values are illustrative only; they are not seeded tasks.

| users.id | users.username | tasks.id | tasks.user_id | title | due_date | priority | status | completed_on |
|---:|---|---:|---:|---|---|---|---|---|
| 1 | christiv | 7 | 1 | Submit worksheet | 2026-11-20 | High | Pending | `NULL` |
| 2 | sanjay | 8 | 2 | Review notes | 2026-11-21 | Medium | Completed | 2026-11-21 |

For a project-local date of `2026-11-21`, task 7 is overdue. Task 8 is not overdue because it is Completed; it can contribute both to the daily due total and to completed-today when its due date and completion date match that local day.

## 10. Operational notes

- The default database path is suitable for local development. A host must provide a writable persistent location before SQLite can be relied on across restarts or redeploys.
- The schema has no stored summary totals. Daily and weekly reports are derived from the authenticated user's current tasks.
- The schema does not store a calculated overdue status. This avoids stale state as the project-local date changes.
- Do not manually edit password hashes or task ownership in a running deployment. Use a backup before testing an upgrade against an existing database.
