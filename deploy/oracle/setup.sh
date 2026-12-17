#!/usr/bin/env bash
# One-time setup of the TalentPath backend on an Oracle Cloud Ubuntu 22.04 VM. Safe to run again.
#   git clone https://github.com/Sowdapradeep/Talent_Path.git && cd Talent_Path/deploy/oracle && ./setup.sh
set -euo pipefail
cd "$(dirname "$0")"

echo "== 1/5 Firewall: open ports 80 and 443 inside the VM (Oracle's Ubuntu image blocks them)"
for port in 80 443; do
  sudo iptables -C INPUT -p tcp --dport "$port" -m state --state NEW -j ACCEPT 2>/dev/null \
    || sudo iptables -I INPUT 6 -p tcp --dport "$port" -m state --state NEW -j ACCEPT
done
sudo netfilter-persistent save >/dev/null 2>&1 || { sudo apt-get install -y iptables-persistent && sudo netfilter-persistent save; }

echo "== 2/5 Docker"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi
DOCKER="docker"; docker info >/dev/null 2>&1 || DOCKER="sudo docker"

echo "== 3/5 Address"
IP=$(curl -fsS https://api.ipify.org)
DOMAIN="${DOMAIN:-${IP//./-}.sslip.io}"
echo "Public IP $IP -> https://$DOMAIN"

echo "== 4/5 Settings (.env)"
if [ ! -f .env ]; then
  cat > .env <<ENV
DOMAIN=$DOMAIN
TALENTPATH_ENV=production
# Supabase session pooler (port 5432); put your password in place of YOUR_PASSWORD
TALENTPATH_DATABASE_URL=postgresql://postgres.fvhjlrqvuyzhgfixchhj:YOUR_PASSWORD@aws-0-eu-west-1.pooler.supabase.com:5432/postgres?sslmode=require
TALENTPATH_JWT_SECRET=$(openssl rand -hex 32)
# your Netlify site, e.g. https://talentpath.netlify.app (comma-separated for several)
TALENTPATH_CORS_ORIGINS=http://localhost:5173
TALENTPATH_SEED_DEMO=true
TALENTPATH_CODE_RUNNER=judge0
JUDGE0_URL=http://localhost:2358
JUDGE0_AUTH_TOKEN=
# fake = offline tutor; live = needs XAI_API_KEY and/or GEMINI_API_KEY
TALENTPATH_LLM=fake
ENV
  chmod 600 .env
  echo
  echo "Created deploy/oracle/.env. Edit it now (nano .env): put your Supabase password in TALENTPATH_DATABASE_URL,"
  echo "then run ./setup.sh again."
  exit 0
fi
if grep -q "YOUR_PASSWORD" .env; then
  echo "TALENTPATH_DATABASE_URL in .env still says YOUR_PASSWORD: edit .env (nano .env), then run ./setup.sh again."
  exit 1
fi

echo "== 5/5 Build and start (the first build takes a few minutes)"
$DOCKER compose up -d --build
echo "Waiting for https://$DOMAIN/health ..."
for _ in $(seq 1 40); do
  if curl -fsS "https://$DOMAIN/health" >/dev/null 2>&1; then
    echo; echo "TalentPath backend is up: https://$DOMAIN"
    echo "Netlify settings:  TALENTPATH_API_URL=https://$DOMAIN   VITE_WS_URL=wss://$DOMAIN/ws"
    exit 0
  fi
  sleep 6
done
echo "Not answering yet. Logs:  $DOCKER compose logs --tail 50 api caddy"
exit 1
