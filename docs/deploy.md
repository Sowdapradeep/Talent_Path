# Deploying TalentPath

**Current deployment:** the frontend on **Vercel**, the backend and Judge0 together on one **AWS EC2 t3.small** in eu-west-1
(`deploy/aws/`), PostgreSQL on **Supabase**. The sections further down describe the earlier options (Netlify, Render, Oracle).

## AWS EC2: backend and Judge0 on one server

- Server: Ubuntu 22.04, t3.small (2 vCPU, 2 GB plus 4 GB swap), 40 GB gp3 (the Judge0 image needs more than 20 GB), Elastic IP, CPU credits "standard" (no surplus
  charges). Security group: 80 and 443 open, 22 only from the owner's IP. Judge0 has no public port; the API reaches it inside
  the server with a token.
- On the server, from `~/Telent_Path/deploy/aws`: `./server-setup.sh` (first run switches to cgroup v1 and asks for a
  reboot; run it again after), with `.env` copied there from `env.template` (Supabase password filled in). Updates are automatic: run `sudo ./install-auto-update.sh` once, and the server deploys each new `main` commit after its CI checks pass (log: `/var/log/talentpath-auto-update.log`; deployed commit: `curl https://<host>/health`). The Dockerfile installs the Python packages before copying the code, so a code-only update reuses the cached package layer and rebuilds in seconds; a CI job (`docker-image`) builds the same image, so a Dockerfile that does not build is never deployed. Old images are pruned after each deploy. On CI a failed test is retried once (shared runners are sometimes slow) and failures are reported as annotations; a test that fails twice still blocks the deploy. `./update.sh` still deploys by hand.
- The API answers at `https://<ip-with-dashes>.sslip.io` (Caddy gets the certificate).

## Vercel: frontend

Import the GitHub repository in Vercel and set **Root Directory** to `frontend`. `frontend/vercel.json` sets the Vite build,
forwards `/api`, `/a2a`, `/mcp` and `/health` to the backend, and serves the app on every other path. Environment variable:
`VITE_WS_URL=wss://<backend-domain>/ws` (Vercel does not forward WebSockets). If the backend address changes, update the
rewrites in `vercel.json`.

# Earlier options: Netlify + Render + Supabase + Judge0

| Part | Host | What runs there |
|---|---|---|
| Frontend | Netlify | The React app (`frontend/`), built by Vite |
| Backend | Oracle Cloud Always Free VM (or Render) | FastAPI and the seven agents, one Docker instance (`backend/`, `deploy/oracle/`) |
| Database | Supabase | PostgreSQL |
| Code runner | Your own small VM | Judge0 CE (sandboxed code execution) |

Deploy in this order: Supabase → Judge0 → backend (Oracle VM, or Render) → Netlify, because each step needs a URL from the one before.

## 1. Supabase (database)

1. Create a project and note the database password.
2. **Connect** → **Session pooler** → copy the URI (port **5432**). Do not use the transaction pooler (6543).
3. Add `?sslmode=require` at the end. It looks like
   `postgresql://postgres.<ref>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require`.

The backend creates its tables on first start. `postgres://` and `postgresql://` URLs both work as copied.

## 2. Judge0 (code runner) on a VM

Render cannot run Judge0 (it needs privileged containers), so it runs on a small VM (2 vCPU, 4 GB, Ubuntu 22.04 with Docker).

1. Judge0 1.13 needs cgroup v1. On Ubuntu 22.04: add `systemd.unified_cgroup_hierarchy=0` to `GRUB_CMDLINE_LINUX` in `/etc/default/grub`, run `sudo update-grub` and reboot.
2. Download and start Judge0:
   ```bash
   wget https://github.com/judge0/judge0/releases/download/v1.13.1/judge0-v1.13.1.zip
   unzip judge0-v1.13.1.zip && cd judge0-v1.13.1
   # in judge0.conf set REDIS_PASSWORD, POSTGRES_PASSWORD and AUTHN_TOKEN (a long random string)
   docker compose up -d db redis && sleep 10 && docker compose up -d
   ```
