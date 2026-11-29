from __future__ import annotations

from contextlib import contextmanager
from datetime import date, datetime, timezone
from importlib import import_module
from pathlib import Path
import sqlite3

from werkzeug.security import generate_password_hash

from .models import MutationResult, Task


USERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
"""
DEMO_USERS = ("christiv", "sanjay", "charu")
# Hash of the intentionally public local demonstration password. Keeping the
# verifier rather than plaintext in source prevents accidental password logging.
DEMO_PASSWORD_HASH = (
    "scrypt:32768:8:1$phbnddeRDmLeIz6R$"
    "a0c86da655f917f2a12f8390f29a93913ef6f9e08a8d08c43e5e3efa40b27ff"
    "571605dca839d7282f6ac00376bf499c12a04b2c6d3514019157dc907adabd991"
)

LEGACY_TASK_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL CHECK (length(trim(title)) BETWEEN 1 AND 100),
    description TEXT DEFAULT NULL CHECK (description IS NULL OR length(description) BETWEEN 1 AND 500),
    due_date TEXT DEFAULT NULL
        CHECK (due_date IS NULL OR due_date GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK (priority IN ('Low', 'Medium', 'High')),
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Completed')),
    completed_on TEXT DEFAULT NULL
        CHECK (completed_on IS NULL OR completed_on GLOB
            '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK ((status = 'Pending' AND completed_on IS NULL) OR (status = 'Completed' AND completed_on IS NOT NULL))
);
"""
SCHEMA = LEGACY_TASK_SCHEMA.replace(
    "    id INTEGER PRIMARY KEY AUTOINCREMENT,",
    "    id INTEGER PRIMARY KEY AUTOINCREMENT,\n"
    "    user_id INTEGER NOT NULL REFERENCES users(id),",
)

POSTGRES_USERS_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id BIGSERIAL PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);
"""
POSTGRES_SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL REFERENCES users(id),
    title TEXT NOT NULL CHECK (char_length(btrim(title)) BETWEEN 1 AND 100),
    description TEXT DEFAULT NULL CHECK (description IS NULL OR char_length(description) BETWEEN 1 AND 500),
    due_date DATE DEFAULT NULL,
    priority TEXT NOT NULL DEFAULT 'Medium' CHECK (priority IN ('Low', 'Medium', 'High')),
    status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending', 'Completed')),
    completed_on DATE DEFAULT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK ((status = 'Pending' AND completed_on IS NULL) OR (status = 'Completed' AND completed_on IS NOT NULL))
);
"""
TASK_COLUMNS = "id, title, description, due_date, priority, status, completed_on, created_at, updated_at"


class UserAlreadyExists(ValueError):
    """Raised when provisioning would replace an existing user."""


class PostgreSQLConnection:
    """Small adapter that gives psycopg the SQLite-style execute interface used here."""

    dialect = "postgresql"

    def __init__(self, connection):
        self._connection = connection

    def execute(self, query, parameters=()):
        return self._connection.execute(query.replace("?", "%s"), parameters)

    def commit(self):
        self._connection.commit()

    def rollback(self):
        self._connection.rollback()

    def close(self):
        self._connection.close()


def is_postgres_target(database_target: str | Path) -> bool:
    return str(database_target).startswith(("postgresql://", "postgres://"))


def is_postgres_connection(connection) -> bool:
    return getattr(connection, "dialect", None) == "postgresql"


def _load_psycopg():
    try:
        psycopg = import_module("psycopg")
        dict_row = import_module("psycopg.rows").dict_row
    except ImportError as error:
        raise RuntimeError(
            "PostgreSQL support requires psycopg. Install dependencies from requirements.txt."
        ) from error
    return psycopg, dict_row


def _seed_demo_users(db):
    for username in DEMO_USERS:
        if find_user(db, username) is None:
            db.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, DEMO_PASSWORD_HASH),
            )


def find_user(db, username):
    return db.execute(
        "SELECT id, username, password_hash FROM users WHERE username = ?", (username,)
    ).fetchone()


