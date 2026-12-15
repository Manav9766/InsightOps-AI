# P5-05 Route patch (append to backend/app/api/routes_reports.py)

Add imports near the top:

```python
import re
from fastapi.responses import HTMLResponse
from app.services.analysis_history_service import get_saved_analysis
from app.services.html_report_service import render_saved_report_html
```

Append the endpoint below to the existing `routes_reports.py`, keeping all existing endpoints intact.

```python
@router.get("/{report_id}/export/html", response_class=HTMLResponse)
def export_saved_report_html(report_id: str):
    """Download a self-contained, unpublished report snapshot."""
    if re.fullmatch(r"[0-9a-f]{32}", report_id) is None:
        raise HTTPException(status_code=422, detail="Invalid report ID.")

    try:
        saved_report = get_saved_report(report_id)
        saved_analysis = get_saved_analysis(saved_report["analysis_id"])
        html = render_saved_report_html(saved_report, saved_analysis)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(
            status_code=409,
            detail="The saved report cannot be exported because its records are inconsistent.",
        ) from exc
    except (sqlite3.Error, OSError) as exc:
        raise HTTPException(
            status_code=503,
            detail="Saved report storage is unavailable.",
        ) from exc

    return HTMLResponse(
        content=html,
        headers={
            "Content-Disposition": f'attachment; filename="insightops-report-{report_id}.html"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
```

This assumes your current `routes_reports.py` imports `sqlite3`, `HTTPException`, `router` and `get_saved_report` as established in P5-04. The export reads existing saved records, does not call an AI model, and requires no new pip package.
