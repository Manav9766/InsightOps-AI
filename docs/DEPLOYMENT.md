# Deployment and release checks

InsightOps uses one container for the frontend and API, one process for the verified-analysis cache, and one writable persistent volume for CSVs and SQLite. Use a long-running container. For the local-storage deployment, give it a persistent disk; for ephemeral hosts use the Supabase mode below.

## Run the production image locally

Copy `.env.example` to `.env` and fill in the operator username and a unique, randomly generated password of at least 24 characters. Do not reuse the sample values in commands or share the credential. Keep `OPENAI_API_KEY` blank for rule-based demos.

```bash
docker compose up --build -d
curl --fail http://127.0.0.1:8000/health
curl --silent --output /dev/null --write-out "%{http_code}\n" http://127.0.0.1:8000/
```

Expect a successful health response and `401` from the unsigned-in home page. Open http://127.0.0.1:8000 and enter the operator credentials. For a fresh installation, upload the included sample CSV.

## Hosted deployment

1. Use a single container host running the repository's Dockerfile. Route HTTPS to container port 8000 and use `GET /health` for health checks. On a VM, keep Compose's loopback binding and terminate TLS at a reverse proxy on the same host. Do not expose the HTTP port publicly.
2. Mount a persistent volume at `/app/data` (or set `INSIGHTOPS_STORAGE_DIR` to the actual writable mount). It must be writable by the image's UID/GID 10001. Disable horizontal scaling: SQLite and in-process analysis state are intentionally single-instance.
3. Set `INSIGHTOPS_ENV=production`, `INSIGHTOPS_USERNAME`, `INSIGHTOPS_PASSWORD`, and `INSIGHTOPS_ALLOWED_ORIGINS` to the exact HTTPS origin. Keep credentials in the host's secret manager. If enabling the AI workflow, use a dedicated OpenAI project key with appropriate usage controls; it is never a frontend variable.
4. Confirm public requests reach HTTPS, `/health` returns 200, the unauthenticated UI and API return 401, and the authenticated sample run returns North at 110.25. Verify a saved report survives one controlled restart before calling hosted persistence verified. Add a host-level request limit and retain only authorized test data.
5. Use a recorded walkthrough for public portfolio sharing. Do not expose this shared storage workspace to multiple unrelated users or distribute the operator password.

The GitHub workflow runs backend tests, frontend checks, and a container smoke test. Use the checks as a gate before redeploying. A version tag such as `v1.0.0` publishes a versioned image to GitHub Container Registry after those checks pass; it does not create a tag or deploy a host on its own. A hosted release is not implied by green CI. On rollback, redeploy the previous verified image or commit; retain a backup of the volume, and account for any schema changes before changing data. No recurring hosting cost is authorized by the repository.

## Render Free with external persistence

The supplied Render Blueprint runs the same container in Supabase mode, without a paid Render disk or API key. The app still uses local SQLite and local files unless this mode is explicitly enabled. This setup does not backfill data from the local workspace.

1. Use an empty, dedicated Supabase project. Apply `infra/postgres.sql` in its SQL editor. Do not add the `insightops` schema to exposed Data API schemas. No public role or browser permission is required.
2. Create a **private** Storage bucket called `insightops-datasets`. Set its upload ceiling to the app's configured CSV limit (5 MiB by default).
3. In Render's settings, add the project's HTTPS URL, a separate **server-only** `sb_secret_` key, a long random operator password, and the PostgreSQL URI. Use Supabase's **session** pooler for IPv4 networks and use TLS (`sslmode=require` or certificate verification where configured). Use a dedicated project identity, not a database role from an unrelated app. Set the public app origin to the exact Render HTTPS hostname. Use the host's secure environment settings, never GitHub files or chat.
4. Deploy after CI succeeds. Upload only the sample CSV; verify output and both exports with an authorized test report. Restart Render, then use the original dataset ID and report ID to verify persistence. Render Free still sleeps after idle and Supabase Free can pause after a longer period. That affects availability, not retention across a Render restart.

Render's filesystem is only a cache in this mode. The browser never sees Supabase credentials and receives no public bucket links. Saved analysis/report records remain private in Postgres; unfinished in-memory review state may expire or need to be regenerated after a restart. The single-operator boundary remains the same.
