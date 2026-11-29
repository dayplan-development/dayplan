# DayPlan

**Plan your day. Own your time.**

DayPlan is a server-rendered Flask application for managing personal daily tasks. It combines private demo accounts, task deadlines and priorities, practical filters, and live daily and weekly summaries in one small SQLite-backed project.

DayPlan is a Flask and SQLite task manager. Each signed-in user has a private task list with task creation, editing, completion, deletion, optional due dates and priorities, filters, and daily and weekly summaries. DayPlan uses `Asia/Kolkata` for calendar dates and counts overdue tasks separately from tasks due today.

## Demo accounts

After database initialization, sign in as `christiv`, `sanjay`, or `charu`. Each account starts with the demonstration password `12345678`. SQLite stores password hashes. The shared password is public, so use these accounts only for a local or access-restricted demo and keep real data out of them. Account creation is unavailable.

Before upgrading an existing installation, stop the app and back up the SQLite database. Run `init-db` against that same database. The upgrade preserves existing tasks and assigns them to `christiv`. Running the command again preserves task ownership and existing passwords.

DayPlan is an implemented academic demonstration application. The default branch is `main`. It is suitable for local setup and demonstration; a public production deployment has not been verified.

## Features

- Login and logout for three seeded demonstration accounts.
- Private, user-scoped task lists: one account cannot read or change another account's tasks.
- Create, view, edit, complete, and permanently delete tasks.
- Required titles, optional descriptions and due dates, and Low/Medium/High priorities.
- Due-today and derived overdue indicators using the `Asia/Kolkata` project timezone.
- Combined status and priority filters.
- Daily and Monday–Sunday weekly summaries calculated from the signed-in user's tasks.
- Responsive Jinja interface with a progressively enhanced calendar picker, confirmation dialog, profile menu, and accessible flash notifications.

## Technology stack

| Area | Technology |
|---|---|
| Runtime | Python 3.13 |
| Web application | Flask 3.1.3, Jinja templates |
| Data | SQLite |
| Front end | HTML, CSS, vanilla JavaScript |
| Timezone data | `tzdata` |
| Tests | pytest 9.2.0 |
| Continuous integration | GitHub Actions on Ubuntu with Python 3.13 |

## Demo accounts

Database initialization creates these accounts when they are missing:

| Username | Password |
|---|---|
| `christiv` | `12345678` |
| `sanjay` | `12345678` |
| `charu` | `12345678` |

These are **demonstration accounts**. The password is public, account creation is unavailable, and each account has its own private task list. Passwords are stored as Werkzeug password hashes, not plaintext. Never use these credentials or seed data for a public deployment.

## Prerequisites

- Git
- Python **3.13**
- Windows PowerShell (the commands below are PowerShell-first)

## Local installation and setup

### 1. Clone the default branch

```powershell
git clone https://github.com/dayplan-development/dayplan.git
cd dayplan
```

### 2. Create and activate a Python 3.13 virtual environment

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If `py -3.13` is unavailable, first list registered Python installations:

```powershell
py -0p
```

Then create the environment with the full path printed for Python 3.13, for example:

```powershell
& 'C:\Path\To\Python313\python.exe' -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

`SECRET_KEY` is required whenever Flask creates the application. Generate a private development key for the current PowerShell session:

```powershell
$env:SECRET_KEY = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

Do not commit this value. Set it again in each new terminal session, or configure it through your local environment-management approach.

The database defaults to `instance/dayplan.sqlite3`. To use a different local SQLite file, set `DATABASE_PATH` **before** initialization and use the same value when running the app:

```powershell
$env:DATABASE_PATH = Join-Path $PWD 'instance\dayplan-dev.sqlite3'
```

For local HTTP development, the session-cookie Secure flag defaults to `false`. A deployment served over HTTPS must set `DAYPLAN_SESSION_COOKIE_SECURE=true`.

### 4. Initialize or upgrade the database

```powershell
python -m flask --app app init-db
```

This command creates the configured SQLite directory and schema when needed, seeds missing demo accounts, and can be run repeatedly without resetting existing user password hashes or task records. If upgrading a legacy DayPlan database that predates user accounts, back it up first: initialization rebuilds the legacy `tasks` table inside a transaction and assigns retained legacy tasks to `christiv`.

### 5. Run the application

