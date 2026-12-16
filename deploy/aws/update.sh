#!/usr/bin/env bash
# On the server: deploy the latest code from GitHub (settings in .env are kept).
set -euo pipefail
cd "$(dirname "$0")"
git pull --ff-only
if grep -q '^TALENTPATH_JWT_SECRET=__GENERATED__' .env; then  # never sign tokens with the public placeholder
  sed -i "s/^TALENTPATH_JWT_SECRET=.*/TALENTPATH_JWT_SECRET=$(openssl rand -hex 32)/" .env
fi
sudo docker compose up -d --build
sudo docker compose ps
