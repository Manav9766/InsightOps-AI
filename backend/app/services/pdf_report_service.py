"""P5-06: Generate a standalone, read-only PDF from already saved verified results.

Only saved data is used. No pandas execution, model calls, web assets or JS.
"""
from __future__ import annotations

from app.services.report_presentation import safe_narrative_summary

from io import BytesIO
import json
import math
from pathlib import Path
from html import escape as html_escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Flowable, Paragraph, SimpleDocTemplate,
    Spacer, Table, TableStyle, Preformatted,
)

NAVY = colors.HexColor("#0B1220")
INK = colors.HexColor("#1D2B40")
MUTED = colors.HexColor("#56647A")
BLUE = colors.HexColor("#2563EB")
PALE = colors.HexColor("#EAF1FF")
BORDER = colors.HexColor("#CFD8E5")
AMBER = colors.HexColor("#FFF3D6")
AMBER_INK = colors.HexColor("#8B5600")


def _font_family() -> tuple[str, str]:
    """Register an installed Unicode-capable TrueType font if available.

    Fonts are loaded locally on the machine generating the PDF; no font files
    are bundled or downloaded. Falls back to standard PDF fonts.
    """
    candidates = [
        ("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"),
        ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/segoeuib.ttf"),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        ("/Library/Fonts/Arial.ttf", "/Library/Fonts/Arial Bold.ttf"),
    ]
    for regular, bold in candidates:
        if Path(regular).is_file() and Path(bold).is_file():
            try:
                if "InsightRegular" not in pdfmetrics.getRegisteredFontNames():
                    pdfmetrics.registerFont(TTFont("InsightRegular", regular))
                    pdfmetrics.registerFont(TTFont("InsightBold", bold))
                    pdfmetrics.registerFontFamily(
                        "InsightRegular", normal="InsightRegular",
                        bold="InsightBold", italic="InsightRegular",
                        boldItalic="InsightBold",
                    )
                return "InsightRegular", "InsightBold"
            except Exception:  # fall back if fonts are corrupt/incompatible
                continue
    return "Helvetica", "Helvetica-Bold"


def _text(value: object) -> str:
    """Escape dynamic content before adding ReportLab Paragraph markup."""
    return html_escape(str(value if value is not None else ""), quote=True)


def _paragraph(value: object, style: ParagraphStyle) -> Paragraph:
    return Paragraph(_text(value).replace("\n", "<br/>"), style)


