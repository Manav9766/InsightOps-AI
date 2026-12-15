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

That guard checks for the specific unsupported-unit failure. It does not make every prose statement correct or replace review for consequential decisions.

## Demonstration

1. Open the app and upload the included synthetic CSV.
2. Select **Rule-based** and ask which region generated the highest revenue. This path needs no paid calls.
3. Compare North's **110.25** with the values in rows 4 and 8 (49.00 + 61.25).
4. For the AI engineering walkthrough, open the validation and narrative regression tests. The paid AI path is separate from the no-key recording. Do not present mocked tests as a fresh live model run.
