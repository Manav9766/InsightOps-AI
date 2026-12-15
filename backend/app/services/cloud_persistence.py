"""Optional server-only persistence for the hosted application."""
import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import psycopg
from psycopg.rows import dict_row

PERSISTENCE_ERRORS = (sqlite3.Error, psycopg.Error, OSError)


class ObjectStoreUnavailable(OSError):
    pass


def cloud_enabled() -> bool:
    backend = os.getenv("INSIGHTOPS_STORAGE_BACKEND", "local")
    if backend not in {"local", "supabase"}:
        raise RuntimeError("INSIGHTOPS_STORAGE_BACKEND must be local or supabase.")
    return backend == "supabase"


def bucket_settings() -> tuple[str, str, str]:
    endpoint = os.getenv("INSIGHTOPS_SUPABASE_URL", "").rstrip("/")
    key = os.getenv("INSIGHTOPS_SUPABASE_SECRET_KEY", "")
    bucket = os.getenv("INSIGHTOPS_SUPABASE_BUCKET", "insightops-datasets")
    url = urlsplit(endpoint)
    if (
        url.scheme != "https"
        or not url.hostname
        or not re.fullmatch(r"[a-z0-9]+\.supabase\.co", url.hostname)
        or url.netloc != url.hostname
        or url.path or url.query or url.fragment
        or not key.startswith("sb_secret_")
        or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,62}", bucket)
    ):
        raise RuntimeError("Set a Supabase project URL, server-only secret key and valid private bucket.")
    return endpoint, key, bucket


def validate_cloud_settings() -> None:
    if cloud_enabled():
        bucket_settings()
        if not os.getenv("INSIGHTOPS_DATABASE_URL"):
            raise RuntimeError("INSIGHTOPS_DATABASE_URL is required in Supabase mode.")


class PostgresConnection(psycopg.Connection):
    """Translate this app's constant SQL placeholders; values remain bound."""

    def execute(self, query, params=None, **kwargs):
        if params is not None:
            query = query.replace("?", "%s")
        return super().execute(query, params, **kwargs)


def connect_postgres():
    connection = PostgresConnection.connect(
        os.environ["INSIGHTOPS_DATABASE_URL"],
        connect_timeout=5,
        row_factory=dict_row,
        prepare_threshold=None,
    )
    try:
        connection.execute("SET search_path TO pg_catalog, insightops")
    except psycopg.Error:
        connection.close()
        raise
    return connection


@contextmanager
def storage_client():
    endpoint, key, bucket = bucket_settings()
    with httpx.Client(
        base_url=endpoint + "/storage/v1",
        headers={"apikey": key},
        timeout=httpx.Timeout(12.0, connect=5.0),
        follow_redirects=False,
    ) as client:
        yield client, bucket


def save_object(file_path: Path) -> None:
    try:
        with storage_client() as (client, bucket):
            with file_path.open("rb") as stream:
                response = client.post(
                    f"object/{bucket}/{file_path.name}",
                    content=iter(lambda: stream.read(64 * 1024), b""),
                    headers={
                        "Content-Type": "text/csv",
                        "Content-Length": str(file_path.stat().st_size),
                        "x-upsert": "false",
                    },
                )
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise ObjectStoreUnavailable("Hosted CSV storage is unavailable.") from exc


def load_object(object_name: str, target: Path, max_bytes: int) -> None:
    try:
        with storage_client() as (client, bucket):
            with client.stream("GET", f"object/authenticated/{bucket}/{object_name}") as response:
                if response.status_code == 404:
                    raise FileNotFoundError("Dataset not found.")
                if response.status_code == 400:
                    # Older storage gateways encode missing objects as HTTP 400.
                    response.read()
                    body = response.json()
                    if body.get("statusCode") == "404" or body.get("error") in {"not_found", "NoSuchKey"}:
                        raise FileNotFoundError("Dataset not found.")
                response.raise_for_status()
                size = 0
                with target.open("wb") as output:
                    for chunk in response.iter_bytes(64 * 1024):
                        size += len(chunk)
                        if size > max_bytes:
                            raise ObjectStoreUnavailable("The hosted CSV exceeded the safe download limit.")
                        output.write(chunk)
    except (httpx.HTTPError, ValueError) as exc:
        raise ObjectStoreUnavailable("Hosted CSV storage is unavailable.") from exc
