"""P5-06 regression checks. Run from backend: python -m pytest tests/ -v."""
from copy import deepcopy
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api import routes_reports
from app.services.pdf_report_service import build_saved_report_pdf


def make_saved_records(chart_type="bar"):
    analysis_id, report_id = uuid4().hex, uuid4().hex
    dataset_id = str(uuid4())
    question = "Which region has the highest revenue?"
    table = [
        {"region": "North", "revenue": 110.25},
        {"region": "West", "revenue": 68.99},
        {"region": "East", "revenue": 41.50},
        {"region": "South", "revenue": 23.96},
    ]
    trace = {
        "operation": "groupby_sum",
        "group_by": "region",
        "metric": "revenue",
        "sort_direction": "desc",
        "rows_returned": 4,
    }
    evaluation = {"status": "passed", "checks": {"table_matches_source_data": True}}
    chart = {
        "type": chart_type,
        "title": "Revenue by region",
        "x_key": "region",
        "y_key": "revenue",
        "data": deepcopy(table),
    }
    if chart_type == "scatter":
        chart.update({"x_key": "quantity", "y_key": "revenue", "data": [
            {"quantity": 1, "revenue": 10},
            {"quantity": 2, "revenue": 20},
            {"quantity": 3, "revenue": 15},
        ]})
    if chart_type == "line":
        chart.update({"x_key": "period", "data": [
            {"period": "2026-01", "revenue": 43.24},
            {"period": "2026-02", "revenue": 86.48},
            {"period": "2026-03", "revenue": 114.98},
        ]})

    analysis = {
        "analysis_id": analysis_id,
        "dataset_id": dataset_id,
        "question": question,
        "evaluation": deepcopy(evaluation),
        "answer": "North has the highest total revenue with 110.25.",
        "table": deepcopy(table),
        "chart": chart,
        "calculation_trace": deepcopy(trace),
    }
    report = {
        "analysis_id": analysis_id,
        "dataset_id": dataset_id,
        "question": question,
        "analysis_type": "groupby_aggregation_desc",
        "insight_status": "reviewed_not_published",
        "insight_draft": {
            "headline": "North Region Leads in Revenue Among All Regions",
            "observation": "North has the highest regional revenue of 110.25.",
            "business_implication": "Marketing efforts might help, but profit is unknown.",
            "limitations": ["Profit and market size are unknown."],
            "follow_up_questions": ["What are costs by region?"],
        },
        "evidence": {
            "E1": {"type": "verified_calculation_trace", "data": deepcopy(trace)},
            "E2": {
                "type": "verified_supporting_table",
                "rows": deepcopy(table),
                "rows_in_result": len(table),
                "rows_included": len(table),
            },
        },
        "calculation_evaluation": deepcopy(evaluation),
        "claim_verification": {
            "status": "passed",
            "verified_facts": [{"statement": "North ranks first with 110.25", "evidence_id": "E2"}],
            "rejected_claims": [],
        },
        "narrative_review": {
            "status": "qualified",
            "publication_ready": False,
            "sections": [
                {"section": "headline", "verdict": "supported", "reason": "Matches E2", "evidence_ids": ["E2"]},
                {"section": "observation", "verdict": "supported", "reason": "Matches E2", "evidence_ids": ["E2"]},
                {"section": "business_implication", "verdict": "hypothesis", "reason": "Costs unknown", "evidence_ids": ["E2"], "suggested_rewrite": "Investigate profitability."},
            ],
        },
        "evidence_coverage": {
            "status": "qualified",
            "calculation_verified": True,
            "structured_claims": {"total": 1, "supported": 1, "rejected": 0},
            "narrative_sections": {"total": 3, "reviewed": 3, "supported": 2, "hypothesis": 1, "unsupported": 0},
            "supporting_table": {"included_rows": 4, "total_rows": 4, "truncated": False},
            "available_evidence_ids": ["E1", "E2"],
            "gaps": ["1 narrative section is a hypothesis."],
            "limitations": ["Not a statistical confidence score."],
        },
    }
    saved_report = {
        "report_id": report_id,
        "analysis_id": analysis_id,
        "dataset_id": dataset_id,
        "question": question,
        "title": report["insight_draft"]["headline"],
        "insight_status": report["insight_status"],
        "review_status": "qualified",
        "created_at": "2026-11-23T10:33:06+00:00",
        "report": report,
    }
    saved_analysis = {
        "analysis_id": analysis_id,
        "dataset_id": dataset_id,
        "question": question,
        "evaluation_status": "passed",
        "analysis": analysis,
    }
    return saved_report, saved_analysis


