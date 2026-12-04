import json
from pathlib import Path
import subprocess
import sys
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app import db, main
from app.reports import store


@pytest.fixture(autouse=True)
def isolated_database_config(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    db.get_engine.cache_clear()
    yield
    db.get_engine.cache_clear()


@pytest.mark.parametrize("prefix", ["postgres", "postgresql", "postgresql+psycopg2"])
def test_supported_urls_use_installed_driver_and_tls(monkeypatch, prefix):
    monkeypatch.setenv("DATABASE_URL", f"{prefix}://postgres:p%40ss@localhost:5432/postgres")
    engine = db.get_engine()
    assert engine.url.drivername == "postgresql+psycopg2"
    assert engine.url.password == "p@ss"
    assert engine.url.query["sslmode"] == "require"
    # Inspect driver arguments without opening a network connection.
    args, kwargs = engine.dialect.create_connect_args(engine.url)
    assert kwargs["sslmode"] == "require"
    engine.dispose()


def test_connection_attempt_has_timeout(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://postgres:secret@localhost/postgres")

    def fail_connection(*args, **kwargs):
        assert kwargs["connect_timeout"] == 5
        raise RuntimeError("driver reached")

    engine = db.get_engine()
    monkeypatch.setattr(engine.dialect, "connect", fail_connection)
    with pytest.raises(RuntimeError, match="driver reached"):
        db.check_connection()
    engine.dispose()


@pytest.mark.parametrize("url", ["", "not-a-url-secret", "https://secret@example.com/postgres", "postgresql://user:secret@host:bad/postgres", "postgresql://postgres:[YOUR-PASSWORD]@host/postgres"])
def test_invalid_config_returns_503_without_secrets(monkeypatch, url):
    monkeypatch.setenv("DATABASE_URL", url)
    client = TestClient(main.app)
    assert client.get("/health").status_code == 200
    response = client.get("/health/db")
    assert response.status_code == 503
    assert response.json()["status"] == "error"
    assert "secret" not in response.text


def test_database_failure_returns_503_without_leaking_credentials(monkeypatch):
    def unavailable():
        raise OperationalError("SELECT secret", {}, Exception("password=secret"))

    monkeypatch.setattr(main, "check_connection", unavailable)
    response = TestClient(main.app).get("/health/db")
    assert response.status_code == 503
    assert "secret" not in response.text


def test_healthy_database_returns_200(monkeypatch):
    monkeypatch.setattr(main, "check_connection", lambda: True)
    response = TestClient(main.app).get("/health/db")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_reports_explain_missing_database_config():
    response = TestClient(main.app).get("/reports", params={"unit_id": str(UUID(int=0))})
    assert response.status_code == 503
    assert "DATABASE_URL is not set" in response.json()["detail"]


def test_report_database_errors_are_safe(monkeypatch):
    def unavailable(unit_id):
        raise OperationalError("SELECT secret", {}, Exception("password=secret"))

    monkeypatch.setattr(store, "list_active_reports", unavailable)
    response = TestClient(main.app).get("/reports", params={"unit_id": str(UUID(int=0))})
    assert response.status_code == 503
    assert "secret" not in response.text


def test_active_report_query_accepts_uuid_and_excludes_resolved(monkeypatch):
    engine = create_engine("sqlite://")
    unit_id = UUID(int=0)
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE maintenance_requests (id TEXT, unit_id TEXT, description TEXT, status TEXT, created_at TEXT)"))
        for report_id, status in [("a", "open"), ("b", "resolved"), ("c", "in_progress")]:
            conn.execute(text("INSERT INTO maintenance_requests VALUES (:id, :unit, 'Sink', :status, '2026-12-01')"), {"id": report_id, "unit": str(unit_id), "status": status})
    monkeypatch.setattr(store, "get_engine", lambda: engine)
    assert {row["id"] for row in store.list_active_reports(unit_id)} == {"a", "c"}
    assert store.list_active_reports(UUID(int=1)) == []
    engine.dispose()


def test_env_file_is_backend_relative_from_any_working_directory(tmp_path):
    # Spy on dotenv instead of writing or reading a developer's actual .env.
    backend_path = Path(__file__).resolve().parents[1]
    code = """
import dotenv, json, runpy, sys
calls = []
dotenv.load_dotenv = lambda path: calls.append(str(path))
runpy.run_path(sys.argv[1])
print(json.dumps(calls))
"""
    result = subprocess.run([sys.executable, "-B", "-c", code, str(backend_path / "app" / "db.py")], cwd=tmp_path, capture_output=True, text=True, check=True)
    assert json.loads(result.stdout) == [str(backend_path / ".env")]
