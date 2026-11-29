# DayPlan

**Plan your day. Own your time.**

DayPlan is a server-rendered Flask task-management application. Local development uses SQLite; production can use PostgreSQL through `DATABASE_URL`. It helps users organize their daily work through personal task lists, deadlines, priorities, practical filters, and daily and weekly summaries.

Designed as an academic software project, DayPlan combines a clean, responsive interface with secure account-scoped task management and straightforward local deployment.

---

## Features

- **User authentication:** Login and logout using three seeded demonstration accounts.
- **Private task management:** Each user can access and manage only their own tasks.
- **Task operations:** Create, view, edit, complete, and permanently delete tasks.
- **Task priorities:** Organize work using Low, Medium, and High priorities.
- **Due dates:** Set optional deadlines and identify tasks due today or overdue.
- **Smart filtering:** Combine task-status and priority filters.
- **Daily summaries:** Review tasks due today and their completion status.
- **Weekly summaries:** View Monday–Sunday task summaries.
- **Timezone support:** Calendar calculations follow `Asia/Kolkata`.
- **Responsive interface:** A server-rendered Jinja interface enhanced with vanilla JavaScript.
- **Interactive components:** Calendar date picker, confirmation dialog, profile menu, and accessible flash notifications.

## Technology stack

| Area | Technology |
|---|---|
| Programming language | Python 3.13 |
| Backend framework | Flask 3.1.3 |
| Template engine | Jinja |
| Database | SQLite locally; PostgreSQL through `DATABASE_URL` in production |
| Frontend | HTML5, CSS3, JavaScript |
| Timezone support | tzdata |
| Testing | pytest 9.2.0 |
| Version control | Git and GitHub |
| Continuous integration | GitHub Actions |

## Demo accounts

Database initialization creates the following accounts when they are missing:

| Username | Password |
|---|---|
| `christiv` | `12345678` |
| `sanjay` | `12345678` |
| `charu` | `12345678` |

**Important security notice:**

These credentials are intended exclusively for local academic demonstrations. The password is publicly documented, and account registration is not available. Passwords are stored as Werkzeug password hashes rather than plaintext.

Each account has its own private task list. Never use these demonstration credentials or seed accounts in a public production deployment.

---

## Prerequisites

Before running DayPlan, ensure you have:

- Git installed.
- Python 3.13 installed.
- Windows PowerShell (the instructions below use PowerShell).
- An internet connection for installing Python dependencies.

## Installation and setup

Follow these steps to run DayPlan locally.

### 1. Clone the repository

```powershell
git clone https://github.com/dayplan-development/dayplan.git
cd dayplan
```

The default branch is `main`.

### 2. Create a virtual environment

Create a Python 3.13 virtual environment:

```powershell
py -3.13 -m venv .venv
```

Activate it:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install the required dependencies:

```powershell
python -m pip install -r requirements.txt
```

If `py -3.13` is unavailable, list your installed Python versions:

```powershell
py -0p
```

You can then create the environment using the full path to your Python 3.13 executable:

```powershell
& 'C:\Path\To\Python313\python.exe' -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3. Configure environment variables

DayPlan requires a private Flask `SECRET_KEY`.

Generate a development key for your current PowerShell session:

```powershell
$env:SECRET_KEY = & .\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

Do not commit this value to GitHub. Generate or configure a private key whenever you start a new terminal session.

**Database configuration**

By default, DayPlan stores its local SQLite database at:

```text
instance/dayplan.sqlite3
```

To use a different database location, configure `DATABASE_PATH` before database initialization:

```powershell
$env:DATABASE_PATH = Join-Path $PWD 'instance\dayplan-dev.sqlite3'
```

Use the same database path when running the application.

**PostgreSQL production configuration**

Set `DATABASE_URL` to a Neon PostgreSQL connection URL. When it is set, it takes precedence over `DATABASE_PATH`:

```text
DATABASE_URL=postgresql://…
```

Do not place a real connection string in source control. PostgreSQL initialization deliberately does **not** seed the public demonstration accounts. Initialize the production schema, then provision the first user interactively without placing a password in a command, shell history, or configuration file:

```powershell
python -m flask --app app init-db
python -m flask --app app create-user
```

