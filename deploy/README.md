# Deployment runbook

One AWS Lightsail server in Mumbai runs the API, the Rust search core and Redis behind Caddy (HTTPS), with Docker Compose (DECISIONS.md R3-Q6). The web app is a static build on Cloudflare Pages' free plan. Every push to `main` redeploys the server through `.github/workflows/deploy.yml`.

Seat checks stay on the **mock provider** (sample data, labelled in the app) until indianrailapi.com gives written consent.

Commands marked **Git Bash** run on your Windows PC; **server** means an SSH session on the Lightsail instance.

## What you buy

| Item | Choice | Cost |
|---|---|---|
| Server | Lightsail, **Linux/Unix, OS only, Ubuntu 24.04 LTS**, region **Mumbai (ap-south-1), zone A**, **General purpose, dual-stack (IPv4), US$12/month bundle**: 2 GB RAM, 2 vCPU, 60 GB SSD, 1.5 TB transfer (Mumbai gets half the listed 3 TB) | US$12/month (~₹1,000) |
| Static IP | Lightsail static IP, attached to the instance | Free while attached |
| Domain | Any registrar, e.g. `railsahiyog.in` | ~₹500 to ₹1,000/year |
| Web hosting | Cloudflare Pages, free plan | ₹0 |
| Map tiles | Geoapify free plan (docs/launch/MAP-TILES.md) | ₹0 |

Do **not** pick the cheaper IPv6-only bundle: GitHub's hosted runners have no IPv6, so the deploy job could not reach the server. Pick the 4 GB bundle (US$24) only if the 2 GB one runs out of memory with swap on (step 3).

Prices from https://aws.amazon.com/lightsail/pricing/ on 17 Dec 2026.

## 1. Create the server (Lightsail console)

1. Create instance with the choices above. Name it `railsahiyog-1`. Keep the default SSH key pair and download it (`LightsailDefaultKey-ap-south-1.pem`).
2. Networking tab: create a static IP and attach it. Note the address.
3. Networking tab, IPv4 firewall: keep SSH (22), add HTTPS (443, TCP), HTTP (80, TCP, needed for the certificate) and, optionally, Custom UDP 443 (HTTP/3). SSH must stay open to all addresses, because GitHub's runners have no fixed IPs; the server accepts keys only, no passwords.

## 2. Domain and DNS

