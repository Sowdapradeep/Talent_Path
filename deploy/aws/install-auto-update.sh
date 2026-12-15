#!/usr/bin/env bash
# Install the self-update timer (once, as root). Safe to run again.
set -euo pipefail
# the timer runs a copy outside the repository, so a deploy never edits the script that is running
install -m 755 "$(dirname "$0")/auto-update.sh" /usr/local/bin/talentpath-auto-update.sh 2>/dev/null || true
cat > /etc/systemd/system/talentpath-auto-update.service <<UNIT
[Unit]
Description=TalentPath: deploy the latest tested commit from GitHub
After=network-online.target docker.service
[Service]
Type=oneshot
ExecStart=/bin/bash /usr/local/bin/talentpath-auto-update.sh
UNIT
cat > /etc/systemd/system/talentpath-auto-update.timer <<UNIT
[Unit]
Description=TalentPath: check GitHub for a tested update every 2 minutes
[Timer]
OnBootSec=2min
OnUnitActiveSec=2min
[Install]
WantedBy=timers.target
UNIT
systemctl daemon-reload
systemctl enable --now talentpath-auto-update.timer
echo "self-update timer installed"
