#!/usr/bin/env bash
# Prod container boot: apply migrations, sync authored content into the DB, serve.
# Idempotent — safe to run on every start/redeploy (syncs upsert by id). Uses the
# uv-built venv directly so there's no runtime dependency resolution.
set -euo pipefail

VENV=/app/.venv/bin
# The language pack (LANGUAGE, default fr) says which content tree and levels to sync.
LEVELS=$("$VENV/python" -m app.lang levels)
EXAMS=$("$VENV/python" -m app.lang exams)

echo "[entrypoint] applying database migrations ..."
"$VENV/alembic" upgrade head

echo "[entrypoint] syncing content for: $LEVELS"
for lvl in $LEVELS; do
  "$VENV/python" -m app.content.sync "$lvl"
  "$VENV/python" -m app.comprehension.sync "$lvl"
  "$VENV/python" -m app.assessment.sync "$lvl"
  "$VENV/python" -m app.speech.topics "$lvl"
  "$VENV/python" -m app.exam.sync "$lvl"
done
# Cross-level mocks (the TEF Canada mock in tef/) span every level, so they sync after them.
for dir in $EXAMS; do
  "$VENV/python" -m app.exam.sync "$dir"
done

echo "[entrypoint] starting uvicorn on :9000"
exec "$VENV/uvicorn" app.main:app --host 0.0.0.0 --port 9000
