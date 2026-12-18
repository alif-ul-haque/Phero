#!/usr/bin/env bash
set -euo pipefail

# The whole demo on one computer, without Docker: database, API with the AI models, and website.
# Usage (in Git Bash on Windows, or a normal terminal on Linux and macOS):
#   bash infra/scripts/demo_local.sh          # start; the first run also installs what is missing
#   bash infra/scripts/demo_local.sh reset    # start again from the sample data
# Ctrl+C stops everything. Needs uv and Node.js; internet only for the first run and the map.
# Data, photos and logs stay in .demo/ (not in git). Payouts and SMS are simulated.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && (pwd -W 2>/dev/null || pwd))"
DEMO="${ROOT}/.demo"
PG_PORT="${DEMO_PG_PORT:-55439}"
API="http://localhost:8000"
SITE="http://localhost:5173"
[[ -n "${WINDIR:-}" ]] && BIN=Scripts || BIN=bin
PY="${ROOT}/backend/.venv/${BIN}/python"

say() { echo "==> $*"; }
die() { echo "!!  $*" >&2; exit 1; }
answers() { curl -s -o /dev/null -m 2 "$1"; }

MODE="${1:-start}"
[[ "${MODE}" == start || "${MODE}" == reset ]] || die "Use: demo_local.sh [reset]"
command -v uv >/dev/null || die "uv is missing. Install it from https://docs.astral.sh/uv/"
command -v npm >/dev/null || die "Node.js is missing. Install it from https://nodejs.org"
if answers "${API}/healthz" || answers "${SITE}"; then
  die "Port 8000 or 5173 is in use. Is the demo already running in another window? Stop it there with Ctrl+C."
fi
mkdir -p "${DEMO}/photos"
cd "${ROOT}"

# 1. Parts that are installed once
if ! "${PY}" -c "import phero, uvicorn" 2>/dev/null; then
  say "Installing the backend (first run only)"
  [[ -d backend/.venv ]] || uv venv -q --python 3.12 backend/.venv
  uv pip install -q --python backend/.venv -e "backend[dev]"
fi
find_pg() { find "${DEMO}/pg-venv" \( -name pg_ctl -o -name pg_ctl.exe \) 2>/dev/null | head -n 1; }
PG_CTL="$(find_pg || true)"
if [[ -z "${PG_CTL}" ]]; then
  say "Installing PostgreSQL with pgvector (first run only)"
  uv venv -q --clear --python 3.12 "${DEMO}/pg-venv"
  uv pip install -q --python "${DEMO}/pg-venv" "pixeltable-pgserver==0.7.2"
  PG_CTL="$(find_pg)"
fi
[[ -d mockup/node_modules ]] || { say "Installing the website (first run only)"; npm install --silent --prefix mockup; }
say "Checking the AI models (missing ones are downloaded)"
"${PY}" infra/scripts/fetch_models.py --manifest ml/models/manifest.json --models-dir ml/models

# 2. Database
PG_BIN="$(dirname "${PG_CTL}")"
# This small PostgreSQL has no citext (text that ignores upper and lower case, used for emails).
# Plain text is enough for the demo: the app lower-cases every email before it saves or compares it.
EXT="${PG_BIN}/../share/postgresql/extension"
if [[ ! -f "${EXT}/citext.control" ]]; then
  echo "CREATE DOMAIN citext AS text;" >"${EXT}/citext--1.0.sql"
  printf "comment = 'stand-in for the Phero demo'\ndefault_version = '1.0'\nrelocatable = true\n" \
    >"${EXT}/citext.control"
fi
sql() { "${PG_BIN}/psql" -X -q -A -t -h 127.0.0.1 -p "${PG_PORT}" -U phero -d postgres "$@"; }