`create-user` prompts for a username and a confirmed password; it will not replace an existing user. Choose a strong production password. If an existing PostgreSQL `tasks` table lacks `user_id`, initialization stops and rolls back rather than guessing task ownership. Use an explicit, reviewed data migration for that situation.

For local HTTP development, the session-cookie Secure flag defaults to `false`. For an HTTPS deployment, configure:

```text
DAYPLAN_SESSION_COOKIE_SECURE=true
```

### 4. Initialize the database

Run:

```powershell
python -m flask --app app init-db
```

For a local SQLite database, this command:

- Creates the configured SQLite directory and database schema when needed.
- Seeds missing demonstration accounts.
- Preserves existing account password hashes and task records when initialization is repeated.
- Supports upgrading legacy databases that predate user accounts.

**Important:** If upgrading an existing legacy SQLite database, back it up before initialization. The legacy migration rebuilds the `tasks` table within a transaction and assigns retained legacy tasks to `christiv`. PostgreSQL initialization never makes that ownership assumption and stops if a legacy table needs a reviewed migration.

### 5. Run the application

Start the Flask development server:

```powershell
python -m flask --app app run
```

Open DayPlan in your browser:

**Application:** http://127.0.0.1:5000/

**Health endpoint:** http://127.0.0.1:5000/health

You can now sign in using any of the demonstration accounts.

---

## Running automated tests

DayPlan includes automated tests for application functionality and backend behavior.

With the virtual environment activated and dependencies installed, run:

```powershell
python -m pytest -q
```

The test fixtures use temporary SQLite databases instead of modifying your configured local database.

GitHub Actions is configured to install the project dependencies and execute the test suite using Python 3.13 on Ubuntu.

Workflow configuration:

[.github/workflows/python-tests.yml](.github/workflows/python-tests.yml)

---

## Project structure

The repository follows a modular Flask application structure:

```text
dayplan/
│
├── app.py
├── config.py
│
├── dayplan/
│   ├── __init__.py
│   ├── database.py
│   ├── models.py
│   ├── task_service.py
│   ├── validators.py
│   ├── date_service.py
│   └── analytics.py
│
├── templates/
│
├── static/
│   ├── css/
│   │   └── style.css
│   ├── js/
│   └── favicon.svg
│
├── tests/
│
├── docs/
│
├── instance/
│
├── .github/
│   └── workflows/
│       └── python-tests.yml
│
├── requirements.txt
└── README.md
```

### Key modules

| Module | Responsibility |
|---|---|
| `app.py` | Flask application entry point |
| `config.py` | Environment-backed application configuration |
| `dayplan/__init__.py` | Application factory, routes, sessions, and CSRF checks |
| `dayplan/database.py` | SQLite/PostgreSQL connections, schema initialization, migrations, queries, and transactions |
| `dayplan/models.py` | Task and view data classes |
| `dayplan/task_service.py` | Task operations and report access |
| `dayplan/validators.py` | Form and filter validation |
| `dayplan/date_service.py` | Asia/Kolkata date handling |
| `dayplan/analytics.py` | Daily and weekly summary calculations |
| `templates/` | Server-rendered Jinja templates |
| `static/` | CSS, JavaScript, and frontend assets |
| `tests/` | Automated application and route tests |
| `docs/` | Technical and project documentation |

---

## Architecture overview

DayPlan follows a modular, server-rendered Flask architecture.

The browser submits standard HTML forms to the Flask application. Routes handle authentication, CSRF verification, input validation, and request processing.

The service layer handles task-related operations and business rules, while the database module manages SQL queries, schema initialization, safe migrations, and transactions for SQLite or PostgreSQL.

Jinja templates render application data on the server. Vanilla JavaScript enhances browser interactions without replacing server-side validation or authorization.

### Application flow

```text
User / Browser
      |
      v
HTML Forms + JavaScript
      |
      v
Flask Application
      |
      v
Authentication + CSRF + Validation
      |
      v
Task Service Layer
      |
      v
SQLite Database
      |
      v
Jinja Templates
      |
      v
Rendered Response
```

## Database overview

DayPlan uses SQLite for local development and can use PostgreSQL through `DATABASE_URL` for production hosting.

