# InsightOps AI

InsightOps AI turns CSV files into business answers you can check. Ask a question in the React interface, then see the pandas result and its calculation details. The optional AI planner translates the question into a validated plan; Python performs the arithmetic. The AI workflow can independently verify computed values, review written insights against evidence, and save an unpublished report for HTML or PDF export.

**Try it with the included sample:** “Which region generated the highest revenue?” North leads with **110.25**. The sample does not specify a currency.

## See it in action

[See the current workspace in action](docs/media/InsightOps-User-Walkthrough.mp4) · [Watch the longer technical walkthrough](docs/media/InsightOps-AI-Walkthrough.mp4) · [Open the sample PDF](docs/media/InsightOps-AI-Sample-Verification-Report.pdf) · [Read the engineering case study](docs/CASE_STUDY.md)

![The app computes North's revenue as 110.25 from a synthetic sales CSV](docs/media/analysis-preview.webp)

Both walkthroughs use synthetic data. The longer recording uses the earlier layout and labels simulated AI responses. Python performs the real calculations and review checks. The deployed app is operator-protected; the video and sample report do not require access to it.

## Run locally

Requires Python 3.12 and Node.js 24.

```bash
# Terminal 1
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

```bash
# Terminal 2, from the repository root
cd frontend
npm ci
npm run dev
```

Open the URL printed by Vite (normally http://localhost:5173). Click **Try sample CSV** and ask the sample question above. The rule-based planner is the default. No API key is needed. To enable the AI Planner button and reviewed narratives, set `OPENAI_API_KEY` on the server (or in the ignored `backend/.env`) before starting FastAPI. Only upload material you're authorized to process with a model provider.

## Data flow

```mermaid
flowchart LR
    A[React: upload and ask] --> B[FastAPI: profile the CSV]
    B --> C[AI or rule-based plan]
    C --> D[pandas: execute]
    D --> E[AI path: verify computations and structured claims]
    E --> F[Review narrative against evidence]
    F --> G[(SQLite: history and reviewed reports)]
    G --> H[HTML and PDF exports]
    D --> I[React results and charts]
```

## Test and deploy

- Backend: `cd backend && python -m pytest -q`
- Frontend: `cd frontend && npm run lint && npm run build`
- Containers, production access, storage, and release checks: [Deployment guide](docs/DEPLOYMENT.md)
- How the app caught an invented currency symbol: [Portfolio case study](docs/CASE_STUDY.md)

This is a single-operator portfolio release, not a multi-tenant service. Production requires a private login. By default it stores files and SQLite on one volume. An optional Supabase mode uses Postgres and private object storage on a stateless host such as Render. The release is not intended to scale horizontally. Deterministic checks verify supported computations and structured facts, not every possible statement in free-form prose.