def assert_pdf(data):
    assert isinstance(data, bytes)
    assert data.startswith(b"%PDF-")
    assert len(data) > 3000
    assert b"%%EOF" in data[-128:]


@pytest.mark.parametrize("chart_type", ["bar", "line", "scatter", "histogram"])
def test_saved_chart_types_export_to_pdf(chart_type):
    report, analysis = make_saved_records(chart_type)
    assert_pdf(build_saved_report_pdf(report, analysis))


def test_report_without_chart_still_exports():
    report, analysis = make_saved_records()
    analysis["analysis"]["chart"] = None
    assert_pdf(build_saved_report_pdf(report, analysis))


def test_long_report_and_table_export():
    report, analysis = make_saved_records()
    table = analysis["analysis"]["table"]
    for i in range(60):
        table.append({"region": f"Other {i}", "revenue": i * 1.25})
    report["report"]["evidence"]["E2"]["rows_in_result"] = len(table)
    report["report"]["insight_draft"]["limitations"] *= 15
    assert_pdf(build_saved_report_pdf(report, analysis))


def test_html_special_characters_are_safely_escaped():
    report, analysis = make_saved_records()
    report["report"]["insight_draft"]["observation"] = '<script>alert("unsafe")</script> & <test>'
    assert_pdf(build_saved_report_pdf(report, analysis))


def test_mismatched_analysis_id_is_rejected():
    report, analysis = make_saved_records()
    report["analysis_id"] = uuid4().hex
    with pytest.raises(ValueError, match="different analysis"):
        build_saved_report_pdf(report, analysis)


def test_unverified_calculation_is_rejected():
    report, analysis = make_saved_records()
    analysis["analysis"]["evaluation"]["status"] = "failed"
    with pytest.raises(ValueError, match="verification"):
        build_saved_report_pdf(report, analysis)


def test_changed_evidence_trace_is_rejected():
    report, analysis = make_saved_records()
    report["report"]["evidence"]["E1"]["data"]["rows_returned"] = 99
    with pytest.raises(ValueError, match="trace"):
        build_saved_report_pdf(report, analysis)


def test_changed_supporting_table_is_rejected():
    report, analysis = make_saved_records()
    report["report"]["evidence"]["E2"]["rows"][0]["revenue"] = 999
    with pytest.raises(ValueError, match="supporting table"):
        build_saved_report_pdf(report, analysis)


def test_published_report_is_rejected():
    report, analysis = make_saved_records()
    report["report"]["narrative_review"]["publication_ready"] = True
    with pytest.raises(ValueError, match="unpublished"):
        build_saved_report_pdf(report, analysis)


def test_pdf_endpoint_returns_attachment(monkeypatch):
    report, analysis = make_saved_records()
    monkeypatch.setattr(routes_reports, "get_saved_report", lambda _id: deepcopy(report))
    monkeypatch.setattr(routes_reports, "get_saved_analysis", lambda _id: deepcopy(analysis))
    client = TestClient(app)
    response = client.get(f"/api/analysis/reports/{report['report_id']}/export/pdf")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/pdf")
    assert "attachment;" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "private, no-store"
    assert_pdf(response.content)


def test_pdf_endpoint_rejects_invalid_id():
    client = TestClient(app)
    response = client.get("/api/analysis/reports/not-a-valid-id/export/pdf")
    assert response.status_code == 422


def test_pdf_endpoint_missing_report_is_404(monkeypatch):
    def missing(_id):
        raise FileNotFoundError("Not found")
    monkeypatch.setattr(routes_reports, "get_saved_report", missing)
    client = TestClient(app)
    response = client.get(f"/api/analysis/reports/{uuid4().hex}/export/pdf")
    assert response.status_code == 404


def test_pdf_endpoint_rejects_mismatched_analysis(monkeypatch):
    report, analysis = make_saved_records()
    analysis["analysis_id"] = uuid4().hex
    monkeypatch.setattr(routes_reports, "get_saved_report", lambda _id: deepcopy(report))
    monkeypatch.setattr(routes_reports, "get_saved_analysis", lambda _id: deepcopy(analysis))
    client = TestClient(app)
    response = client.get(f"/api/analysis/reports/{report['report_id']}/export/pdf")
    assert response.status_code == 409
