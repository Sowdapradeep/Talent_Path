#!/usr/bin/env bash
# Runs ON the EC2 server (Ubuntu 22.04), from deploy/aws. Safe to run again.
# Step 1 switches the kernel to cgroup v1 (Judge0 1.13 needs it) and asks for a reboot; run it again after.
set -euo pipefail
cd "$(dirname "$0")"

echo "== swap (4 GB): room for memory peaks on a 2 GB server"
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile >/dev/null && sudo swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
  echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swap.conf >/dev/null && sudo sysctl -q -p /etc/sysctl.d/99-swap.conf
fi

echo "== cgroup v1 for Judge0"
if [ "$(stat -fc %T /sys/fs/cgroup)" = "cgroup2fs" ]; then
  sudo sed -i 's/^GRUB_CMDLINE_LINUX="\(.*\)"/GRUB_CMDLINE_LINUX="\1 systemd.unified_cgroup_hierarchy=0"/' /etc/default/grub
  sudo update-grub >/dev/null 2>&1
  echo "REBOOT_NEEDED: run 'sudo reboot', then run this script again."
  exit 3
fi

echo "== Docker"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh >/dev/null
  sudo usermod -aG docker "$USER"
fi

echo "== settings"
[ -f .env ] || { echo ".env is missing: copy it next to this script first"; exit 1; }
if grep -q "^TALENTPATH_DATABASE_URL=.*YOUR_PASSWORD" .env; then echo ".env still has YOUR_PASSWORD in TALENTPATH_DATABASE_URL"; exit 1; fi
IP=$(curl -fsS https://checkip.amazonaws.com | tr -d '[:space:]')
DOMAIN="${IP//./-}.sslip.io"
grep -q '^DOMAIN=' .env && sed -i "s/^DOMAIN=.*/DOMAIN=$DOMAIN/" .env || echo "DOMAIN=$DOMAIN" >> .env
for v in JUDGE0_DB_PASSWORD JUDGE0_REDIS_PASSWORD JUDGE0_AUTH_TOKEN; do
  grep -q "^$v=." .env || { sed -i "/^$v=/d" .env; echo "$v=$(openssl rand -hex 24)" >> .env; }
done
# the template's placeholder is public: a server signing tokens with it would accept forged ones
if ! grep -q '^TALENTPATH_JWT_SECRET=.' .env || grep -q '^TALENTPATH_JWT_SECRET=__GENERATED__' .env; then
  sed -i '/^TALENTPATH_JWT_SECRET=/d' .env; echo "TALENTPATH_JWT_SECRET=$(openssl rand -hex 32)" >> .env
fi
chmod 600 .env

echo "== build and start (the first build takes several minutes)"
sudo docker compose up -d --build
echo "== waiting for https://$DOMAIN/health"
for _ in $(seq 1 60); do
  if curl -fsS "https://$DOMAIN/health" >/dev/null 2>&1; then
    echo "UP https://$DOMAIN"
    echo "Netlify: TALENTPATH_API_URL=https://$DOMAIN  VITE_WS_URL=wss://$DOMAIN/ws"
    exit 0
  fi
  sleep 10
done
echo "Not answering yet. Logs: sudo docker compose logs --tail 60 api caddy judge0"
exit 1