def _finite(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (ValueError, TypeError, OverflowError):
        return None
    return number if math.isfinite(number) else None


def _nice(value: object) -> str:
    if isinstance(value, float) and math.isfinite(value):
        return f"{value:,.4g}" if abs(value) >= 1_000_000 else f"{value:,.2f}".rstrip("0").rstrip(".")
    if value is None:
        return "-"
    return str(value)


def _validate_saved_data(saved_report: dict, saved_analysis: dict) -> tuple[dict, dict]:
    if not isinstance(saved_report, dict) or not isinstance(saved_analysis, dict):
        raise ValueError("Saved report or analysis is invalid.")
    report = saved_report.get("report")
    analysis = saved_analysis.get("analysis")
    if not isinstance(report, dict) or not isinstance(analysis, dict):
        raise ValueError("Missing saved report or analysis payload.")

    report_analysis_id = saved_report.get("analysis_id")
    if not report_analysis_id or report_analysis_id != saved_analysis.get("analysis_id"):
        raise ValueError("Saved report references a different analysis.")
    if report.get("analysis_id") != report_analysis_id:
        raise ValueError("Embedded report analysis ID does not match.")

    for field in ("dataset_id", "question"):
        if (saved_report.get(field) != saved_analysis.get(field)
                or report.get(field) != saved_analysis.get(field)):
            raise ValueError(f"Saved {field} does not match the analysis.")

    evaluation = analysis.get("evaluation")
    if (not isinstance(evaluation, dict) or evaluation.get("status") != "passed"
            or report.get("calculation_evaluation") != evaluation):
        raise ValueError("Independent calculation verification is not consistent.")

    evidence = report.get("evidence")
    if not isinstance(evidence, dict):
        raise ValueError("Report has no evidence object.")
    e1 = evidence.get("E1")
    if not isinstance(e1, dict) or e1.get("data") != analysis.get("calculation_trace"):
        raise ValueError("Saved calculation trace and evidence differ.")
    e2 = evidence.get("E2")
    if e2 is not None:
        table = analysis.get("table")
        if not isinstance(table, list) or not isinstance(e2, dict):
            raise ValueError("Saved supporting evidence is malformed.")
        rows = e2.get("rows")
        if (not isinstance(rows, list) or rows != table[:len(rows)]
                or e2.get("rows_in_result") != len(table)
                or e2.get("rows_included") != len(rows)):
            raise ValueError("Saved supporting table and evidence differ.")

    if report.get("insight_status") not in {"reviewed_not_published", "requires_revision"}:
        raise ValueError("Report is not a completed unpublished review.")
    narrative = report.get("narrative_review")
    if not isinstance(narrative, dict) or narrative.get("publication_ready") is not False:
        raise ValueError("Only unpublished report snapshots may be exported.")
    if not isinstance(report.get("insight_draft"), dict):
        raise ValueError("Saved report has no insight draft.")
    return report, analysis


class EvidenceChart(Flowable):
    """Pure-vector chart drawn with reportlab canvas, requiring no browser."""

    def __init__(self, chart: dict, width: float, height: float = 218):
        super().__init__()
        self.chart = chart
        self.width = width
        self.height = height
        self.regular, self.bold = _font_family()
        self.points_plotted = 0
        self.total_points = len(chart.get("data", [])) if isinstance(chart.get("data"), list) else 0

    def draw(self):
        c = self.canv
        chart = self.chart
        data = chart.get("data") or []
        chart_type = chart.get("type")
        xkey, ykey = chart.get("x_key"), chart.get("y_key")
        if not isinstance(data, list) or chart_type not in {"bar", "line", "scatter", "histogram"}:
            return

        cap = 200 if chart_type == "scatter" else (75 if chart_type == "line" else 20)
        points = [p for p in data[:cap] if isinstance(p, dict) and _finite(p.get(ykey)) is not None]
        if not points:
            return
        self.points_plotted = len(points)

        left, right, bottom, top = 48, 14, 39, 13
        plotw = self.width - left - right
        ploth = self.height - bottom - top
        c.setStrokeColor(BORDER)
        c.setLineWidth(0.55)
        c.setFont(self.regular, 7)
        c.setFillColor(MUTED)

        if chart_type == "scatter":
            pairs = [( _finite(p.get(xkey)), _finite(p.get(ykey))) for p in points]
            pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
            if not pairs:
                return
            xs, ys = zip(*pairs)
            xmin, xmax = min(xs), max(xs)
            ymin, ymax = min(ys), max(ys)
            if xmin == xmax: xmin, xmax = xmin - 0.5, xmax + 0.5
            if ymin == ymax: ymin, ymax = ymin - 0.5, ymax + 0.5
            for tick in range(5):
                y = bottom + ploth * tick / 4
                c.line(left, y, left + plotw, y)
                label = ymin + (ymax - ymin) * tick / 4
                c.drawRightString(left - 6, y - 2, _nice(label))
            c.setFillColor(BLUE)
            for x, y in pairs:
                px = left + (x - xmin) / (xmax - xmin) * plotw
                py = bottom + (y - ymin) / (ymax - ymin) * ploth
                c.circle(px, py, 2.8, stroke=0, fill=1)
            c.setFillColor(MUTED)
            c.drawString(left, 15, str(xkey)[:48])
            c.drawRightString(left + plotw, 15, str(ykey)[:48])
            return

        ys = [_finite(p.get(ykey)) for p in points]
        min_y, max_y = min(0.0, min(ys)), max(0.0, max(ys))
        if min_y == max_y: max_y += 1
        span = max_y - min_y
        base_y = bottom + (0 - min_y) / span * ploth
        for tick in range(5):
            y = bottom + ploth * tick / 4
            c.line(left, y, left + plotw, y)
            c.drawRightString(left - 6, y - 2, _nice(min_y + span * tick / 4))

        count = len(points)
        if chart_type in {"bar", "histogram"}:
            slot = plotw / count
            bw = max(1, slot * 0.66)
            c.setFillColor(BLUE)
            for i, (p, val) in enumerate(zip(points, ys)):
                x = left + i * slot + (slot - bw) / 2
                value_y = bottom + (val - min_y) / span * ploth
                c.rect(x, min(base_y, value_y), bw, max(1, abs(value_y - base_y)), stroke=0, fill=1)
            c.setFillColor(MUTED)
        else:
            c.setStrokeColor(BLUE)
            c.setLineWidth(1.8)
            last = None
            for i, yval in enumerate(ys):
                x = left + (plotw * i / max(1, count - 1))
                y = bottom + (yval - min_y) / span * ploth
                if last is not None:
                    c.line(last[0], last[1], x, y)
                c.circle(x, y, 2.2, stroke=1, fill=0)
                last = (x, y)
            c.setFillColor(MUTED)

        label_every = max(1, math.ceil(count / 7))
        for i in range(count):
            if i % label_every != 0 and i != count - 1:
                continue
            xpos = (left + (i + 0.5) * plotw / count
                    if chart_type != "line" else left + i * plotw / max(1, count - 1))
            label = str(points[i].get(xkey, ""))[:12]
            c.drawCentredString(xpos, bottom - 12, label)


def build_saved_report_pdf(saved_report: dict, saved_analysis: dict) -> bytes:
    """Return PDF bytes from two persisted records; never recomputes results."""
    report, analysis = _validate_saved_data(saved_report, saved_analysis)
    safe_summary = safe_narrative_summary(report, saved_report.get("insight_status"))
    title = (
        (report["insight_draft"].get("headline") or saved_report.get("title") or "Business insight report")
        if safe_summary else "Verified analysis and narrative review"
    )
    regular, bold = _font_family()
    output = BytesIO()
    doc = SimpleDocTemplate(
        output, pagesize=A4, rightMargin=43, leftMargin=43,
        topMargin=53, bottomMargin=49,
        title=str(title),
        author="InsightOps AI",
        subject="Evidence-grounded unpublished business intelligence draft",
        pageCompression=1,
    )
    page_width, page_height = A4
    usable = page_width - 86

    styles = {
        "title": ParagraphStyle("IO_Title", fontName=bold, fontSize=20, leading=25, textColor=NAVY, spaceAfter=10),
        "section": ParagraphStyle("IO_Section", fontName=bold, fontSize=12, leading=16, textColor=NAVY, spaceBefore=18, spaceAfter=8, keepWithNext=True),
        "body": ParagraphStyle("IO_Body", fontName=regular, fontSize=9, leading=14, textColor=INK, spaceAfter=8),
        "small": ParagraphStyle("IO_Small", fontName=regular, fontSize=7.7, leading=11, textColor=MUTED, spaceAfter=6),
        "bold": ParagraphStyle("IO_Bold", fontName=bold, fontSize=9.3, leading=14, textColor=INK, spaceAfter=6),
        "label": ParagraphStyle("IO_Label", fontName=bold, fontSize=8, leading=11, textColor=INK),
        "table": ParagraphStyle("IO_Table", fontName=regular, fontSize=7.6, leading=11, textColor=INK),
        "mono": ParagraphStyle("IO_Mono", fontName="Courier", fontSize=7.2, leading=9.8, textColor=INK),
    }

    def banner(text: str, bg: colors.Color = AMBER, fg: colors.Color = AMBER_INK):
        p = Paragraph(_text(text), ParagraphStyle("Banner", parent=styles["bold"], textColor=fg, spaceAfter=0))
        t = Table([[p]], colWidths=[usable], hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), bg),
            ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
            ("LEFTPADDING", (0, 0), (-1, -1), 12),
            ("RIGHTPADDING", (0, 0), (-1, -1), 12),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ]))
        return t

    def make_table(records: list[dict], max_rows: int = 25):
        if not records or not isinstance(records[0], dict):
            return [_paragraph("No supporting table is available.", styles["small"])]
        keys = list(records[0].keys())[:6]
        cell_width = usable / len(keys)
        rows = [[_paragraph(k, styles["label"]) for k in keys]]
        for record in records[:max_rows]:
            rows.append([_paragraph(_nice(record.get(k)), styles["table"]) for k in keys])
        table = Table(rows, colWidths=[cell_width] * len(keys), hAlign="LEFT", repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PALE),
            ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        result = [table]
        notes = []
        if len(records) > max_rows:
            notes.append(f"Showing first {max_rows} of {len(records)} saved rows.")
        if len(records[0]) > len(keys):
            notes.append(f"Showing first {len(keys)} columns of {len(records[0])}.")
        if notes:
            result += [Spacer(1, 5), _paragraph(" ".join(notes), styles["small"])]
        return result

    def section(label: str):
        story.append(_paragraph(label, styles["section"]))

    def item_list(items, empty="Not provided."):
        if not isinstance(items, list) or not items:
            story.append(_paragraph(empty, styles["small"]))
            return
        for item in items[:30]:
            story.append(_paragraph(f"- {item}", styles["body"]))
        if len(items) > 30:
            story.append(_paragraph(f"Showing first 30 of {len(items)} items.", styles["small"]))

    draft = report["insight_draft"]
    evaluation = report["calculation_evaluation"]
    claims = report.get("claim_verification") or {}
    review = report["narrative_review"]
    coverage = report.get("evidence_coverage") or {}
    story = []

    story.append(_paragraph("INSIGHTOPS AI  /  EVIDENCE-GROUNDED INTELLIGENCE", styles["small"]))
    story.append(_paragraph(title, styles["title"]))
    story.append(banner(
        "UNPUBLISHED DRAFT - PRIVATE REVIEW ONLY. "
        "This document is not approved for publication. "
        "AI-assisted narrative assessments are not independent factual proof."
    ))
    story.append(Spacer(1, 12))
    meta = [
        ("Question", saved_report.get("question")),
        ("Created (UTC)", saved_report.get("created_at")),
        ("Report status", report.get("insight_status")),
        ("Narrative review", review.get("status")),
        ("Report ID", saved_report.get("report_id")),
        ("Analysis ID", saved_report.get("analysis_id")),
    ]
    for key, value in meta:
        story.append(_paragraph(f"{key}: {value or '-'}", styles["small"]))

    if safe_summary:
        section("Executive summary (AI-generated)")
        story.append(_paragraph(draft.get("observation") or "No observation provided.", styles["body"]))
    else:
        section("AI narrative withheld")
        story.append(_paragraph(
            "The draft did not pass verification and is not presented as a business conclusion. "
            "The original text appears only in the review log below.", styles["body"]
        ))
    section("Computed answer")
    story.append(_paragraph(analysis.get("answer") or "Not available.", styles["body"]))
    section("Verification overview")
    story.append(_paragraph(
        "Independent calculation: " + str(evaluation.get("status", "unknown"))
        + "  |  Structured claims: " + str(claims.get("status", "unknown"))
        + "  |  AI narrative: " + str(review.get("status", "unknown"))
        + "  |  Evidence coverage: " + str(coverage.get("status", "unknown")),
        styles["body"]
    ))
    story.append(_paragraph(
        "Only structured calculations and explicit factual claims have deterministic checks. "
        "Narrative verdicts are model-assisted judgments and can be mistaken.", styles["small"]
    ))

    chart = analysis.get("chart")
    if isinstance(chart, dict) and chart.get("data"):
        section("Chart from saved analysis")
        story.append(_paragraph(chart.get("title") or "Saved visualization", styles["bold"]))
        chart_flowable = EvidenceChart(chart, usable)
        story.append(chart_flowable)
        total_points = len(chart.get("data") or [])
        cap = 200 if chart.get("type") == "scatter" else 75 if chart.get("type") == "line" else 20
        if total_points > cap:
            story.append(_paragraph(
                f"Chart displays the first {cap} of {total_points} saved data points. "
                "The supporting data has not been recomputed.", styles["small"]
            ))

    section("Supporting calculation table")
    table_data = analysis.get("table")
    story.extend(make_table(table_data if isinstance(table_data, list) else []))

    section("Verified numerical facts")
    if claims.get("status") != "passed":
        story.append(banner("Structured claim verification did not pass. Do not treat numerical claims as verified."))
    else:
        facts = claims.get("verified_facts") or []
        item_list([f"{f.get('statement', 'Verified fact')} [Evidence: {f.get('evidence_id', '-')}]" for f in facts], "No verified numerical facts recorded.")
    rejected = claims.get("rejected_claims") or []
    if rejected:
        section("Rejected or unsupported claims")
        item_list([f"{x.get('reason', 'Rejected')} (claim #{x.get('claim_index', '?')})" for x in rejected])

    section("AI-reviewed business narrative" if safe_summary else "Narrative review log (unapproved source text)")
    section_titles = {"headline": "Headline", "observation": "Observation", "business_implication": "Business implication"}
    for entry in review.get("sections") or []:
        if not isinstance(entry, dict):
            continue
        name = entry.get("section", "section")
        section_name = section_titles.get(name, str(name).replace("_", " ").title())
        verdict = str(entry.get("verdict", "unknown"))
        story.append(_paragraph(f"{section_name} - {verdict.upper()}", styles["bold"]))
        story.append(_paragraph(draft.get(name) or "Not provided.", styles["body"]))
        if verdict == "hypothesis":
            story.append(_paragraph("HYPOTHESIS: This implication is not an established business fact.", styles["small"]))
        if entry.get("reason"):
            story.append(_paragraph("Review rationale: " + str(entry["reason"]), styles["small"]))
        if entry.get("suggested_rewrite"):
            story.append(_paragraph("Suggested cautious wording (not independently verified): " + str(entry["suggested_rewrite"]), styles["small"]))
        if entry.get("evidence_ids"):
            story.append(_paragraph("Evidence: " + ", ".join(map(str, entry["evidence_ids"])), styles["small"]))

    section("Evidence coverage and caveats")
    story.append(_paragraph(
        "Independent calculation: " + ("Verified" if coverage.get("calculation_verified") else "Not verified"),
        styles["body"]
    ))
    structured = coverage.get("structured_claims") or {}
    narrative_count = coverage.get("narrative_sections") or {}
    if isinstance(structured, dict):
        story.append(_paragraph(
            "Structured factual claims: "
            + f"{structured.get('supported', 0)} of {structured.get('total', 0)} supported"
            + f"; {structured.get('rejected', 0)} rejected.", styles["body"]
        ))
    if isinstance(narrative_count, dict):
        story.append(_paragraph(
            "Narrative: "
            + f"{narrative_count.get('reviewed', 0)} of {narrative_count.get('total', 0)} sections reviewed; "
            + f"{narrative_count.get('supported', 0)} supported; "
            + f"{narrative_count.get('hypothesis', 0)} hypotheses; "
            + f"{narrative_count.get('unsupported', 0)} unsupported.", styles["body"]
        ))
    supporting = coverage.get("supporting_table")
    if isinstance(supporting, dict):
        story.append(_paragraph(
            f"Supporting table evidence: {supporting.get('included_rows', 0)} "
            f"of {supporting.get('total_rows', 0)} rows included in the AI evidence packet.",
            styles["body"]
        ))
    evidence_ids = coverage.get("available_evidence_ids") or []
    if isinstance(evidence_ids, list) and evidence_ids:
        story.append(_paragraph("Available evidence IDs: " + ", ".join(map(str, evidence_ids)), styles["small"]))
    gaps = coverage.get("gaps") or []
    if isinstance(gaps, list) and gaps:
        item_list(gaps)
    else:
        story.append(_paragraph("No additional coverage gaps reported.", styles["small"]))
    coverage_limitations = coverage.get("limitations") or []
    if isinstance(coverage_limitations, list) and coverage_limitations:
        item_list(coverage_limitations)

    section("Analysis limitations")
    item_list(draft.get("limitations"))
    section("Follow-up questions")
    item_list(draft.get("follow_up_questions"))

    section("Evidence provenance / calculation trace")
    story.append(_paragraph(
        "E1: verified calculation trace. E2 (where present): saved supporting table. "
        "No new model inference or dataset computation occurs during export.", styles["small"]
    ))
    trace = json.dumps(analysis.get("calculation_trace") or {}, ensure_ascii=True, indent=2)
    story.append(Preformatted(trace, styles["mono"], maxLineLength=74, splitChars=" ,"))

    def decorate(canvas, document):
        canvas.saveState()
        canvas.setStrokeColor(BORDER)
        canvas.line(43, page_height - 39, page_width - 43, page_height - 39)
        canvas.line(43, 36, page_width - 43, 36)
        canvas.setFont(regular, 7.4)
        canvas.setFillColor(MUTED)
        canvas.drawString(43, 24, "InsightOps AI  |  Unpublished draft - private review only")
        canvas.drawRightString(page_width - 43, 24, f"Page {document.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    data = output.getvalue()
    if not data.startswith(b"%PDF-"):
        raise RuntimeError("PDF generation failed.")
    return data