At your DNS provider (Cloudflare's free DNS is simplest, as Pages lives there too):

| Record | Name | Value | Proxy |
|---|---|---|---|
| A | `api` | the Lightsail static IP | **DNS only** (grey cloud), so Caddy can get its certificate and the seat stream is not buffered |
| CNAME | `@` (or `www`) | set up by Cloudflare Pages in step 7 | proxied |

## 3. Prepare the server (server)

```sh
ssh -i LightsailDefaultKey-ap-south-1.pem ubuntu@<static-ip>

# 2 GB swap: compiling the Rust search core needs more than 2 GB RAM
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

# Docker and the Compose plugin (Docker's own install script)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker ubuntu
sudo apt-get install -y unattended-upgrades
exit   # log in again so the docker group applies
```

## 4. Let the server pull the repository

The server needs read-only access to the GitHub repository.

```sh
# server
ssh-keygen -t ed25519 -N "" -f ~/.ssh/github_deploy -C "railsahiyog server"
cat ~/.ssh/github_deploy.pub
printf 'Host github.com\n  IdentityFile ~/.ssh/github_deploy\n' >> ~/.ssh/config
```

On GitHub (sarvaish0/RailSahiyog; you need admin rights there, or ask its owner): Settings, Deploy keys, Add deploy key. Paste the public key, title `lightsail server`, leave "Allow write access" **off**.

```sh
# server
ssh -o StrictHostKeyChecking=accept-new -T git@github.com   # says "successfully authenticated"
sudo mkdir -p /opt/railsahiyog && sudo chown ubuntu:ubuntu /opt/railsahiyog
git clone git@github.com:sarvaish0/RailSahiyog.git /opt/railsahiyog
```

## 5. Settings and secrets on the server (server)

```sh
cd /opt/railsahiyog
cp deploy/.env.example deploy/.env
chmod 600 deploy/.env
nano deploy/.env
```

Set `API_DOMAIN` (e.g. `api.railsahiyog.in`), `ACME_EMAIL`, and `RAILSAHIYOG_CORS_ORIGINS` (the web app's address, e.g. `["https://railsahiyog.in"]`). Keep `RAILSAHIYOG_SEAT_PROVIDER=mock`. Provider keys are added here, and only here, once consent is in. `deploy/.env` is ignored by git, and the deploy job's `git reset --hard` leaves it alone.

## 6. Timetable and first start (server)

The timetable build is never committed (data/README.md).

```sh
cd /opt/railsahiyog
mkdir -p data/raw data/build && sudo chown 10001 data/build
curl -L -o data/raw/gtfs.zip https://files.mobilitydatabase.org/mdb-2867/mdb-2867-202608310026/mdb-2867-202608310026.zip
sha256sum data/raw/gtfs.zip   # must be a0347d04...937be8 (data/README.md)
docker compose -f deploy/docker-compose.yml build api           # first build: 15 to 30 minutes
docker compose -f deploy/docker-compose.yml run --rm --no-deps api \
  python -m railsahiyog_api.timetable.build --gtfs /app/data/raw/gtfs.zip --data /app/data --out /app/data/build/timetable.json.gz
docker compose -f deploy/docker-compose.yml up -d
docker compose -f deploy/docker-compose.yml ps                   # all three running, api "healthy"
curl -s https://$(grep ^API_DOMAIN deploy/.env | cut -d= -f2)/health
```

Caddy gets the HTTPS certificate on first start. If `/health` fails over HTTPS, check `docker compose -f deploy/docker-compose.yml logs caddy`: usually the DNS record or port 80 is not open yet.

## 7. Web app on Cloudflare Pages

Cloudflare dashboard, Workers & Pages, Create, Pages, Connect to Git, pick the repository.

| Setting | Value |
|---|---|
| Production branch | `main` |
| Root directory | `apps/web` |
| Build command | `npm ci && npm run build` |
| Output directory | `build` |

Environment variables (Production):

| Variable | Value |
|---|---|
| `NODE_VERSION` | `22` |
| `RELEASE_BUILD` | `1` (the build fails if the map settings are missing) |
| `PUBLIC_API_BASE_URL` | `https://api.railsahiyog.in` (your `API_DOMAIN`) |
| `PUBLIC_MAP_TILE_URL` | `https://maps.geoapify.com/v1/tile/osm-bright/{z}/{x}/{y}{r}.png?apiKey=<Geoapify key>` |
| `PUBLIC_MAP_ATTRIBUTION` | the line in `apps/web/.env.example` |

Then Custom domains, add `railsahiyog.in`. Make sure the same origin is in `RAILSAHIYOG_CORS_ORIGINS` on the server.

## 8. Automatic deploys: GitHub secrets

Make a key pair that only GitHub Actions uses to log in to the server.

```sh
# Git Bash
ssh-keygen -t ed25519 -N "" -f ~/.ssh/railsahiyog_actions -C "github actions deploy"
ssh -i LightsailDefaultKey-ap-south-1.pem ubuntu@<static-ip> "cat >> ~/.ssh/authorized_keys" < ~/.ssh/railsahiyog_actions.pub
ssh-keyscan -t ed25519 <static-ip>      # copy the output for DEPLOY_KNOWN_HOSTS
```

GitHub: repository, Settings, Secrets and variables, Actions, New repository secret:

| Secret | Value |
|---|---|
| `DEPLOY_HOST` | the static IP |
| `DEPLOY_USER` | `ubuntu` |
| `DEPLOY_SSH_KEY` | the whole of `~/.ssh/railsahiyog_actions` (the private key, with its BEGIN and END lines) |
| `DEPLOY_KNOWN_HOSTS` | the `ssh-keyscan` output line |
| `DEPLOY_PATH` | `/opt/railsahiyog` |

Until `DEPLOY_HOST` is set the deploy job skips itself. After it is set, the next push to `main` runs CI, then logs in, resets the checkout to `origin/main` and runs `docker compose up -d --build`. Check the run under the Actions tab. To deploy without a push: Actions, Deploy, Run workflow.

## 9. Checks after the first deploy

- `https://<API_DOMAIN>/health` answers; `http://` redirects to `https://`.
- Search on the web app; seat lines show "Sample data" while on the mock.
- Open a journey: map tiles load from `maps.geoapify.com`, and the credit line shows Geoapify, OpenMapTiles and OpenStreetMap.
- `docker compose -f deploy/docker-compose.yml restart redis`, then the seat budget count is still there (Redis keeps an append-only file).
- Lightsail console, Snapshots: turn on automatic daily snapshots (about US$0.05 per GB a month).

## Day-to-day

| Task | Command (server, in `/opt/railsahiyog`) |
|---|---|
| Logs | `docker compose -f deploy/docker-compose.yml logs -f api` |
| Restart | `docker compose -f deploy/docker-compose.yml restart api` |
| New timetable | download to `data/raw/`, rerun the build command in step 6, then restart `api` |
| Change a setting or key | edit `deploy/.env`, then `docker compose -f deploy/docker-compose.yml up -d` |

## What is in the stack

- `caddy`: HTTPS with automatic Let's Encrypt certificates, gzip/zstd, HSTS, flushes the Server-Sent Events used by `/search/stream` and `/seats/stream`. No access log, so no IP addresses are written (R2-Q5).
- `api`: built on the server from `services/api/Dockerfile` (it compiles the Rust core first), runs as uid 10001, health-checked, reachable from outside only through Caddy.
- `redis`: seat cache and daily request budget, 256 MB cap, append-only file on a volume so the day's count survives restarts.
- Container logs rotate at 3 × 10 MB per service.
