#!/usr/bin/env bash
# Deploy the latest code from GitHub: pull, rebuild and restart the API (settings in .env are kept).
set -euo pipefail
cd "$(dirname "$0")"
DOCKER="docker"; docker info >/dev/null 2>&1 || DOCKER="sudo docker"
git pull --ff-only
$DOCKER compose up -d --build
$DOCKER compose ps
