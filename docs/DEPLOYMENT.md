# Deployment and release checks

InsightOps uses one container for the frontend and API, one process for the verified-analysis cache, and one writable persistent volume for CSVs and SQLite. Deploy to a host that supports a long-running container and persistent files. Do not deploy this storage design to a stateless function or use an ephemeral filesystem for persistent reports.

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
