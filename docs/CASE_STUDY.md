# Case study: The right number can still produce the wrong statement

## Problem

Spreadsheet questions often mix two different jobs: interpreting a request and doing arithmetic. An AI-generated sentence can sound convincing even if it invents a detail. InsightOps AI separates the two jobs so results can be inspected and the final wording can be checked against the evidence.

## Implementation

- React sends a question for a CSV profiled by FastAPI. The AI planner proposes a typed operation on known columns; validation rejects unsupported operations and columns before pandas runs.
- The deterministic engine returns numerical results and a calculation trace. The AI path independently checks computations and structured claims before the narrative is reviewed and saved.
- SQLite persists analysis history and reviewed business reports. HTML/PDF rendering uses the saved results rather than rerunning the model.
- The release adds a single-operator access boundary, bounded CSV ingestion, same-origin serving, and one-container deployment with persistent data.

## A real debugging example

In a browser test, North correctly came back at **110.25**, but the narrative added a dollar sign even though the dataset had no currency metadata. The model reviewer still approved it. The fix was a Python check that flags currency-bearing text when verified evidence does not establish a currency. It leaves the computed value alone. [Regression tests](../backend/tests/test_narrative_review.py) cover both the unsupported dollar sign and the documented CAD case.

The final release also checks the exported document: flagged prose stays out of the executive summary and appears only in a clearly labeled review log. The verified number remains on the first page. That guard checks for the specific unsupported-unit failure. It does not make every prose statement correct or replace review for consequential decisions.

## What I verified

- The app recovered the same synthetic upload and saved report after a real Render service restart. The public cloud install uses protected access, a private Supabase bucket, and Postgres.
- The downloadable [sample PDF](media/InsightOps-AI-Sample-Verification-Report.pdf) was rendered by the actual app against simulated model output. It preserves the computed 110.25 and the unsupported-currency warning.
- Local workflow tests substitute only the model responses, then exercise FastAPI validation, pandas execution, independent verification, persistence, and both exports. The separate browser walkthrough confirms the controls work from the user's entry point.
- The hosted demo leaves paid model calls disabled. It shows the rule-based workflow without a key; enabling the live AI planner requires a server-side key and a separate live-provider check.

## Demonstration

1. Open the app and upload the included synthetic CSV.
2. Use the default **Rule-based** planner and ask which region generated the highest revenue. This path needs no paid calls.
3. Compare North's **110.25** with the values in rows 4 and 8 (49.00 + 61.25).
4. For the AI engineering walkthrough, open the validation and narrative regression tests. The paid AI path is separate from the no-key recording. Do not present mocked tests as a fresh live model run.