API_PID=""
SITE_PID=""
stop_all() {
  trap - EXIT INT TERM
  echo
  say "Stopping"
  [[ -n "${SITE_PID}" ]] && kill "${SITE_PID}" 2>/dev/null
  [[ -n "${API_PID}" ]] && kill "${API_PID}" 2>/dev/null
  "${PG_CTL}" -D "${DEMO}/pg" -m fast -w stop >/dev/null 2>&1
  say "Stopped. The data is kept for next time."
}
trap 'stop_all || true' EXIT
trap 'exit 130' INT TERM

if [[ ! -f "${DEMO}/pg/PG_VERSION" ]]; then
  "${PG_BIN}/initdb" -D "${DEMO}/pg" -U phero -A trust -E UTF8 --locale=C >"${DEMO}/db.log" 2>&1 ||
    die "Could not create the database. See .demo/db.log"
fi
if ! "${PG_CTL}" -D "${DEMO}/pg" status >/dev/null 2>&1; then
  "${PG_CTL}" -D "${DEMO}/pg" -o "-p ${PG_PORT} -c listen_addresses=127.0.0.1" \
    -l "${DEMO}/db.log" -w start >/dev/null 2>&1 || die "The database did not start. See .demo/db.log"
fi

export APP_ENV=offline MODELS_DIR="${ROOT}/ml/models" JWT_TTL_MIN=480
export DATABASE_URL="postgresql+asyncpg://phero@127.0.0.1:${PG_PORT}/phero_demo"
export PAYOUT_PROVIDER=simulated SMS_PROVIDER=console
export TEMP="${DEMO}/photos" TMP="${DEMO}/photos" TMPDIR="${DEMO}/photos"  # photos go here

# The marker is written last, so a first run that was cut off starts again from the beginning.
READY="${DEMO}/seeded"
if [[ "${MODE}" == reset ]]; then rm -f "${READY}"; fi
if [[ ! -f "${READY}" ]]; then
  say "Loading the sample data"
  sql -c "DROP DATABASE IF EXISTS phero_demo WITH (FORCE)" -c "CREATE DATABASE phero_demo" 2>/dev/null
  rm -rf "${DEMO}/photos/phero-photos"
  (
    cd backend &&
      "${PY}" -m alembic upgrade head &&
      "${PY}" -m phero.infrastructure.db.seed &&
      "${PY}" -m phero.infrastructure.ai.load_clauses
  ) >"${DEMO}/seed.log" 2>&1 || die "The sample data did not load. See .demo/seed.log"
  touch "${READY}"
fi

# 3. API. The selector loop is needed on Windows by the agent's PostgreSQL driver.
say "Starting the API and loading the AI models"
(cd backend && exec "${PY}" -m uvicorn phero.presentation.main:app \
  --port 8000 --loop asyncio:SelectorEventLoop) >"${DEMO}/api.log" 2>&1 &
API_PID=$!
for _ in $(seq 120); do
  answers "${API}/healthz" && break
  kill -0 "${API_PID}" 2>/dev/null || die "The API stopped. See .demo/api.log"
  sleep 0.5
done
curl -sf -m 60 "${API}/readyz" >/dev/null || die "The API is not ready. See .demo/api.log"

# 4. Website, connected to this API
say "Building the website"
cd mockup
VITE_DATA_MODE=api VITE_API_URL="${API}" npx vite build --outDir "${DEMO}/site" --emptyOutDir \
  >"${DEMO}/site.log" 2>&1 || die "The website did not build. See .demo/site.log"
node node_modules/vite/bin/vite.js preview --outDir "${DEMO}/site" --port 5173 --strictPort \
  >>"${DEMO}/site.log" 2>&1 &
SITE_PID=$!
until answers "${SITE}"; do
  kill -0 "${SITE_PID}" 2>/dev/null || die "The website did not start. See .demo/site.log"
  sleep 0.25
done

echo
echo "    Phero is ready:  ${SITE}"
echo "    Keep this window open. Press Ctrl+C here to stop."
echo
wait "${API_PID}" || true
die "The API stopped. See .demo/api.log"
