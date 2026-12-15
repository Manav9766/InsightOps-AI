"""Render saved InsightOps AI report snapshots as standalone, offline HTML."""
import json
import math
from html import escape

from app.services.report_presentation import safe_narrative_summary


def _text(value):
    return escape("—" if value is None else str(value), quote=True)


def _number(value):
    if isinstance(value, bool):
        return None
    try:
        n = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return n if math.isfinite(n) else None


def _items(values):
    if not isinstance(values, list) or not values:
        return '<p class="muted">None recorded.</p>'
    return '<ul>' + ''.join(f'<li>{_text(item)}</li>' for item in values) + '</ul>'


def _table(rows):
    if not isinstance(rows, list) or not rows:
        return '<p class="muted">No supporting table available.</p>'
    valid = [r for r in rows if isinstance(r, dict)]
    if not valid:
        return '<p class="muted">No structured table rows available.</p>'
    columns = list(dict.fromkeys(k for row in valid for k in row))
    if not columns:
        return '<p class="muted">No table columns available.</p>'
    shown = valid[:100]
    headers = ''.join(f'<th scope="col">{_text(k)}</th>' for k in columns)
    body = ''.join('<tr>' + ''.join(f'<td>{_text(row.get(k))}</td>' for k in columns) + '</tr>' for row in shown)
    note = (f'<p class="muted">Showing {len(shown)} of {len(valid)} rows; '
            'the table is truncated in this HTML preview.</p>' if len(valid) > len(shown) else '')
    return f'<div class="table-scroll"><table><thead><tr>{headers}</tr></thead><tbody>{body}</tbody></table></div>{note}'


def _chart_svg(chart):
    if not isinstance(chart, dict):
        return '<p class="muted">No chart was saved for this analysis.</p>'
    chart_type = chart.get('type')
    if chart_type not in {'bar', 'line', 'scatter', 'histogram'}:
        return '<p class="muted">No offline chart available for this chart type.</p>'
    rows = chart.get('data')
    x_key, y_key = chart.get('x_key'), chart.get('y_key')
    if not isinstance(rows, list) or not isinstance(x_key, str) or not isinstance(y_key, str):
        return '<p class="muted">Saved chart data is unavailable.</p>'
    points = []
    for row in rows:
        if isinstance(row, dict) and (y := _number(row.get(y_key))) is not None:
            x = row.get(x_key)
            if chart_type == 'scatter' and _number(x) is None:
                continue
            points.append((x, y))
    if not points:
        return '<p class="muted">Saved chart has no valid numeric values.</p>'
    total = len(points)
    points = points[:40]
    width, height, left, right, top, bottom = 960, 375, 74, 24, 30, 70
    plot_w = width - left - right
    plot_h = height - top - bottom
    y_min = min(0.0, *(y for _, y in points))
    y_max = max(0.0, *(y for _, y in points))
    if y_min == y_max:
        y_max = y_min + 1
    def py(y):
        return top + (y_max - y) / (y_max - y_min) * plot_h
    zero = py(0)
    parts = [f'<svg class="chart" viewBox="0 0 {width} {height}" role="img" aria-label="{_text(chart.get("title") or "Saved analysis chart")}">']
    for i in range(5):
        value = y_min + (y_max - y_min) * i / 4
        yy = py(value)
        parts.append(f'<line x1="{left}" y1="{yy:.2f}" x2="{width-right}" y2="{yy:.2f}" stroke="#334155" stroke-dasharray="4 5"/>')
        parts.append(f'<text x="{left-10}" y="{yy+5:.2f}" fill="#b8c7d9" font-size="13" text-anchor="end">{_text(f"{value:,.2f}")}</text>')
    parts.append(f'<line x1="{left}" y1="{zero:.2f}" x2="{width-right}" y2="{zero:.2f}" stroke="#94a3b8"/>')
    count = len(points)
    if chart_type == 'scatter':
        x_vals = [_number(x) for x, _ in points]
        low, high = min(x_vals), max(x_vals)
        if low == high:
            low -= 0.5
            high += 0.5
        coords = [(left + (xv-low)/(high-low)*plot_w, py(y)) for xv, (_, y) in zip(x_vals, points)]
        for xv, (x, y), (px, yy) in zip(x_vals, points, coords):
            parts.append(f'<circle cx="{px:.2f}" cy="{yy:.2f}" r="6" fill="#60a5fa"><title>{_text(x_key)}: {_text(x)}; {_text(y_key)}: {_text(y)}</title></circle>')
        for i in range(5):
            tick = low+(high-low)*i/4
            xx = left + i*plot_w/4
            parts.append(f'<text x="{xx:.2f}" y="{height-28}" fill="#b8c7d9" font-size="13" text-anchor="middle">{_text(f"{tick:.2f}")}</text>')
    else:
        coords = [(left + plot_w * (i + 0.5)/count, py(y)) for i, (_, y) in enumerate(points)]
        if chart_type == 'line':
            series = ' '.join(f'{x:.2f},{y:.2f}' for x, y in coords)
            parts.append(f'<polyline points="{series}" fill="none" stroke="#60a5fa" stroke-width="3"/>')
            for (label, val), (xx, yy) in zip(points, coords):
                parts.append(f'<circle cx="{xx:.2f}" cy="{yy:.2f}" r="5" fill="#60a5fa"><title>{_text(label)}: {_text(val)}</title></circle>')
        else:
            bar_w = min(70, plot_w/count*0.75)
            for (label, val), (xx, yy) in zip(points, coords):
                rect_y, rect_h = min(yy, zero), max(abs(zero-yy), 1)
                parts.append(f'<rect x="{xx-bar_w/2:.2f}" y="{rect_y:.2f}" width="{bar_w:.2f}" height="{rect_h:.2f}" fill="#60a5fa"><title>{_text(label)}: {_text(val)}</title></rect>')
        every = max(1, math.ceil(count / 10))
        for i, ((label, _), (xx, _)) in enumerate(zip(points, coords)):
            if i % every == 0:
                text = str(label)
                label_short = text[:13] + '…' if len(text) > 14 else text
                parts.append(f'<text x="{xx:.2f}" y="{height-28}" fill="#b8c7d9" font-size="12" text-anchor="middle">{_text(label_short)}</text>')
    parts.append('</svg>')
    note = f'<p class="muted">Chart displays the first 40 of {total} plotted values; see supporting table for available details.</p>' if total > 40 else ''
    return '<div class="chart-wrap">' + ''.join(parts) + '</div>' + note


