
import re

from app.services.cloud_persistence import PERSISTENCE_ERRORS

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse, Response

from app.services.analysis_history_service import (
    get_saved_analysis,
)
from app.services.html_report_service import (
    render_saved_report_html,
)
from app.services.pdf_report_service import build_saved_report_pdf
from app.services.saved_report_service import (
    get_saved_report,
    list_saved_reports,
)


router = APIRouter(
    prefix="/analysis/reports",
    tags=["Saved Business Reports"],
)


@router.get("")
def get_reports(
    analysis_id: str | None = None,
    limit: int = Query(default=50, ge=1, le=100),
):
    """
    List saved report metadata.

    Optionally filter by the original analysis ID.
    """
    try:
        reports = list_saved_reports(
            analysis_id=analysis_id,
            limit=limit,
        )

        return {
            "items": reports,
            "count": len(reports),
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except PERSISTENCE_ERRORS as exc:
        raise HTTPException(
            status_code=503,
            detail="Saved report storage is unavailable.",
        ) from exc


@router.get(
    "/{report_id}/export/html",
    response_class=HTMLResponse,
)
def export_saved_report_html(report_id: str):
    """
    Download a self-contained unpublished report.
    Reads existing saved data.
    Does not rerun OpenAI or pandas.
    """
    if re.fullmatch(r"[0-9a-f]{32}", report_id) is None:
        raise HTTPException(
            status_code=422,
            detail="Invalid report ID.",
        )

    try:
        saved_report = get_saved_report(report_id)

        saved_analysis = get_saved_analysis(
            saved_report["analysis_id"]
        )

        html = render_saved_report_html(
            saved_report,
            saved_analysis,
        )

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=409,
            detail=(
                "The saved report cannot be exported "
                "because its records are inconsistent."
            ),
        ) from exc

    except PERSISTENCE_ERRORS as exc:
        raise HTTPException(
            status_code=503,
            detail="Saved report storage is unavailable.",
        ) from exc

    return HTMLResponse(
        content=html,
        headers={
            "Content-Disposition": (
                "attachment; filename=\"insightops-report-"
                f"{report_id}.html\""
            ),
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.get("/{report_id}")
def get_report_detail(report_id: str):
    """
    Retrieve an unpublished reviewed report
    without rerunning the AI or pandas.
    """
    try:
        return get_saved_report(report_id)

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except PERSISTENCE_ERRORS as exc:
        raise HTTPException(
            status_code=503,
            detail="Saved report storage is unavailable.",
        ) from exc


@router.get(
    "/{report_id}/export/pdf",
    response_class=Response,
    responses={
        200: {
            "description": "PDF report",
            "content": {
                "application/pdf": {
                    "schema": {
                        "type": "string",
                        "format": "binary",
                    }
                }
            },
        }
    },
)
def export_saved_report_pdf(report_id: str):
    """
    Export an unpublished saved report to PDF.
    Uses existing SQLite data.
    Does not rerun pandas or OpenAI.
    """
    if re.fullmatch(r"[0-9a-f]{32}", report_id) is None:
        raise HTTPException(
            status_code=422,
            detail="Invalid report ID.",
        )

    try:
        saved_report = get_saved_report(report_id)
        saved_analysis = get_saved_analysis(saved_report["analysis_id"])
        pdf_bytes = build_saved_report_pdf(saved_report, saved_analysis)

    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        ) from exc

    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=409,
            detail=(
                "The saved report cannot be exported "
                "because its records are inconsistent."
            ),
        ) from exc

    except PERSISTENCE_ERRORS as exc:
        raise HTTPException(
            status_code=503,
            detail="Saved report storage is unavailable.",
        ) from exc

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="insightops-report-{report_id}.pdf"'
            ),
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