3. Put it behind HTTPS (for example Caddy: `judge0.example.com { reverse_proxy localhost:2358 }`) and allow only ports 80 and 443.
4. Check: `curl -H "X-Auth-Token: <AUTHN_TOKEN>" https://judge0.example.com/languages` lists languages.

The token keeps strangers from running code on your server: TalentPath sends it as `X-Auth-Token` (`JUDGE0_AUTH_TOKEN`).

## 3. Backend on an Oracle Cloud Always Free VM (chosen option, $0, never sleeps)

1. Sign up at cloud.oracle.com/free (a card is needed for identity checks; Always Free resources are not charged). Pick a home region near your users: it cannot be changed later.
2. **Compute → Instances → Create instance**: image **Canonical Ubuntu 22.04**, shape **Ampere VM.Standard.A1.Flex** with 2 OCPU and 12 GB (within the free limit), "Assign a public IPv4 address" on, and download the SSH private key. If you see "Out of capacity", try another availability domain or later.
3. Instance → its subnet → **Security List → Add ingress rules**: source `0.0.0.0/0`, TCP, destination ports `80` and `443`.
4. Connect and run the setup script:
   ```bash
   ssh -i <private-key> ubuntu@<public-ip>
   git clone https://github.com/Sowdapradeep/Telent_Path.git
   cd Telent_Path/deploy/oracle && ./setup.sh      # first run creates .env and stops
   nano .env                                       # put your Supabase password in TALENTPATH_DATABASE_URL
   ./setup.sh                                      # builds and starts the API behind HTTPS
   ```
   The script opens the VM firewall, installs Docker, generates the JWT secret, and serves the API at `https://<ip-with-dashes>.sslip.io` (a free name that points to your IP; Caddy gets the HTTPS certificate). It prints the two Netlify values at the end.
5. Later updates: `cd Telent_Path/deploy/oracle && ./update.sh`. Logs: `docker compose logs --tail 50 api`.

Judge0's images are built for x86 only, so Judge0 does not run on this ARM VM: point `JUDGE0_URL` in `.env` at a separate Judge0 (section 2) and run `./update.sh`.

## 3b. Render (backend), the alternative to Oracle

**New → Blueprint** and choose this repository: `render.yaml` sets up the service. Fill in:

| Variable | Value |
|---|---|
| `TALENTPATH_DATABASE_URL` | the Supabase URI from step 1 |
| `TALENTPATH_CORS_ORIGINS` | the Netlify site URL (add it after step 4; for example `https://talentpath.netlify.app`) |
| `JUDGE0_URL` | `https://judge0.example.com` |
| `JUDGE0_AUTH_TOKEN` | the `AUTHN_TOKEN` from step 2 |
| `TALENTPATH_SEED_DEMO` | `true` keeps the synthetic demo accounts (known password); `false` on a real public site |
| `TALENTPATH_LLM` | `fake`, or `live` plus `XAI_API_KEY` and/or `GEMINI_API_KEY` |

`TALENTPATH_JWT_SECRET` is generated by Render. Keep **one instance**: the agents and their event bus run inside it (scaling out needs Redis and the agent worker, see the architecture document). Check `https://<service>.onrender.com/health`.

## 4. Netlify (frontend)

**Add new site → Import from Git** and choose this repository. `netlify.toml` sets the base directory (`frontend`), the build command and `dist`. Add environment variables:

| Variable | Value |
|---|---|
| `TALENTPATH_API_URL` | `https://<service>.onrender.com` (API calls on the site are forwarded there) |
| `VITE_WS_URL` | `wss://<service>.onrender.com/ws` (live notifications; Netlify cannot forward WebSockets) |

Then put the Netlify URL in Render's `TALENTPATH_CORS_ORIGINS` and redeploy the backend.

## Checks after deploying

- The login page loads, and a page refresh on `/roadmap` does not give a 404.
- Sign in, open the Studio and press **Run** on a Python exercise (Judge0 works).
- Finish a topic check, then open **Agent activity**: the events and the agents that handled them are listed.