def create_user(db, username: str, password: str):
    if not isinstance(username, str):
        raise ValueError("Username must be text.")
    username = username.strip()
    if not username or len(username) > 128 or "\x00" in username:
        raise ValueError("Username must contain 1 to 128 non-null characters.")
    if not isinstance(password, str) or len(password) < 12:
        raise ValueError("Password must be at least 12 characters long.")

    with transaction(db):
        if find_user(db, username) is not None:
            raise UserAlreadyExists(username)
        cursor = db.execute(
            "INSERT INTO users (username, password_hash) VALUES (?, ?)",
            (username, generate_password_hash(password)),
        )
        if is_postgres_connection(db):
            return db.execute(
                "SELECT id, username, password_hash FROM users WHERE username = ?", (username,)
            ).fetchone()
        return db.execute(
            "SELECT id, username, password_hash FROM users WHERE id = ?", (cursor.lastrowid,)
        ).fetchone()


def _initialize_sqlite_tasks(db):
    columns = db.execute("PRAGMA table_info(tasks)").fetchall()
    if not columns or any(column["name"] == "user_id" for column in columns):
        db.execute(SCHEMA)
    else:
        # Rebuild inside the initialization transaction to enforce a non-null foreign key.
        sequence = db.execute("SELECT seq FROM sqlite_sequence WHERE name = 'tasks'").fetchone()
        db.execute("ALTER TABLE tasks RENAME TO legacy_tasks")
        db.execute(SCHEMA)
        db.execute(
            f"INSERT INTO tasks ({TASK_COLUMNS}, user_id)"
            f" SELECT {TASK_COLUMNS}, ? FROM legacy_tasks",
            (find_user(db, "christiv")["id"],),
        )
        db.execute("DROP TABLE legacy_tasks")
        if sequence is not None:
            db.execute("DELETE FROM sqlite_sequence WHERE name = 'tasks'")
            db.execute("INSERT INTO sqlite_sequence (name, seq) VALUES ('tasks', ?)", (sequence["seq"],))
    db.execute("CREATE INDEX IF NOT EXISTS tasks_by_user ON tasks (user_id, id)")


def _postgres_task_columns(db):
    rows = db.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = current_schema() AND table_name = ?",
        ("tasks",),
    ).fetchall()
    return {row["column_name"] for row in rows}


def _postgres_user_columns(db):
    rows = db.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = current_schema() AND table_name = ?",
        ("users",),
    ).fetchall()
    return {row["column_name"] for row in rows}


def _verify_postgres_users_schema(db):
    required_columns = {"id", "username", "password_hash"}
    missing = required_columns - _postgres_user_columns(db)
    if missing:
        raise RuntimeError(
            "Existing PostgreSQL users schema is incomplete. Stop and run an explicit, reviewed data migration."
        )


def _initialize_postgres_tasks(db):
    columns = _postgres_task_columns(db)
    required_columns = {
        "id", "user_id", "title", "description", "due_date", "priority", "status",
        "completed_on", "created_at", "updated_at",
    }
    if not columns:
        db.execute(POSTGRES_SCHEMA)
    elif "user_id" not in columns:
        # Ownership cannot be inferred safely for production data. Roll back rather
        # than assigning existing tasks to a predictable demo account.
        raise RuntimeError(
            "Existing PostgreSQL tasks lack user_id. Stop and run an explicit, reviewed data migration."
        )
    else:
        missing = required_columns - columns
        if missing:
            raise RuntimeError(
                "Existing PostgreSQL tasks schema is incomplete. Stop and run an explicit, reviewed data migration."
            )
        # Existing supported schema: leave it in place rather than replacing it.
    db.execute("CREATE INDEX IF NOT EXISTS tasks_by_user ON tasks (user_id, id)")


def get_connection(database_target: str | Path):
    if is_postgres_target(database_target):
        psycopg, dict_row = _load_psycopg()
        # Reads should not leave an implicit transaction open. Writes are
        # explicitly bracketed by transaction() below.
        connection = psycopg.connect(str(database_target), row_factory=dict_row, autocommit=True)
        return PostgreSQLConnection(connection)

    connection = sqlite3.connect(str(database_target))
    try:
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
    except BaseException:
        close_connection(connection)
        raise
    return connection


