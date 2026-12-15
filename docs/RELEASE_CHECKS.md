# Recruiter release checks

| Check | Result and evidence |
| --- | --- |
| Upload and profile | Actual browser uploads the included synthetic CSV and displays its profile. Invalid and oversized uploads return controlled errors. |
| End-to-end analysis | Both the rule-based flow and the AI-planned flow return North at 110.25. In the repeatable test, only the model SDK responses are simulated. |
| Evidence checks | Real planner validation, pandas execution, calculation evaluation and structured claim checks run. The unsupported currency claim is flagged even when the model reviewer says it is supported. |
| Export and reopen | In the real browser the saved report reopens after reload and downloads standalone HTML and PDF files. The unapproved wording stays out of both summaries and remains visible in the review log. |
| Hosted persistence | A synthetic CSV, history record and reviewed report remained available across a Render restart; HTML and PDF exports also reopened. |
| Access boundaries | The hosted UI and API require the operator login. The cloud CSV bucket is private. The test suite covers absent auth, wrong credentials, disallowed cross-origin writes, and upload limits. |
| Desktop and mobile | Browser testing covered a desktop layout and a 390 px mobile viewport; the mobile page had no page-wide horizontal overflow. |
| Dependencies | npm and Python dependency audits reported no known advisories at the time of the release check. Re-run for newer advisories. |
| Continuous integration | GitHub Actions runs backend tests with a fresh PostgreSQL test service, frontend lint/build, and a container smoke test. |

The hosted app does not use a paid model key. The test and captioned recording isolate the SDK boundary without replacing the actual computation or verification code. An external model call and model quality were not part of the no-cost release check.
