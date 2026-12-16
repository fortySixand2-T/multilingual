#!/usr/bin/env bash
# Prod container boot: apply migrations, sync authored content into the DB, serve.
# Idempotent — safe to run on every start/redeploy (syncs upsert by id). Uses the
# uv-built venv directly so there's no runtime dependency resolution.
set -euo pipefail

VENV=/app/.venv/bin
LEVELS=(a1 a2 b1 b2)

echo "[entrypoint] applying database migrations ..."
"$VENV/alembic" upgrade head

echo "[entrypoint] syncing content for: ${LEVELS[*]}"
for lvl in "${LEVELS[@]}"; do
  "$VENV/python" -m app.content.sync "$lvl"
  "$VENV/python" -m app.comprehension.sync "$lvl"
  "$VENV/python" -m app.assessment.sync "$lvl"
  "$VENV/python" -m app.speech.topics "$lvl"
  "$VENV/python" -m app.exam.sync "$lvl"
done
# The TEF and TCF Canada mocks span every level, so they sync once, after them —
# with the exam-only sets in their own dir (tcf/comprehension: the one-question items).
for dir in tef tcf; do
  "$VENV/python" -m app.comprehension.sync "$dir"
  "$VENV/python" -m app.exam.sync "$dir"
done

echo "[entrypoint] starting uvicorn on :9000"
exec "$VENV/uvicorn" app.main:app --host 0.0.0.0 --port 9000
