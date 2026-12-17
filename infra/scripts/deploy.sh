#!/usr/bin/env bash
set -euo pipefail

# Pull the published GHCR backend image and restart Phero containers on the VM.
# Executed by GitHub Actions CD or manually from ~/Phero.

APP_DIR="${APP_DIR:-$HOME/Phero}"
cd "${APP_DIR}"

echo "==> Pulling latest main"
git pull --ff-only origin main

echo "==> Pulling published backend image from GHCR"
docker compose pull api worker migrate

echo "==> Restarting services (preserving volumes)"
docker compose up -d --remove-orphans

echo "==> Pruning dangling images"
docker image prune -f

echo "==> Deployment complete"
docker compose ps
