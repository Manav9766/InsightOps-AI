#!/usr/bin/env bash
set -euo pipefail
password=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
container=$(docker run -d -p 127.0.0.1::8000 \
  -e INSIGHTOPS_USERNAME=ci -e INSIGHTOPS_PASSWORD="$password" insightops:ci)
trap 'docker logs "$container"; docker rm -f "$container" >/dev/null' EXIT
base="http://$(docker port "$container" 8000/tcp)"
for _ in {1..30}; do
  if curl -fsS "$base/health" >/dev/null; then break; fi
  sleep 1
done
curl -fsS "$base/health"
test "$(curl -sS -o /dev/null -w '%{http_code}' "$base/")" = 401
test "$(curl -sS -o /dev/null -w '%{http_code}' "$base/api/analysis/history")" = 401
INSIGHTOPS_BASE="$base" INSIGHTOPS_SMOKE_AUTH="ci:$password" python3 scripts/smoke-app.py
