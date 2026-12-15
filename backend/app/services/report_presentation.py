"""Shared presentation decision for private HTML and PDF report snapshots."""


def safe_narrative_summary(report: dict, saved_status: str | None = None) -> bool:
    status = report.get("insight_status", saved_status)
    if status != "reviewed_not_published" or saved_status not in {None, status}:
        return False
    calc = report.get("calculation_evaluation") or {}
    claims = report.get("claim_verification") or {}
    review = report.get("narrative_review") or {}
    if calc.get("status") != "passed" or claims.get("status") != "passed":
        return False
    if review.get("status") not in {"supported", "qualified"}:
        return False
    sections = [
        (entry.get("section"), entry.get("verdict"))
        for entry in review.get("sections", [])
        if isinstance(entry, dict)
    ]
    verdicts = dict(sections)
    return (
        len(sections) == len(verdicts) == 3
        and verdicts.get("headline") == "supported"
        and verdicts.get("observation") == "supported"
        and verdicts.get("business_implication") in {"supported", "hypothesis"}
    )
