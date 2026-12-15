"""Test the real workflow with provider responses stubbed at the SDK boundary."""
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

from app.main import create_app
from app.models.analysis_plan import LLMAnalysisPlan
from app.models.insight_schema import InsightDraft
from app.models.narrative_review_schema import NarrativeReviewResult
from app.services import analysis_history_service, file_service, insight_service, llm_planning_service, narrative_review_service

SAMPLE = Path(__file__).resolve().parents[2] / "sample_sales.csv"
QUESTION = "Which region generated the highest revenue?"


class FixtureOpenAI:
    """No outbound provider traffic. The real validation and analytics remain enabled."""

    def __init__(self, **unused):
        self.responses = self

    def parse(self, *, text_format, **unused):
        if text_format is LLMAnalysisPlan:
            output = text_format(
                analysis_type="groupby_aggregation_desc",
                metric_columns=["revenue"],
                group_column="region",
                date_column=None,
                steps=["Group by region", "Sum revenue", "Sort descending"],
                supported=True,
                explanation="Compare regional revenue totals.",
            )
        elif text_format is InsightDraft:
            output = text_format(
                headline="North leads the sample",
                observation="North has the highest revenue at $110.25.",
                business_implication="Consider reviewing the inputs behind this result.",
                evidence_ids=["E2"],
                limitations=["No currency is documented."],
                follow_up_questions=["Does this pattern hold across months?"],
                factual_claims=[dict(
                    kind="group_extreme", metric="revenue", dimension="region",
                    member="North", rank="highest", value=110.25, evidence_id="E2",
                )],
            )
        elif text_format is NarrativeReviewResult:
            output = text_format(sections=[
                dict(section=section, verdict="supported", reason="Model approved.",
                     evidence_ids=["E2"], suggested_rewrite="")
                for section in ("headline", "observation", "business_implication")
            ])
        else:
            raise AssertionError(f"Unexpected model format: {text_format}")
        return SimpleNamespace(output_parsed=output)


def configure_fixture(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "test-fixture-do-not-send")
    monkeypatch.setenv("INSIGHTOPS_STORAGE_BACKEND", "local")
    monkeypatch.setattr(file_service, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(analysis_history_service, "DEFAULT_DB_PATH", tmp_path / "test.db")
    for module in (llm_planning_service, insight_service, narrative_review_service):
        monkeypatch.setattr(module, "OpenAI", FixtureOpenAI)


def test_verified_recruiter_workflow(monkeypatch, tmp_path):
    configure_fixture(monkeypatch, tmp_path)
    client = TestClient(create_app())
    assert client.get("/api/capabilities").json() == {"ai_planner": True}
    with SAMPLE.open("rb") as source:
        uploaded = client.post("/api/upload/csv", files={"file": ("sample_sales.csv", source, "text/csv")})
    assert uploaded.status_code == 200, uploaded.text
    dataset = uploaded.json()["dataset"]
    execute = client.post("/api/analysis/execute", json={
        "dataset_id": dataset["dataset_id"], "question": QUESTION,
    })
    assert execute.status_code == 200, execute.text
    analysis = execute.json()
    assert analysis["evaluation"]["status"] == "passed"
    assert analysis["table"][0] == {"region": "North", "revenue": 110.25}
    analysis_id = analysis["analysis_id"]
    review = client.post("/api/analysis/insights/review", json={
        "dataset_id": dataset["dataset_id"], "question": QUESTION, "analysis_id": analysis_id,
    })
    assert review.status_code == 200, review.text
    report = review.json()
    assert report["claim_verification"]["status"] == "passed"
    assert report["narrative_review"]["status"] == "flagged"
    assert any(s["section"] == "observation" and s["verdict"] == "unsupported" for s in report["narrative_review"]["sections"])

    refreshed = TestClient(create_app())
    detail = refreshed.get(f"/api/analysis/history/{analysis_id}")
    assert detail.status_code == 200 and detail.json()["analysis"]["table"] == analysis["table"]
    report_path = f"/api/analysis/reports/{report['report_id']}"
    assert refreshed.get(report_path).status_code == 200
    html = refreshed.get(report_path + "/export/html")
    assert html.status_code == 200 and "110.25" in html.text
    summary, audit = html.text.split("Narrative review log (unapproved source text)", maxsplit=1)
    assert "AI narrative withheld" in summary and "$110.25" not in summary
    assert "$110.25" in audit and "unsupported" in audit
    pdf = refreshed.get(report_path + "/export/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")


def test_capabilities_without_key_defaults_to_no_ai(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert TestClient(create_app()).get("/api/capabilities").json() == {"ai_planner": False}
