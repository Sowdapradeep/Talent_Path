#!/usr/bin/env bash
# Self-update (runs every 2 minutes from a systemd timer, as root).
# When GitHub's main branch has a new commit AND every CI check on that commit has passed, pull it and
# rebuild the API. A commit whose checks fail is skipped; one still running is retried on the next tick.
# Nothing connects in to this server: it reaches out to GitHub over HTTPS, so any network can deploy.
set -uo pipefail
REPO_DIR=/home/ubuntu/Telent_Path
API="https://api.github.com/repos/Sowdapradeep/Talent_Path"
LOG=/var/log/talentpath-auto-update.log
exec 9>/run/talentpath-auto-update.lock
flock -n 9 || exit 0                      # a deploy is already running
log() { echo "$(date -u +%FT%TZ) $*" >> "$LOG"; }

cd "$REPO_DIR" || exit 1
sudo -u ubuntu git fetch -q origin main || { log "fetch failed"; exit 0; }
HEAD=$(sudo -u ubuntu git rev-parse HEAD)
NEW=$(sudo -u ubuntu git rev-parse origin/main)
[ "$HEAD" = "$NEW" ] && exit 0

# every check run on the new commit must be completed with success (or skipped)
RUNS=$(curl -fsSL -H "Accept: application/vnd.github+json" "$API/commits/$NEW/check-runs?per_page=100") || { log "GitHub API unreachable"; exit 0; }
STATE=$(printf '%s' "$RUNS" | python3 -c '
import json, sys
runs = json.load(sys.stdin).get("check_runs", [])
if not runs: print("pending"); sys.exit()
if any(r["status"] != "completed" for r in runs): print("pending"); sys.exit()
bad = [r["name"] for r in runs if r["conclusion"] not in ("success", "skipped", "neutral")]
print("failed:" + ",".join(bad) if bad else "passed")')
case "$STATE" in
  pending) exit 0 ;;
  failed:*)
    MARK=/var/lib/talentpath-skipped-$NEW
    [ -f "$MARK" ] || { log "skip ${NEW:0:7}: checks ${STATE#failed:}"; touch "$MARK"; }
    exit 0 ;;
esac

log "deploy ${NEW:0:7} (was ${HEAD:0:7})"
sudo -u ubuntu git merge -q --ff-only "$NEW" || { log "merge failed"; exit 0; }
cd deploy/aws
if grep -q '^TALENTPATH_JWT_SECRET=__GENERATED__' .env; then  # never sign tokens with the public placeholder
  sed -i "s/^TALENTPATH_JWT_SECRET=.*/TALENTPATH_JWT_SECRET=$(openssl rand -hex 32)/" .env
fi
if TALENTPATH_VERSION=${NEW:0:7} docker compose up -d --build api >> "$LOG" 2>&1; then
  log "deployed ${NEW:0:7}"
  install -m 755 "$REPO_DIR/deploy/aws/auto-update.sh" /usr/local/bin/talentpath-auto-update.sh  # pick up script changes
  docker image prune -f >> "$LOG" 2>&1  # old API images would fill the disk
else
  log "build failed for ${NEW:0:7}"
fi