def close_connection(connection) -> None:
    connection.close()


def initialize_database(database_target: str | Path) -> None:
    postgres = is_postgres_target(database_target)
    if not postgres:
        Path(database_target).parent.mkdir(parents=True, exist_ok=True)
    db = get_connection(database_target)
    try:
        with transaction(db):
            if postgres:
                db.execute(POSTGRES_USERS_SCHEMA)
                _verify_postgres_users_schema(db)
                # Predictable demo users are never seeded into DATABASE_URL targets.
                _initialize_postgres_tasks(db)
            else:
                db.execute(USERS_SCHEMA)
                _seed_demo_users(db)
                _initialize_sqlite_tasks(db)
    finally:
        close_connection(db)


def connect(path):
    return get_connection(path)


def init_db(path) -> None:
    initialize_database(path)


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _date(value):
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(value)


def _datetime(value):
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def row_to_task(row) -> Task:
    return Task(
        row["id"], row["title"], row["description"], _date(row["due_date"]),
        row["priority"], row["status"], _date(row["completed_on"]),
        _datetime(row["created_at"]), _datetime(row["updated_at"]),
    )


def get_task(db, task_id: int, *, user_id: int) -> Task | None:
    row = db.execute(
        "SELECT * FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id)
    ).fetchone()
    return row_to_task(row) if row else None


def list_tasks(db, *, user_id: int) -> list[Task]:
    rows = db.execute("SELECT * FROM tasks WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
    return [row_to_task(row) for row in rows]


@contextmanager
def transaction(db):
    db.execute("BEGIN" if is_postgres_connection(db) else "BEGIN IMMEDIATE")
    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def insert_task(db, fields: dict, *, user_id: int) -> Task:
    now = utc_now()
    with transaction(db):
        values = (
            user_id,
            fields["title"],
            fields["description"],
            fields["due_date"].isoformat() if fields["due_date"] else None,
            fields["priority"],
            now,
            now,
        )
        if is_postgres_connection(db):
            cursor = db.execute(
                "INSERT INTO tasks (user_id, title, description, due_date, priority, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?) RETURNING id",
                values,
            )
            task_id = cursor.fetchone()["id"]
        else:
            cursor = db.execute(
                "INSERT INTO tasks (user_id, title, description, due_date, priority, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                values,
            )
            task_id = cursor.lastrowid
        return get_task(db, task_id, user_id=user_id)


def update_task(db, task_id: int, fields: dict, *, user_id: int) -> MutationResult | None:
    values = (
        fields["title"],
        fields["description"],
        fields["due_date"].isoformat() if fields["due_date"] else None,
        fields["priority"],
    )
    with transaction(db):
        current = get_task(db, task_id, user_id=user_id)
        if current is None:
            return None
        current_values = (
            current.title,
            current.description,
            current.due_date.isoformat() if current.due_date else None,
            current.priority,
        )
        if current_values == values:
            return MutationResult(current, False)
        cursor = db.execute(
            "UPDATE tasks SET title = ?, description = ?, due_date = ?, priority = ?, updated_at = ? "
            "WHERE id = ? AND user_id = ?",
            (*values, utc_now(), task_id, user_id),
        )
        saved = get_task(db, task_id, user_id=user_id)
        return MutationResult(saved, cursor.rowcount == 1) if saved is not None else None


def delete_task(db, task_id: int, *, user_id: int) -> bool:
    with transaction(db):
        cursor = db.execute("DELETE FROM tasks WHERE id = ? AND user_id = ?", (task_id, user_id))
        return cursor.rowcount == 1


def complete_task(db, task_id: int, today: date, *, user_id: int) -> MutationResult | None:
    with transaction(db):
        cursor = db.execute(
            "UPDATE tasks SET status = 'Completed', completed_on = ?, updated_at = ? "
            "WHERE id = ? AND user_id = ? AND status = 'Pending'",
            (today.isoformat(), utc_now(), task_id, user_id),
        )
        saved = get_task(db, task_id, user_id=user_id)
        return MutationResult(saved, cursor.rowcount == 1) if saved is not None else None