```powershell
python -m flask --app app run
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000). The public health response is available at [http://127.0.0.1:5000/health](http://127.0.0.1:5000/health).

`flask run` is a development server. Do not use `python app.py` or Flask's development server as a public production server.

## Run automated tests

With the virtual environment active and dependencies installed:

```powershell
python -m pytest -q
```

The test fixtures use temporary SQLite databases rather than the configured local database. The repository workflow at [`.github/workflows/python-tests.yml`](.github/workflows/python-tests.yml) installs `requirements.txt` and runs `python -m pytest -q` on Python 3.13. The presence of the workflow does not by itself prove a particular remote run succeeded.

## Project structure

```text
dayplan/
├── app.py                         # Flask application entry point
├── config.py                      # Environment-backed configuration
├── dayplan/
│   ├── __init__.py                # App factory, routes, sessions, CSRF checks
│   ├── database.py                # SQLite schema, migration, SQL, transactions
│   ├── models.py                  # Task and view data classes
│   ├── task_service.py            # Task orchestration and report access
│   ├── validators.py              # Form and filter validation
│   ├── date_service.py            # Asia/Kolkata date rules
│   └── analytics.py               # Daily and weekly calculations
├── templates/                     # Jinja pages
├── static/
│   ├── css/style.css              # Shared styling
│   ├── js/                        # Calendar, modal, menu, login, toast scripts
│   └── favicon.svg
├── tests/                         # pytest coverage
├── docs/                          # Project documentation
├── requirements.txt
└── .github/workflows/python-tests.yml
```

## Architecture overview

The browser submits ordinary HTML forms to a Flask application factory. Routes enforce authentication and CSRF checks, validate HTTP input, and call the service layer. The service layer applies task rules and delegates SQL and transactions to the database module. Jinja templates render server-provided data; JavaScript only enhances browser interactions and does not replace server-side validation or authorization.

## Database overview

One SQLite database contains `users` and `tasks`. Each task has a mandatory `user_id` foreign key, and every task lookup or mutation is scoped to the signed-in user's ID. Calendar dates are stored as `YYYY-MM-DD`; audit timestamps are UTC text values. See [the database schema](docs/DATABASE_SCHEMA.md) for the exact tables, constraints, initialization, and legacy migration behavior.

## Security and privacy notes

- Password verification uses Werkzeug password hashes.
- Flask sessions require a nonblank `SECRET_KEY`; session cookies are HttpOnly and SameSite=Lax. The Secure flag is configurable for HTTPS deployment.
- Login, logout, and every task-changing form require a per-session CSRF token.
- Routes scope tasks and reports to the authenticated user and return 404 for missing or non-owned task IDs.
- The application sends `Cache-Control: no-store` on non-static, non-health responses.

These measures support the local academic demonstration. They are not a complete public-production security program: login rate limiting, registration, password reset, account recovery, security monitoring, and an operational backup policy are not implemented.

## Deployment requirements and limitations

No Render or other hosted deployment is verified by this repository. Before exposing DayPlan publicly, provide all of the following:

- a production WSGI server with debug mode disabled;
- a strong private `SECRET_KEY` and HTTPS with `DAYPLAN_SESSION_COOKIE_SECURE=true`;
- a writable, persistent SQLite path whose behavior across restarts and redeploys has been tested, or an intentionally designed database replacement;
- restricted or replaced demo credentials, rate limiting, and a security review appropriate to the audience;
- backup, monitoring, and operational procedures.

Some platform filesystems are ephemeral. Do not assume a hosted SQLite file persists unless the selected host documents and the team verifies persistent storage.

## Scope and known limitations

DayPlan intentionally does not include public registration, password reset, social login, task sharing, reopening completed tasks, recurring tasks, notifications, email reminders, external calendar synchronization, full-text search, or historical report navigation. Its reports are live calculations, not stored historical snapshots.

## Documentation

- [Project specification](docs/PROJECT_SPECIFICATION.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Database schema](docs/DATABASE_SCHEMA.md)
- [API contract](docs/API_CONTRACT.md)
- [Team workflow](docs/TEAM_WORKFLOW.md)

---

DayPlan is designed to keep the daily planning workflow understandable: sign in, manage only your own tasks, and review the work that is due or complete.
| Path | Purpose |
|---|---|
| `app.py`, `config.py` | Flask entry point and configuration. |
| `dayplan/` | App factory, routes, task services, validation, SQLite access, date handling, and summary calculations. |
| `templates/` | Jinja templates for the dashboard, edit form, and summaries. |
| `static/css/` | Application styles. |
| `static/js/` | Calendar, flash dismissal, delete confirmation, and password visibility. |
| `tests/` | Backend and Flask route tests. |
| `docs/` | Project requirements, architecture, database schema, API contract, and team workflow. |
| `.github/workflows/` | GitHub Actions test workflow. |

## Deployment configuration

The commands above are for local development. For a hosted deployment, use a production WSGI server with debug mode off, configure a separate `SECRET_KEY` through the host's secret settings, set `DATABASE_PATH` to a writable persistent location, and run `init-db` against that path before serving requests. Set `DAYPLAN_SESSION_COOKIE_SECURE=true` on HTTPS deployments. Session cookies are HttpOnly and SameSite=Lax and expire after eight hours. Task-changing forms, login, and logout require a CSRF token.

Restrict access at the hosting layer for a remote demo. A public production launch requires replacing the known demo credentials, implementing login rate limiting, and verifying persistent storage and HTTPS. Render is optional and has not been verified.
