#!/usr/bin/env bash
# On the server: deploy the latest code from GitHub (settings in .env are kept).
set -euo pipefail
cd "$(dirname "$0")"
git pull --ff-only
sudo docker compose up -d --build
sudo docker compose ps