def render_saved_report_html(saved_report: dict, saved_analysis: dict) -> str:
    """Produce self-contained HTML from server-persisted review and analysis."""
    review = saved_report['report']
    analysis = saved_analysis['analysis']
    if (saved_report['analysis_id'] != saved_analysis['analysis_id'] or
            review.get('analysis_id') != saved_report['analysis_id']):
        raise ValueError('Saved report and analysis IDs do not match.')
    if analysis.get('evaluation', {}).get('status') != 'passed':
        raise ValueError('The associated calculation is not verified.')
    draft = review.get('insight_draft') or {}
    calc = review.get('calculation_evaluation') or {}
    claims = review.get('claim_verification') or {}
    narrative = review.get('narrative_review') or {}
    coverage = review.get('evidence_coverage') or {}
    facts = claims.get('verified_facts') or []
    sections = {s.get('section'): s for s in narrative.get('sections', []) if isinstance(s, dict)}
    safe_summary = safe_narrative_summary(review, saved_report.get('insight_status'))
    title = (saved_report.get('title') or 'Untitled business report') if safe_summary else 'Verified analysis and narrative review'
    summary_title = 'Executive summary (AI-generated)' if safe_summary else 'AI narrative withheld'
    summary = draft.get('observation') if safe_summary else (
        'The draft did not pass verification and is not presented as a business conclusion. '
        'The original text is shown only in the review log below.'
    )
    review_heading = 'AI-reviewed narrative' if safe_summary else 'Narrative review log (unapproved source text)'
    fact_html = ''.join(f'<li>{_text(f.get("statement"))} <span class="muted">(Evidence: {_text(f.get("evidence_id"))})</span></li>' for f in facts if isinstance(f, dict)) or '<li>No structured facts independently confirmed.</li>'
    parts = []
    for key, heading in [('headline', 'Headline'), ('observation', 'Observation'), ('business_implication', 'Business implication')]:
        section = sections.get(key) or {}
        verdict = section.get('verdict', 'not reviewed')
        extra = ''
        if verdict == 'hypothesis':
            extra = '<p class="warning">This is a hypothesis, not an established business fact.</p>'
        rewrite = section.get('suggested_rewrite')
        if rewrite:
            extra += f'<p class="muted"><strong>Suggested wording (not independently reverified):</strong> {_text(rewrite)}</p>'
        parts.append(f'<article class="section"><h3>{heading} <span class="pill">{_text(verdict)}</span></h3><p>{_text(draft.get(key))}</p>{extra}<p class="muted">Review rationale: {_text(section.get("reason"))}</p></article>')
    source_table = analysis.get('table')
    if not isinstance(source_table, list):
        source_table = (review.get('evidence', {}).get('E2') or {}).get('rows')
    source_table = source_table if isinstance(source_table, list) else []
    trace = json.dumps(analysis.get('calculation_trace') or {}, indent=2, ensure_ascii=False, allow_nan=False)
    coverage_text = ('Calculation: ' + str(calc.get('status', 'unknown')) + ' • Claims: ' + str(claims.get('status', 'unknown')) + ' • Narrative: ' + str(narrative.get('status', 'unknown')) + ' • Evidence coverage: ' + str(coverage.get('status', 'unknown')))
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; object-src 'none'">
<title>{_text(title)} | InsightOps AI</title>
<style>
:root {{ color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ background:#0b1220; color:#e2e8f0; font:15px/1.6 system-ui,Segoe UI,sans-serif; margin:0; }}
main {{ max-width:1050px; margin:auto; padding:42px 24px 90px; }}
h1 {{ font-size:2.1rem; line-height:1.2; margin:10px 0 14px; }}
h2 {{ margin-top:40px; font-size:1.35rem; }}
h3 {{ font-size:1.05rem; }}
.brand {{ color:#93c5fd; letter-spacing:.13em; text-transform:uppercase; font-size:.78rem; font-weight:700; }}
.section,.notice {{ border:1px solid #334155; background:#152236; border-radius:12px; padding:18px 22px; margin:16px 0; }}
.notice {{ border-left:4px solid #f59e0b; }}
.muted {{ color:#b8c7d9; }}
.warning {{ color:#fbbf24; font-weight:650; }}
.pill {{ display:inline-block; font-size:.74rem; font-weight:600; background:#283750; border-radius:100px; padding:3px 10px; vertical-align:middle; margin-left:6px; }}
.meta {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(205px,1fr)); gap:9px; }}
.meta p {{ margin:2px 0; overflow-wrap:anywhere; }}
.table-scroll {{ overflow-x:auto; }}
table {{ width:100%; border-collapse:collapse; font-size:.9rem; }}
th,td {{ padding:9px 12px; border:1px solid #334155; text-align:left; }}
th {{ background:#1e2c40; }}
.chart-wrap {{ border:1px solid #334155; border-radius:12px; background:#111c2c; padding:10px; }}
.chart {{ display:block; width:100%; height:auto; }}
pre {{ white-space:pre-wrap; overflow-wrap:anywhere; padding:18px; background:#07111d; border-radius:10px; font-size:.83rem; }}
li {{ margin:5px 0; }}
@media print {{ :root{{color-scheme:light;}} body{{color:#172033;background:white;}} main{{padding:12px;}} .section,.notice{{background:white;border-color:#ccd5df;break-inside:avoid;}} .muted{{color:#455468;}} th{{background:#e8eef4;}} th,td{{border-color:#aebccd;}} .chart-wrap{{background:#111c2c;break-inside:avoid;}} pre{{color:#162033;background:#f1f5f9;}} }}
</style>
</head>
<body>
<main>
<p class="brand">InsightOps AI · Evidence-grounded intelligence</p>
<h1>{_text(title)}</h1>
<div class="notice"><strong>Unpublished draft — for private review only.</strong> This export does not constitute approval for publication. AI-assisted judgments are not independent factual proof.</div>
<div class="section meta">
<p><strong>Question</strong><br>{_text(saved_report.get('question'))}</p>
<p><strong>Created</strong><br>{_text(saved_report.get('created_at'))} (UTC)</p>
<p><strong>Report ID</strong><br>{_text(saved_report.get('report_id'))}</p>
<p><strong>Analysis ID</strong><br>{_text(saved_report.get('analysis_id'))}</p>
<p><strong>Report status</strong><br>{_text(saved_report.get('insight_status'))}</p>
<p><strong>Narrative review</strong><br>{_text(saved_report.get('review_status'))}</p>
</div>
<h2>{_text(summary_title)}</h2>
<p>{_text(summary)}</p>
<h2>Computed answer</h2>
<p>{_text(analysis.get('answer'))}</p>
<h2>Verification overview</h2>
<div class="section"><p>{_text(coverage_text)}</p><p class="muted">Verification applies to structured calculations and explicit factual claims. Narrative classifications are AI-assisted.</p></div>
<h2>Chart from saved analysis</h2>
<h3>{_text((analysis.get('chart') or {}).get('title'))}</h3>
{_chart_svg(analysis.get('chart'))}
<h2>Verified numerical findings</h2>
<ul>{fact_html}</ul>
<h2>{_text(review_heading)}</h2>
{''.join(parts)}
<h2>Supporting calculation table</h2>
{_table(source_table)}
<h2>Limitations</h2>
{_items(draft.get('limitations'))}
<h2>Evidence gaps and cautions</h2>
{_items(coverage.get('gaps'))}
<h2>Follow-up questions</h2>
{_items(draft.get('follow_up_questions'))}
<h2>Calculation trace</h2>
<pre>{_text(trace)}</pre>
<p class="muted">Generated from saved analysis and saved review records. No AI model or dataset computation was rerun during export.</p>
</main>
</body>
</html>'''
