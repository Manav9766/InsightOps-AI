import re
import uuid
from pathlib import Path

from fastapi import UploadFile

from app.config import DEFAULT_UPLOAD_LIMIT, storage_dir

UPLOAD_DIR = storage_dir() / "uploads"
UUID_PATTERN = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")


class UploadTooLarge(ValueError):
    pass


def validate_csv_file(file: UploadFile) -> str:
    filename = (file.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
    if not filename or len(filename) > 200 or any(ord(char) < 32 for char in filename):
        raise ValueError("Provide a valid CSV filename.")
    if not filename.lower().endswith(".csv"):
        raise ValueError("Only CSV files are supported.")
    return filename


def validate_dataset_id(dataset_id: str) -> str:
    clean_id = str(dataset_id).strip().lower()
    if not UUID_PATTERN.fullmatch(clean_id):
        raise ValueError("Invalid dataset_id format.")
    return clean_id


def save_uploaded_file(file: UploadFile, max_bytes: int = DEFAULT_UPLOAD_LIMIT) -> dict:
    filename = validate_csv_file(file)
    if file.size is not None and file.size > max_bytes:
        raise UploadTooLarge("CSV upload exceeds the size limit.")
    dataset_id = str(uuid.uuid4())
    stored_filename = f"{dataset_id}.csv"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    file_path = UPLOAD_DIR / stored_filename
    size = 0
    try:
        with file_path.open("xb") as output:
            while chunk := file.file.read(64 * 1024):
                size += len(chunk)
                if size > max_bytes:
                    raise UploadTooLarge("CSV upload exceeds the size limit.")
                output.write(chunk)
        if not size:
            raise ValueError("CSV file is empty.")
    except Exception:
        file_path.unlink(missing_ok=True)
        raise
    return {
        "dataset_id": dataset_id,
        "original_filename": filename,
        "stored_filename": stored_filename,
        "file_path": str(file_path),
    }


def get_dataset_file_path(dataset_id: str) -> str:
    clean_id = validate_dataset_id(dataset_id)
    file_path = UPLOAD_DIR / f"{clean_id}.csv"
    if file_path.is_file():
        return str(file_path)
    # Keep data uploaded before v1 readable without a migration.
    old_path = next((entry for entry in UPLOAD_DIR.glob(f"{clean_id}_*") if entry.is_file() and entry.suffix.lower() == ".csv"), None)
    if old_path is None:
        raise FileNotFoundError("Dataset not found.")
    return str(old_path)
