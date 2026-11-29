# DayPlan project specification

**Daily Task and Reminder Manager**  
**Tagline:** Plan your day. Own your time.

## 1. Purpose and implementation status

DayPlan is a Flask and SQLite application for recording personal tasks, identifying current deadlines, and reviewing daily and weekly progress. The final implemented version supports authenticated demonstration users and private task ownership in addition to task management, filtering, and reports.

The product is an academic, local-demonstration application. It is not represented as a verified public production deployment.

## 2. Scope

### Implemented functionality

- Three seeded demonstration accounts with login and POST-based logout.
- Session-protected private task lists.
- Create, list, edit, complete, and permanently delete tasks.
- Optional due dates, Low/Medium/High priorities, and derived due-today and overdue states.
- Combined status and priority dashboard filters.
- Daily and Monday–Sunday weekly summaries for the authenticated user's tasks.
- Server-rendered Jinja pages, responsive browser enhancements, CSRF checks, server-side validation, SQLite persistence, and pytest coverage.

### Explicit exclusions

- Public account registration, password reset, social login, profile editing, and account recovery.
- Task sharing, roles, administrators, team workspaces, cloud synchronization, and external calendar integration.
- Reopening completed tasks, recurring tasks, historical report navigation, and stored report snapshots.
- Email, browser, or background reminder delivery; push notifications; and background scheduling.
- Full-text search, native mobile applications, and SPA frameworks.

## 3. Users, authentication, and privacy

Database initialization seeds exactly these demonstration usernames when they do not already exist: `christiv`, `sanjay`, and `charu`. Their demonstration password is `12345678`.

- The login form authenticates on the server using Werkzeug password-hash verification.
- Password hashes, not plaintext passwords, are stored in the database.
- Login failure uses the generic message **“Incorrect username or password. Please try again.”** and preserves the entered username without identifying whether the account exists.
- A successful login creates a permanent Flask session containing the authenticated user's server-selected identity. Logout is a CSRF-protected POST request that clears the session.
- Dashboard, task, and summary routes require authentication. Unauthenticated access redirects to the login route.
- Each task belongs to one user. The server derives the owner from the session, not from submitted form data. Reads, edits, completion, deletion, filters, and reports are owner-scoped. A missing or non-owned task ID is handled as 404.
- Public registration is unavailable. The interface may explain that account creation is not available and direct visitors to the demo accounts.

The seed credentials are deliberately public for demonstration and must not be used for a public deployment.

## 4. Task model and lifecycle

| Field | Requirement |
|---|---|
| ID | System-assigned, stable integer identifier. |
| Owner | System-assigned authenticated user; never accepted from the browser. |
| Title | Required plain text, trimmed to 1–100 characters. Null characters are rejected. |
| Description | Optional plain text, trimmed to at most 500 characters. Blank text becomes absent; null characters are rejected. |
| Due date | Optional ISO calendar date in `YYYY-MM-DD` form. It must be a real date; past dates are allowed. |
| Priority | `Low`, `Medium`, or `High`. A create request that omits priority defaults to `Medium`; an edit requires a valid priority. |
| Status | `Pending` or `Completed`, controlled by server-side task actions. |
| Completion date | Empty for Pending tasks. The project-local date is recorded once when a task is first completed. |
| Timestamps | Creation and update timestamps are stored as UTC text values. |

### Lifecycle rules

1. A valid create action produces a Pending task with no completion date.
2. Editing changes only title, description, due date, and priority. It preserves identity, owner, status, and completion date.
3. A normalized edit with no actual value changes is a no-op and does not change `updated_at`.
4. Completing a Pending task sets it to Completed and records the configured local date. Repeating completion leaves `completed_on` and `updated_at` unchanged.
5. Completed tasks may be edited but cannot be reopened in this version.
6. Delete permanently removes an owned task after the browser's confirmation flow. The server still validates ownership and does not trust the confirmation UI.

## 5. Date, time, and status rules

- The project timezone is **`Asia/Kolkata`**. Each request resolves one local calendar date for its date-based logic.
- `due_date` and `completed_on` are date-only values in `YYYY-MM-DD`; they do not carry a time or offset.
- `created_at` and `updated_at` are UTC timestamps in `YYYY-MM-DDTHH:MM:SSZ` form.
- A task is **overdue** only when it is Pending, has a due date, and that date is before the current project-local date.
- A task is **due today** when it is Pending and its due date equals the current project-local date.
- Completed tasks are never overdue. A completed task due today remains part of the daily due total but is not part of the actionable due-today list.
- The reporting week begins Monday and ends Sunday, inclusive, including weeks that cross a month or year boundary.

## 6. Filters and reports

