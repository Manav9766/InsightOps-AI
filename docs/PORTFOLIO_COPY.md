# InsightOps AI portfolio copy

## Résumé

**InsightOps AI | Independent software project | Python, FastAPI, pandas, React, SQLite**

- Built a full-stack CSV analytics app that converts plain-language questions into validated analysis plans and executes calculations in pandas.
- Added independent computation checks, evidence-grounded insight review, and regression tests for unsupported claims, including an invented currency unit despite correct arithmetic.
- Deployed an operator-protected Docker app on Render with Supabase Postgres and private file storage; verified uploaded data and report exports after a service restart.

For a backend application, lead with validation, persistence, and the Docker release. For a GenAI application, lead with the typed plan, deterministic calculations, and narrative regression.

## LinkedIn Projects

**InsightOps AI | Evidence-checked CSV analytics**
I built a FastAPI and React app that takes questions about a CSV and returns pandas-calculated answers. The AI planner proposes a typed plan; it doesn't do the arithmetic. One browser test surfaced a real edge case: the number was right, but the written summary added an unsupported currency. The project now checks that case against the evidence. The app includes saved reports, HTML/PDF exports, and a reproducible Docker setup.

**Project URL:** https://github.com/Manav9766/InsightOps-AI

In Featured, use the captioned walkthrough and engineering case study. Describe this as an independent software project, not paid employment or marketplace distribution. The deployment is live but sign-in protected; the public artifacts make the work reviewable without sharing operator credentials.

## 30-second interview explanation

InsightOps turns questions about a CSV into checkable results. The model proposes a typed plan; pandas computes the result; the app verifies the calculation before reviewing and saving the written insight. A browser test surfaced a subtle bug: the arithmetic was right, but the model added a dollar sign the data never specified. I can walk you through the original test, the safeguard, and the regression that preserves documented CAD instead of stripping all units.

## Be ready to explain

- **Why not ask the model to calculate?** Explicit pandas operations are reproducible and can be checked independently against the CSV.
- **What persists?** Local runs use SQLite and local files; the hosted app keeps CSVs in a private Supabase bucket and completed history/reports in Postgres. In-flight review state can expire.
- **What's not production-scale?** There's one operator, no shared tenant workspace, bounded CSV uploads, and a free hosting tier that can sleep. The restored records and output checks were verified; do not claim uptime targets, active users, or accuracy guarantees for all prose.
