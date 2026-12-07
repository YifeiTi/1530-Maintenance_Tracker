from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.pool import StaticPool

from app.auth import profiles
from app.main import app

client = TestClient(app)


@pytest.fixture
def test_unit(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    unit_id = str(uuid4())
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE units (id TEXT PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE profiles (id TEXT PRIMARY KEY, full_name TEXT, role TEXT, unit_id TEXT)"))
        conn.execute(text("INSERT INTO units (id) VALUES (:id)"), {"id": unit_id})
    monkeypatch.setattr(profiles, "get_engine", lambda: engine)
    yield engine, unit_id
    engine.dispose()


def test_create_tenant_profile(test_unit):
    engine, unit_id = test_unit
    response = client.post("/profiles", json={"full_name": "  Test Tenant  ", "unit_id": unit_id, "role": "landlord"})

    assert response.status_code == 201
    profile = response.json()
    assert profile == {"id": profile["id"], "full_name": "Test Tenant", "role": "tenant", "unit_id": unit_id}
    with engine.connect() as conn:
        assert conn.execute(text("SELECT id FROM profiles")).scalar_one() == profile["id"]


def test_create_profile_for_missing_unit(test_unit):
    engine, _ = test_unit
    response = client.post("/profiles", json={"full_name": "Test Tenant", "unit_id": str(uuid4())})

    assert response.status_code == 404
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM profiles")).scalar_one() == 0


def test_create_profile_rejects_blank_name(test_unit):
    _, unit_id = test_unit
    response = client.post("/profiles", json={"full_name": "   ", "unit_id": unit_id})

    assert response.status_code == 400