### Dashboard filters

The dashboard supports these values:

| Filter | Values |
|---|---|
| Status | `All`, `Pending`, `Completed`, `Overdue` |
| Priority | `All`, `Low`, `Medium`, `High` |

When both are selected, a task must match both. `Pending` includes overdue tasks; `Overdue` is the derived status defined above. Invalid, blank, or repeated query values produce a 400 response and do not access the database on the invalid-filter path. Filters are preserved across valid task-action redirects and form re-renders.

### Daily summary

For the authenticated user's tasks and local date **D**, DayPlan reports:

- `due_total`: all tasks whose due date is D;
- `due_pending` and `due_completed`: the two status subsets of that due total;
- `overdue`: all Pending tasks with a due date before D; and
- `completed_today`: all tasks whose completion date is D, regardless of their due date.

### Weekly summary

For the authenticated user's current Monday–Sunday week, DayPlan reports the total, Pending, and Completed tasks with due dates inside that inclusive range, plus the overdue subset among those weekly due tasks. Undated tasks and tasks due outside the week are excluded from weekly due-date counts.

`completion_rate = completed tasks due in the week / all tasks due in the week × 100`.

If no tasks are due in the week, the rate is absent and the interface displays **“No tasks due.”** If tasks are due but none are Completed, it displays `0.0%`. Dashboard filters do not alter either report; they are navigation state only.

## 7. Validation, HTTP behavior, and error handling

- Server-side validation applies to every create and edit submission. It rejects missing or overlong text, null characters, invalid priorities, repeated form fields, malformed dates, and impossible dates.
- Invalid create or edit data returns HTTP 400 with field-specific errors and preserved entered values, including malformed typed dates.
- Valid state-changing actions use POST and redirect with HTTP 303 after success. Successful and informational outcomes are surfaced through flash messages.
- Login, logout, creation, editing, completion, and deletion POST requests require a per-session CSRF token. Missing, duplicate, or incorrect tokens return HTTP 400.
- Missing, invalid, or non-owned task IDs return HTTP 404. Unexpected failures reach the generic HTTP 500 response without exposing storage details.
- SQL uses bound parameters. Database transactions commit successful writes and roll back failures.

## 8. Technical constraints

- Python 3.13, Flask, SQLite, Jinja templates, HTML/CSS, vanilla JavaScript, pytest, and `tzdata` are the implemented stack.
- Flask uses an application factory. HTTP behavior stays in routes; validation, task rules, dates, analytics, and SQL live in their corresponding modules.
- The Flask `SECRET_KEY` must be supplied as a nonblank environment value or explicit application configuration. `DATABASE_PATH` may be configured; otherwise the app uses `instance/dayplan.sqlite3`.
- The application is server-rendered. JavaScript enhances the calendar picker, delete confirmation, profile menu, password visibility, and notices, but core form input and authorization remain server-side.
- The application uses SQLite and is intended for a local demonstration unless hosting supplies a verified persistent writable database location.

## 9. Acceptance criteria

| ID | Acceptance criterion |
|---|---|
| AC-01 | Each seeded demo account can log in with the documented demonstration password; invalid credentials receive the same generic failure message. |
| AC-02 | An unauthenticated visitor is redirected from dashboard, task, and summary routes to login. Logout is POST-only and CSRF-protected. |
| AC-03 | A valid task is created for the signed-in user only; a submitted `user_id` cannot assign it to another account. |
| AC-04 | Create and edit enforce title, description, priority, and real-date rules; invalid submissions save nothing and preserve entered form values. |
| AC-05 | A user can read, edit, complete, and delete only their own tasks. Direct use of another user's ID returns 404. |
| AC-06 | Completing a task records one local completion date; a repeated completion changes neither completion date nor update timestamp. |
| AC-07 | Only Pending tasks with past due dates are overdue. Pending tasks due today are not overdue; Completed and undated tasks are never overdue. |
| AC-08 | Status and priority filters work independently and together and survive task-action redirects. |
| AC-09 | Daily and weekly values follow the definitions in Section 6, are owner-scoped, and do not change when dashboard filters change. |
| AC-10 | Initialization is repeatable: it creates missing schema/demo users without resetting existing user password hashes or task data, and migrates legacy tasks to `christiv` without dropping their records. |

## 10. Non-goals and deployment limitations

The application does not claim public-production readiness. In particular, it has no registration or recovery workflows, login rate limiting, operational monitoring, backup policy, or verified hosted persistent storage. A public deployment requires HTTPS, a production WSGI server with debug disabled, a strong private secret, Secure cookies, persistent storage, restricted demo access or replacement accounts, and a security review appropriate to the deployment.
