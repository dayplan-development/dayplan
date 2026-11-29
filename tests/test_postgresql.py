from datetime import date, datetime, timezone

import pytest

from config import resolve_database_url
from dayplan import database


class FakeCursor:
    def __init__(self, *, one=None, rows=(), rowcount=1):
        self._one = one
        self._rows = list(rows)
        self.rowcount = rowcount

    def fetchone(self):
        return self._one

    def fetchall(self):
        return self._rows


class FakePostgres:
    def __init__(self, *, task_columns=(), user_columns=("id", "username", "password_hash")):
        self.calls = []
        self.closed = False
        self.committed = False
        self.rolled_back = False
        self.task_columns = task_columns
        self.user_columns = user_columns

    def execute(self, query, parameters=()):
        self.calls.append((query, parameters))
        if "information_schema.columns" in query:
            columns = self.user_columns if parameters == ("users",) else self.task_columns
            return FakeCursor(rows=[{"column_name": column} for column in columns])
        if "RETURNING id" in query:
            return FakeCursor(one={"id": 7})
        if query.startswith("SELECT * FROM tasks"):
            return FakeCursor(one={
                "id": 7,
                "user_id": 3,
                "title": "PostgreSQL task",
                "description": None,
                "due_date": date(2026, 11, 30),
                "priority": "Medium",
                "status": "Pending",
                "completed_on": None,
                "created_at": datetime(2026, 11, 28, tzinfo=timezone.utc),
                "updated_at": datetime(2026, 11, 28, tzinfo=timezone.utc),
            })
        return FakeCursor()

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def test_database_url_resolution_accepts_postgres_urls(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:password@example.test/dayplan")
    assert resolve_database_url(None) == "postgresql://user:password@example.test/dayplan"

    monkeypatch.setenv("DATABASE_URL", "postgres://user:password@example.test/dayplan")
    assert resolve_database_url(None) == "postgresql://user:password@example.test/dayplan"

    monkeypatch.setenv("DATABASE_URL", "sqlite:///not-supported")
    with pytest.raises(RuntimeError, match="postgresql"):
        resolve_database_url(None)


def test_postgres_connection_uses_dict_rows_and_postgres_placeholders(monkeypatch):
    raw = FakePostgres()

    class FakePsycopg:
        @staticmethod
        def connect(url, *, row_factory, autocommit):
            assert url == "postgresql://example.test/dayplan"
            assert row_factory is fake_dict_row
            assert autocommit is True
            return raw

    fake_dict_row = object()
    monkeypatch.setattr(database, "_load_psycopg", lambda: (FakePsycopg, fake_dict_row))

    connection = database.get_connection("postgresql://example.test/dayplan")
    connection.execute("SELECT * FROM tasks WHERE id = ? AND user_id = ?", (7, 3))
    database.close_connection(connection)

    assert raw.calls == [("SELECT * FROM tasks WHERE id = %s AND user_id = %s", (7, 3))]
    assert raw.closed is True


def test_postgres_initialization_creates_schema_without_demo_accounts(monkeypatch):
    raw = FakePostgres()
    connection = database.PostgreSQLConnection(raw)
    monkeypatch.setattr(database, "get_connection", lambda target: connection)

    database.initialize_database("postgresql://example.test/dayplan")

    statements = "\n".join(query for query, _ in raw.calls)
    assert "CREATE TABLE IF NOT EXISTS users" in statements
    assert "CREATE TABLE IF NOT EXISTS tasks" in statements
    assert "CREATE INDEX IF NOT EXISTS tasks_by_user" in statements
    assert "INSERT INTO users" not in statements
    assert raw.committed is True
    assert raw.closed is True


def test_postgres_initialization_refuses_legacy_tasks_without_ownership(monkeypatch):
    raw = FakePostgres(task_columns=("id", "title"))
    connection = database.PostgreSQLConnection(raw)
    monkeypatch.setattr(database, "get_connection", lambda target: connection)

    with pytest.raises(RuntimeError, match="explicit, reviewed data migration"):
        database.initialize_database("postgresql://example.test/dayplan")

    statements = "\n".join(query for query, _ in raw.calls)
    assert "ALTER TABLE tasks" not in statements
    assert raw.rolled_back is True
    assert raw.closed is True


def test_postgres_initialization_refuses_an_incomplete_users_schema(monkeypatch):
    raw = FakePostgres(user_columns=("id", "username"))
    connection = database.PostgreSQLConnection(raw)
    monkeypatch.setattr(database, "get_connection", lambda target: connection)

    with pytest.raises(RuntimeError, match="users schema is incomplete"):
        database.initialize_database("postgresql://example.test/dayplan")

    assert raw.rolled_back is True
    assert raw.closed is True


def test_postgres_insert_uses_returning_id_and_keeps_ownership():
    raw = FakePostgres()
    connection = database.PostgreSQLConnection(raw)

    task = database.insert_task(
        connection,
        {"title": "PostgreSQL task", "description": None, "due_date": date(2026, 11, 30), "priority": "Medium"},
        user_id=3,
    )

    insert, values = next((call for call in raw.calls if "INSERT INTO tasks" in call[0]))
    assert "VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id" in insert
    assert values[0] == 3
    assert task.id == 7
    assert task.due_date == date(2026, 11, 30)
    assert raw.committed is True
