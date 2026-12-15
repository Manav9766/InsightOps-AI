import logging
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, Request, UploadFile

from app.services.cloud_persistence import ObjectStoreUnavailable
from app.services.file_service import UploadTooLarge, get_dataset_file_path, persist_validated_upload, save_uploaded_file
from app.services.profiling_service import profile_dataset

router = APIRouter(tags=["Upload"])
logger = logging.getLogger(__name__)


@router.post("/upload/csv")
def upload_csv(request: Request, file: UploadFile = File(...)):
    """Upload a bounded CSV and return its shape and sample."""
    stored_path = None
    try:
        metadata = save_uploaded_file(file, request.app.state.settings.upload_limit)
        stored_path = Path(metadata.pop("file_path"))
        profile = profile_dataset(str(stored_path))
        persist_validated_upload(stored_path)
    except UploadTooLarge as exc:
        raise HTTPException(413, "CSV upload exceeds the size limit.") from exc
    except ValueError as exc:
        if stored_path:
            stored_path.unlink(missing_ok=True)
        raise HTTPException(400, str(exc) if stored_path is None else "Could not read a valid CSV with data.") from exc
    except ObjectStoreUnavailable as exc:
        if stored_path:
            stored_path.unlink(missing_ok=True)
        raise HTTPException(503, "Hosted CSV storage is unavailable.") from exc
    except Exception as exc:
        if stored_path:
            stored_path.unlink(missing_ok=True)
        logger.error("CSV upload failed (%s).", type(exc).__name__)
        raise HTTPException(500, "Could not process the CSV.") from exc
    return {"message": "CSV uploaded and profiled successfully.", "dataset": metadata, "profile": profile}


def load_profile(dataset_id: str):
    try:
        return profile_dataset(get_dataset_file_path(dataset_id))
    except FileNotFoundError as exc:
        raise HTTPException(404, "Dataset not found.") from exc
    except ValueError as exc:
        raise HTTPException(400, "Invalid dataset or unreadable CSV.") from exc
    except ObjectStoreUnavailable as exc:
        raise HTTPException(503, "Hosted CSV storage is unavailable.") from exc
    except Exception as exc:
        logger.error("Dataset profiling failed (%s).", type(exc).__name__)
        raise HTTPException(500, "Could not profile the dataset.") from exc


@router.get("/datasets/{dataset_id}/profile")
def get_dataset_profile(dataset_id: str):
    return {"dataset_id": dataset_id, "profile": load_profile(dataset_id)}


@router.get("/datasets/{dataset_id}/preview")
def get_dataset_preview(dataset_id: str):
    return {"dataset_id": dataset_id, "preview_rows": load_profile(dataset_id)["preview_rows"]}
