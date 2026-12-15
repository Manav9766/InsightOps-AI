import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services import cloud_persistence, file_service, analysis_history_service, saved_report_service
from test_saved_reports import make_analysis, make_review

SAMPLE = b"region,revenue\nNorth,110.25\nEast,41.50\n"


@pytest.fixture
def hosted_storage(monkeypatch, tmp_path):
    monkeypatch.setenv("INSIGHTOPS_STORAGE_BACKEND", "supabase")
    monkeypatch.setenv("INSIGHTOPS_SUPABASE_URL", "https://onlytest.supabase.co")
    monkeypatch.setenv("INSIGHTOPS_SUPABASE_SECRET_KEY", "sb_secret_test_only")
    monkeypatch.setenv("INSIGHTOPS_DATABASE_URL", "test placeholder")
    monkeypatch.setattr(file_service, "UPLOAD_DIR", tmp_path)
    objects = {}

    def respond(request):
        assert request.headers["apikey"] == "sb_secret_test_only"
        assert request.url.host == "onlytest.supabase.co"
        if request.method == "POST" and request.url.path.startswith("/storage/v1/object/insightops-datasets/"):
            name = request.url.path.rsplit("/", 1)[-1]
            assert re.fullmatch(r"[a-f0-9-]{36}\.csv", name)
            assert request.headers["x-upsert"] == "false"
            objects[name] = request.read()
            return httpx.Response(200, json={"Key": name})
        if request.method == "GET" and request.url.path.startswith("/storage/v1/object/authenticated/insightops-datasets/"):
            name = request.url.path.rsplit("/", 1)[-1]
            if name in objects:
                return httpx.Response(200, content=objects[name])
            return httpx.Response(404, json={"code": "NoSuchKey"})
        raise AssertionError((request.method, request.url))

    @contextmanager
    def client():
        with httpx.Client(
            base_url="https://onlytest.supabase.co/storage/v1",
            transport=httpx.MockTransport(respond),
            headers={"apikey": "sb_secret_test_only"},
        ) as client:
            yield client, "insightops-datasets"

    monkeypatch.setattr(cloud_persistence, "storage_client", client)
    return objects


def test_upload_survives_empty_host_cache(hosted_storage, monkeypatch, tmp_path):
    before_restart = TestClient(create_app())
    failed = before_restart.post("/api/upload/csv", files={"file": ("invalid.csv", b"region,revenue\n")})
    assert failed.status_code == 400 and not hosted_storage
    response = before_restart.post("/api/upload/csv", files={"file": ("sales.csv", SAMPLE)})
    assert response.status_code == 200
    dataset = response.json()["dataset"]
    assert hosted_storage == {dataset["stored_filename"]: SAMPLE}

    # Simulate a new container without the previous process's local files.
    monkeypatch.setattr(file_service, "UPLOAD_DIR", tmp_path / "restarted")
    after_restart = TestClient(create_app())
    preview = after_restart.get(f"/api/datasets/{dataset['dataset_id']}/preview")
    assert preview.json()["preview_rows"][0] == {"region": "North", "revenue": 110.25}
    missing = after_restart.get(f"/api/datasets/{uuid4()}/preview")
    assert missing.status_code == 404


def test_storage_failure_does_not_report_success(hosted_storage, monkeypatch, tmp_path):
    def reject(_):
        raise cloud_persistence.ObjectStoreUnavailable("test only")
    monkeypatch.setattr(file_service, "save_object", reject)
    response = TestClient(create_app()).post("/api/upload/csv", files={"file": ("sales.csv", SAMPLE)})
    assert response.status_code == 503
    assert not list(tmp_path.glob("*.csv"))


def test_local_database_remains_default(monkeypatch, tmp_path):
    monkeypatch.delenv("INSIGHTOPS_STORAGE_BACKEND", raising=False)
    assert isinstance(analysis_history_service.get_connection(tmp_path / "local.db"), sqlite3.Connection)


@pytest.mark.skipif(not os.getenv("INSIGHTOPS_TEST_POSTGRES_DSN"), reason="requires an isolated test PostgreSQL instance")
def test_postgres_persists_reports_and_exports_after_restart(monkeypatch, hosted_storage, tmp_path):
    monkeypatch.setenv("INSIGHTOPS_DATABASE_URL", os.environ["INSIGHTOPS_TEST_POSTGRES_DSN"])
    with cloud_persistence.connect_postgres() as database:
        database.execute((Path(__file__).resolve().parents[2] / "infra/postgres.sql").read_text())

    original = make_analysis()
    analysis_history_service.save_analysis_result(original)
    report_id = saved_report_service.save_reviewed_report(make_review(original))

    monkeypatch.setattr(file_service, "UPLOAD_DIR", tmp_path / "restarted")
    restarted = TestClient(create_app())
    saved = restarted.get(f"/api/analysis/history/{original['analysis_id']}")
    assert saved.status_code == 200, saved.text
    assert saved.json()["analysis"] == original
    report = restarted.get(f"/api/analysis/reports/{report_id}")
    assert report.status_code == 200, report.text
    html = restarted.get(f"/api/analysis/reports/{report_id}/export/html")
    assert html.status_code == 200 and "North Leads Revenue" in html.text
    pdf = restarted.get(f"/api/analysis/reports/{report_id}/export/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
