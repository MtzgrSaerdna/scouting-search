#!/usr/bin/env bash
# Runs the checks of a pull request: check.sh [backend|frontend|deploy]...
# Without arguments it runs all of them at the same time. The backend tests and the deploy checks
# need Docker.
# shellcheck disable=SC2329 # the functions are called by name
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

backend() {
  cd backend
  uv sync --locked --quiet
  uv run ruff format --check
  uv run ruff check
  uv run mypy
  uv run lint-imports
  uv run pytest
}

frontend() {
  cd frontend
  [[ -d node_modules ]] || npm ci
  npm run format:check
  npm run lint
  npm run typecheck
  npm test
}

deploy() {
  docker run --rm -v "$PWD:/repo:ro" -w /repo rhysd/actionlint:1.7.12 -color
  docker run --rm -v "$PWD:/repo:ro" -w /repo koalaman/shellcheck:v0.11.0 deploy/*.sh scripts/*.sh
  deploy/test-deploy.sh
}

(($#)) || set -- backend frontend deploy

logs=$(mktemp -d)
trap 'rm -r "$logs"' EXIT
pids=()
for name in "$@"; do
  # Waited for below rather than tested here, which would disable "set -e" inside.
  (
    set -e
    "$name"
  ) 2>&1 | cat >"$logs/$name" & # through a pipe, because uv from snap cannot write to /tmp
  pids+=($!)
done

failed=0
for name in "$@"; do
  status=0
  wait "${pids[0]}" || status=$?
  pids=("${pids[@]:1}")
  echo "=== $name ==="
  cat "$logs/$name"
  ((status == 0)) || { echo "=== $name FAILED ===" && failed=1; }
done
exit "$failed"