The database contains two primary tables:

- `users` — stores user account information and password hashes.
- `tasks` — stores tasks associated with individual users.

Every task has a mandatory `user_id` foreign key. Task retrieval and modification operations are scoped to the authenticated user's ID.

Calendar dates are stored in `YYYY-MM-DD` format, while audit timestamps use UTC text values.

For detailed information about tables, relationships, constraints, and migrations, refer to the [Database Schema](docs/DATABASE_SCHEMA.md).

---

## Security and privacy

Security measures implemented in DayPlan include:

- Password verification using Werkzeug password hashes.
- Flask sessions requiring a nonblank `SECRET_KEY`.
- HttpOnly and SameSite=Lax session cookies.
- Configurable Secure cookie support for HTTPS deployments.
- Per-session CSRF protection for login, logout, and task-changing forms.
- User-scoped task and report access.
- HTTP 404 responses for missing or non-owned task IDs.
- `Cache-Control: no-store` on non-static and non-health responses.

These measures support the intended local academic demonstration.

**Production security limitations:**

DayPlan does not currently implement login rate limiting, public registration, password reset, account recovery, security monitoring, or a complete operational backup policy. A separate security review is necessary before public deployment.

---

## Deployment requirements and limitations

DayPlan is configured for local development and academic demonstration. No Render or other hosted deployment has been verified by this repository.

Before exposing the application publicly, the following requirements must be addressed:

1. Use a production WSGI server with Flask debug mode disabled.
2. Configure a strong, private `SECRET_KEY` through the hosting platform's secret-management settings.
3. Enable HTTPS and set `DAYPLAN_SESSION_COOKIE_SECURE=true`.
4. Configure a Neon PostgreSQL `DATABASE_URL` for production. Keep SQLite only on storage whose persistence has been verified.
5. Verify that database records survive application restarts and redeployments.
6. Replace or restrict the publicly documented demonstration credentials.
7. Implement login rate limiting and perform an appropriate security review.
8. Establish database backup, monitoring, and operational procedures.

Some hosting platforms use ephemeral filesystems. A hosted SQLite database must not be assumed to persist unless the selected platform supports persistent storage and the configuration has been verified. The included `render.yaml` pins Python 3.13.18, uses Gunicorn and `/health`, and deliberately contains no secrets. Set `DATABASE_URL`, `SECRET_KEY`, and `DAYPLAN_SESSION_COOKIE_SECURE=true` in Render's secret environment settings. After the first deploy, use Render Shell to run `python -m flask --app app init-db`, followed by `python -m flask --app app create-user`. This deliberate manual provisioning step works on plans where Render does not support pre-deploy commands.

---

## Scope and known limitations

DayPlan intentionally focuses on essential personal task management.

The current implementation does not include:

- Public user registration.
- Password reset or account recovery.
- Social login.
- Task sharing between users.
- Reopening completed tasks.
- Recurring tasks.
- Notifications or email reminders.
- External calendar synchronization.
- Full-text search.
- Historical report navigation.

Daily and weekly reports are calculated from current task data rather than stored as historical snapshots.

---

## Project documentation

Additional technical documentation is available in the `docs/` directory:

| Document | Description |
|---|---|
| [Project Specification](docs/PROJECT_SPECIFICATION.md) | Project requirements, scope, and functionality |
| [Architecture](docs/ARCHITECTURE.md) | Application architecture and component responsibilities |
| [Database Schema](docs/DATABASE_SCHEMA.md) | Database tables, relationships, and migration details |
| [API Contract](docs/API_CONTRACT.md) | Application routes and request/response behavior |
| [Team Workflow](docs/TEAM_WORKFLOW.md) | Development workflow and collaboration guidelines |

---

## Project information

**Project:** DayPlan  
**Repository:** [dayplan-development/dayplan](https://github.com/dayplan-development/dayplan)  
**Default branch:** `main`  
**Application type:** Flask-based task management application  
**Database:** SQLite  
**Primary timezone:** Asia/Kolkata  
**Project purpose:** Academic software development project

---

<p align="center">

**DayPlan — Plan your day. Own your time.**

*Built to make everyday planning simpler, clearer, and more organized.*

</p>
