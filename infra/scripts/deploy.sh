#!/usr/bin/env bash
set -euo pipefail

# Build and replace the Phero backend containers directly on the VM.
# Executed by GitHub Actions CD or manually from ~/Phero.

APP_DIR="${APP_DIR:-$HOME/Phero}"
cd "${APP_DIR}"

echo "==> Pulling latest main"
git pull --ff-only origin main

echo "==> Building backend image and replacing containers"
docker compose build api
docker compose up -d --no-build --remove-orphans

echo "==> Pruning dangling images"
docker image prune -f

echo "==> Deployment complete"
docker compose ps
