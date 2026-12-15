"""C27 Stage 2 deployment: the web client forwards API paths to the backend, and only Caddy is public."""
import json
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]


def test_vercel_forwards_api_paths_and_falls_back_to_the_app():
    cfg = json.loads((ROOT / "frontend" / "vercel.json").read_text(encoding="utf-8"))
    rewrites = {r["source"]: r["destination"] for r in cfg["rewrites"]}
    for path in ("/api/:path*", "/a2a/:path*", "/mcp", "/health"):
        assert rewrites[path].startswith("https://"), path
    # last, after the API paths; a missing file under /assets gets a 404 instead of the app page
    assert cfg["rewrites"][-1] == {"source": "/((?!assets/).*)", "destination": "/index.html"}


def test_only_caddy_is_published_and_judge0_needs_a_token():
    compose = yaml.safe_load((ROOT / "deploy" / "aws" / "docker-compose.yml").read_text(encoding="utf-8"))
    services = compose["services"]
    public = [name for name, svc in services.items() if svc.get("ports")]
    assert public == ["caddy"]
    assert services["api"].get("deploy", {}).get("replicas", 1) == 1  # agents run in the one API process
    env = json.dumps(services)
    assert "AUTHN_TOKEN" in env or "JUDGE0_AUTH_TOKEN" in env


def test_server_self_updates_only_after_ci_passes_and_reports_its_version(client):
    from pathlib import Path
    root = Path(__file__).resolve().parents[2] / "deploy" / "aws"
    script = (root / "auto-update.sh").read_text(encoding="utf-8")
    assert "check-runs" in script and '"success", "skipped", "neutral"' in script and "--ff-only" in script
    assert "flock -n" in script  # never two deploys at once
    assert "OnUnitActiveSec=2min" in (root / "install-auto-update.sh").read_text(encoding="utf-8")
    assert "TALENTPATH_VERSION" in (root / "docker-compose.yml").read_text(encoding="utf-8")
    assert "version" in client.get("/health").json()
