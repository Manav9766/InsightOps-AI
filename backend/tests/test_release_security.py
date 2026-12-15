import base64
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services import file_service


@pytest.fixture()
def ts(monkeypatch, tmp_path):
    for key in (
        "INSIGHTOPS_ENV", "INSIGHTOPS_USERNAME", "INSIGHTOPS_PASSWORD",
        "INSIGHTOPS_STATIC_DIR", "INSIGHTOPS_ALLOWED_ORIGINS",
        "INSIGHTOPS_MAX_UPLOAD_BYTES",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(file_service, "UPLOAD_DIR", tmp_path)
    return tmp_path


def protected(ts):
    password = "fabricated-test-only-secret-9"
    settings = Settings(True, "operator", password, ("https://demo.example",), 32, None)
    auth = "Basic " + base64.b64encode(f"operator:{password}".encode()).decode()
    return TestClient(create_app(settings)), {"Authorization": auth}


def test_production_refuses_to_start_without_auth(ts, monkeypatch):
    monkeypatch.setenv("INSIGHTOPS_ENV", "production")
    with pytest.raises(RuntimeError, match="random password"):
        Settings.from_env()
    monkeypatch.setenv("INSIGHTOPS_USERNAME", "operator")
    monkeypatch.setenv("INSIGHTOPS_PASSWORD", "fabricated-test-only-secret-9")
    monkeypatch.setenv("INSIGHTOPS_ALLOWED_ORIGINS", "*")
    with pytest.raises(RuntimeError, match="exact web origins"):
        Settings.from_env()


def test_operator_access_and_health(ts):
    client, auth = protected(ts)
    assert client.get("/health").status_code == 200
    assert client.head("/health").status_code == 200
    for path in ("/", "/api/analysis/history", "/api/analysis/reports", "/api/datasets/anything/preview"):
        res = client.get(path)
        assert res.status_code == 401
        assert res.headers["www-authenticate"].startswith("Basic ")
    for bad in ("Basic !!!!", "Bearer anything", "Basic b3BlcmF0b3I6d3Jvbmc="):
        assert client.get("/", headers={"Authorization": bad}).status_code == 401
    res = client.get("/", headers=auth)
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-store"
    assert client.get("/docs", headers=auth).status_code == 404


def test_csv_is_bounded_and_private(ts):
    client, auth = protected(ts)
    endpoint = "/api/upload/csv"
    get_files = lambda: list(ts.glob("*.csv"))
    assert client.post(endpoint, files={"file": ("a.csv", b"x,y\n" + b"f" * 40)}, headers=auth).status_code == 413
    assert client.post(endpoint, files={"file": ("a.csv", b"")}, headers=auth).status_code == 400
    assert client.post(endpoint, files={"file": ("a.csv", b"x,y\n")}, headers=auth).status_code == 400
    assert not get_files()
    assert client.post(endpoint, content=b"x" * 66000, headers=auth).status_code == 413
    assert client.post(endpoint, files={"file": ("a.txt", b"x,y\n1,2")}, headers=auth).status_code == 400
    res = client.post(endpoint, files={"file": (r"..\sample.CSV", b"x,y\n1,2")}, headers=auth)
    assert res.status_code == 200, res.text
    dataset = res.json()["dataset"]
    assert "file_path" not in dataset
    assert dataset["original_filename"] == "sample.CSV"
    assert get_files() == [Path(ts, dataset["dataset_id"] + ".csv")]
    prefix = "/api/datasets/"
    assert client.get(prefix + dataset["dataset_id"] + "/preview", headers=auth).status_code == 200
    missing = client.get(prefix + "a" * 8 + "-aaaa-aaaa-aaaa-aaaaaaaaaaaa/preview", headers=auth)
    assert missing.json() == {"detail": "Dataset not found."}


def test_access_rejects_cross_site_write_even_with_valid_auth(ts):
    client, auth = protected(ts)
    res = client.post(
        "/api/upload/csv",
        files={"file": ("a.csv", b"x,y\n1,2")},
        headers={**auth, "Origin": "https://unrelated.example"},
    )
    assert res.status_code == 403
    assert not list(ts.glob("*.csv"))
    assert "access-control-allow-origin" not in res.headers
    res = client.post(
        "/api/upload/csv",
        files={"file": ("a.csv", b"x,y\n1,2")},
        headers={**auth, "Origin": "https://demo.example"},
    )
    assert res.status_code == 200
    assert res.headers["access-control-allow-origin"] == "https://demo.example"


def test_static_assets_require_sign_in(ts):
    (ts / "index.html").write_text("<h1>InsightOps</h1>")
    settings = Settings(True, "operator", "fabricated-test-only-secret-9", (), 32, ts)
    client = TestClient(create_app(settings))
    assert client.get("/index.html").status_code == 401
    assert client.get("/", auth=("operator", "fabricated-test-only-secret-9")).text == "<h1>InsightOps</h1>"
