"""Opt-in API tests against Supabase; all fixture and report writes roll back."""

from contextlib import contextmanager
import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import get_engine
from app.main import app
from app.reports import store


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_SUPABASE_TESTS") != "1",
    reason="Set RUN_SUPABASE_TESTS=1 to run rollback-only Supabase checks",
)


@pytest.fixture
def live_reports(monkeypatch):
    engine = get_engine()
    ids = {name: uuid4() for name in ("property", "unit", "other_unit", "tenant")}
    report_ids = []
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.execute(text("SET LOCAL statement_timeout = '5s'"))
            connection.execute(text("SET LOCAL lock_timeout = '3s'"))
            connection.execute(text("INSERT INTO properties (id, name) VALUES (:id, 'Backend verification fixture')"), {"id": str(ids["property"])})
            for key in ("unit", "other_unit"):
                connection.execute(text("INSERT INTO units (id, property_id, unit_number) VALUES (:id, :property, :number)"), {"id": str(ids[key]), "property": str(ids["property"]), "number": key})
            connection.execute(text("INSERT INTO profiles (id, full_name, role, unit_id) VALUES (:id, 'Backend verification fixture', 'tenant', :unit)"), {"id": str(ids["tenant"]), "unit": str(ids["unit"])})

            class TransactionEngine:
                @contextmanager
                def connect(self):
                    yield connection

                @contextmanager
                def begin(self):
                    # Store commits release a savepoint, never the outer transaction.
                    with connection.begin_nested():
                        yield connection

            monkeypatch.setattr(store, "get_engine", lambda: TransactionEngine())
            with TestClient(app) as client:
                yield client, ids, report_ids
        finally:
            transaction.rollback()

    # Use a separate connection to confirm the test left no persisted records.
    with engine.connect() as connection:
        for table, key in (("properties", "property"), ("units", "unit"), ("units", "other_unit"), ("profiles", "tenant")):
            assert not connection.execute(text(f"SELECT EXISTS (SELECT 1 FROM {table} WHERE id=:id)"), {"id": str(ids[key])}).scalar_one(), f"Fixture remained in {table} after rollback"
        for report_id in report_ids:
            assert not connection.execute(text("SELECT EXISTS (SELECT 1 FROM maintenance_requests WHERE id=:id)"), {"id": report_id}).scalar_one(), "Test report remained after rollback"


def report_body(ids, **changes):
    return {"title": "  Verification sink  ", "description": "  Verification description  ", "unit_id": str(ids["unit"]), "tenant_id": str(ids["tenant"]), **changes}


def test_live_report_lifecycle(live_reports):
    client, ids, report_ids = live_reports
    assert client.get("/health").json() == {"status": "ok"}
    health = client.get("/health/db")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    response = client.post("/reports", json=report_body(ids))
    assert response.status_code == 200
    report = response.json()
    report_ids.append(report["id"])
    assert report["status"] == "open"
    assert report["title"] == "Verification sink"
    assert report["description"] == "Verification description"
    assert report["submitted_at"]
    path = f"/reports/{report['id']}"

    active = client.get("/reports", params={"unit_id": str(ids["unit"])})
    assert active.status_code == 200
    assert [item["id"] for item in active.json()] == [report["id"]]
    assert client.get("/reports", params={"unit_id": str(ids["other_unit"])}).json() == []
    detail = client.get(path)
    assert detail.status_code == 200
    assert detail.json()["planned_fix_note"] is None

    headers = {"X-User-Role": "landlord"}
    update = client.patch(path, headers=headers, json={"status": "in_progress", "planned_fix_note": "Verification plan"})
    assert update.status_code == 200
    assert update.json()["status"] == "in_progress"
    assert update.json()["planned_fix_note"] == "Verification plan"
    assert update.json()["updated_at"]
    update = client.patch(path, headers=headers, json={"planned_fix_note": "Revised verification plan"})
    assert update.status_code == 200
    assert update.json()["status"] == "in_progress"
    assert client.get(path).json()["planned_fix_note"] == "Revised verification plan"
    update = client.patch(path, headers=headers, json={"status": "resolved"})
    assert update.status_code == 200
    assert update.json()["planned_fix_note"] == "Revised verification plan"
    assert client.get(path).json()["status"] == "resolved"
    assert client.get("/reports", params={"unit_id": str(ids["unit"])}).json() == []


def test_live_report_validation_and_missing_records(live_reports):
    client, ids, _ = live_reports
    assert client.post("/reports", json=report_body(ids, title=" ")).status_code == 400
    assert client.post("/reports", json=report_body(ids, description=" ")).status_code == 400
    assert client.post("/reports", json=report_body(ids, unit_id="invalid")).status_code == 422
    assert client.get("/reports", params={"unit_id": "invalid"}).status_code == 422
    assert client.get("/reports/invalid").status_code == 422
    missing = f"/reports/{uuid4()}"
    assert client.get(missing).status_code == 404
    assert client.patch(missing, json={"status": "resolved"}).status_code == 403
    headers = {"X-User-Role": "landlord"}
    assert client.patch(missing, headers=headers, json={"status": "resolved"}).status_code == 404
    assert client.patch(missing, headers=headers, json={"status": "invalid"}).status_code == 422
    assert client.patch(missing, headers=headers, json={}).status_code == 422
