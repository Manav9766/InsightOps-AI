from copy import deepcopy
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.api import routes_reports
from app.main import app
from app.services.html_report_service import render_saved_report_html


@pytest.fixture
def records():
    report_id, analysis_id = uuid4().hex, uuid4().hex
    analysis = {
        "analysis_id": analysis_id,
        "analysis": {
            "evaluation": {"status": "passed"},
            "answer": "North has the highest revenue with 110.25.",
            "table": [
                {"region": "North", "revenue": 110.25},
                {"region": "West", "revenue": 68.99},
            ],
            "chart": {
                "type": "bar",
                "title": "Total revenue by region",
                "x_key": "region",
                "y_key": "revenue",
                "data": [
                    {"region": "North", "revenue": 110.25},
                    {"region": "West", "revenue": 68.99},
                ],
            },
            "calculation_trace": {"operation": "groupby_sum"},
        },
    }
    report = {
        "report_id": report_id,
        "analysis_id": analysis_id,
        "dataset_id": str(uuid4()),
        "question": "Which region has the highest revenue?",
        "title": "North Region Leads Revenue",
        "created_at": "2026-11-23T12:00:00+00:00",
        "insight_status": "reviewed_not_published",
        "review_status": "qualified",
        "report": {
            "analysis_id": analysis_id,
            "insight_draft": {
                "headline": "North Region Leads Revenue",
                "observation": "North has the highest revenue.",
                "business_implication": "North may warrant further investigation.",
                "limitations": ["Profitability is unknown."],
                "follow_up_questions": ["How do regional costs compare?"],
            },
            "calculation_evaluation": {"status": "passed"},
            "claim_verification": {
                "status": "passed",
                "verified_facts": [
                    {
                        "statement": "North has the highest revenue: 110.25.",
                        "evidence_id": "E2",
                    }
                ],
            },
            "narrative_review": {
                "status": "qualified",
                "sections": [
                    {"section": "headline", "verdict": "supported", "reason": "E2 supports it."},
                    {"section": "observation", "verdict": "supported", "reason": "E2 supports it."},
                    {"section": "business_implication", "verdict": "hypothesis", "reason": "Missing profitability data."},
                ],
            },
            "evidence_coverage": {
                "status": "qualified",
                "gaps": ["Business implications require additional evidence."],
            },
        },
    }
    return report, analysis


def test_html_contains_saved_chart_table_and_verified_facts(records):
    report, analysis = records
    html = render_saved_report_html(report, analysis)
    assert "<!doctype html>" in html
    assert '<svg class="chart"' in html
    assert "110.25" in html
    assert "North Region Leads Revenue" in html
    assert "Verified numerical findings" in html
    assert "Calculation trace" in html
    assert "Unpublished draft" in html
    assert "This is a hypothesis" in html


def test_untrusted_text_is_html_escaped(records):
    report, analysis = deepcopy(records)
    report["title"] = "<script>alert(1)</script>"
    report["report"]["insight_draft"]["observation"] = '<img src=x onerror="evil()">'
    analysis["analysis"]["table"][0]["region"] = "<b>North</b>"
    analysis["analysis"]["chart"]["data"][0]["region"] = '<svg onload="evil()">'
    html = render_saved_report_html(report, analysis)
    assert "<script>" not in html
    assert '<img src=x onerror="evil()">' not in html
    assert "&lt;script&gt;" in html
    assert "&lt;b&gt;North&lt;/b&gt;" in html
    assert "&lt;svg onload=&quot;evil()&quot;&gt;" in html
    assert 'Content-Security-Policy' in html


@pytest.mark.parametrize("kind", ["bar", "line", "scatter", "histogram"])
def test_chart_formats_render_offline(records, kind):
    report, analysis = deepcopy(records)
    analysis["analysis"]["chart"]["type"] = kind
    if kind == "scatter":
        analysis["analysis"]["chart"]["data"] = [
            {"region": 1, "revenue": 110.25},
            {"region": 2, "revenue": 68.99},
        ]
    html = render_saved_report_html(report, analysis)
    assert '<svg class="chart"' in html
    assert "<script" not in html
    assert "https://cdn" not in html


def test_missing_chart_does_not_invent_visualization(records):
    report, analysis = deepcopy(records)
    analysis["analysis"]["chart"] = None
    html = render_saved_report_html(report, analysis)
    assert "No chart was saved for this analysis" in html


def test_mismatched_analysis_id_is_rejected(records):
    report, analysis = deepcopy(records)
    analysis["analysis_id"] = uuid4().hex
    with pytest.raises(ValueError):
        render_saved_report_html(report, analysis)


def test_unverified_source_is_rejected(records):
    report, analysis = deepcopy(records)
    analysis["analysis"]["evaluation"]["status"] = "failed"
    with pytest.raises(ValueError):
        render_saved_report_html(report, analysis)


def test_download_endpoint_returns_attachment_without_reexecution(records, monkeypatch):
    report, analysis = records
    monkeypatch.setattr(routes_reports, "get_saved_report", lambda _id: report)
    monkeypatch.setattr(routes_reports, "get_saved_analysis", lambda _id: analysis)

    response = TestClient(app).get(
        f"/api/analysis/reports/{report['report_id']}/export/html"
    )
    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "attachment;" in response.headers["content-disposition"]
    assert "North Region Leads Revenue" in response.text
    assert "private" in response.headers["cache-control"]


def test_invalid_report_id_returns_422():
    response = TestClient(app).get(
        "/api/analysis/reports/not-a-valid-id/export/html"
    )
    assert response.status_code == 422
