#!/usr/bin/env bash
set -euo pipefail

# Turns on Gemini for the EPR assistant on the server.
# Usage on the VM:  bash ~/Phero/infra/scripts/set_gemini_key.sh
# It asks for one API key (not shown), tests it, saves it in .env and restarts the services.
# If the API does not come back, the old settings are restored.

APP_DIR="${APP_DIR:-$HOME/Phero}"
MODEL="${LLM_MODEL:-gemini-3.1-flash-lite}"
BACKUP="${ENV_BACKUP:-$HOME/phero-env-backup}"
READY_URL="${READY_URL:-http://127.0.0.1:8000/readyz}"
GOOGLE="${GOOGLE_URL:-https://generativelanguage.googleapis.com/v1beta/models}"

die() { echo "!!  $*" >&2; exit 1; }

cd "${APP_DIR}"
[[ -f .env ]] || die "No .env in ${APP_DIR}"

read -rsp "Gemini API key (not shown): " KEY && echo
KEY="$(printf '%s' "${KEY}" | tr -d '[:space:]')"
[[ "${KEY}" =~ ^[A-Za-z0-9._-]+$ ]] || die "This does not look like one key. Nothing was changed."

echo "==> Testing the key"
# The key goes through stdin, so it is not in the process list.
STATUS="$(printf 'header = "x-goog-api-key: %s"\n' "${KEY}" |
  curl -s -m 20 -o /dev/null -w '%{http_code}' --config - "${GOOGLE}/${MODEL}" || true)"
[[ "${STATUS}" == 200 ]] || die "Google answered ${STATUS}. Nothing was changed."

echo "==> Saving the settings (old ones: ${BACKUP})"
umask 077
cp -p .env "${BACKUP}"
NEW="$(sed '/^LLM_PROVIDER=/d;/^LLM_MODEL=/d;/^GEMINI_API_KEY=/d' "${BACKUP}")"
printf '%s\n\nLLM_PROVIDER=gemini\nLLM_MODEL=%s\nGEMINI_API_KEY=%s\n' "${NEW}" "${MODEL}" "${KEY}" >.env
unset KEY NEW

ready() {
  for _ in $(seq "${TRIES:-60}"); do
    curl -sf -m 5 -o /dev/null "${READY_URL}" && return 0
    sleep 2
  done
  return 1
}

echo "==> Restarting"
if docker compose up -d && ready; then
  echo "==> Done. Gemini is on."
else
  echo "!!  The API did not come back. Restoring the old settings." >&2
  cat "${BACKUP}" >.env
  docker compose up -d
  ready || die "The API is still not ready. See: docker compose logs api"
  die "The old settings are back. Gemini is off."
fi
