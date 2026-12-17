# Deployment

Target: one AWS Lightsail instance in Mumbai (ap-south-1), 2 GB RAM / 2 vCPU, running Docker Compose (DECISIONS.md R3-Q6). The PWA's static build goes to a CDN free tier (provider not chosen yet).

## How it deploys

`.github/workflows/deploy.yml` runs on every push to `main`. It reruns CI, then connects over SSH, pulls `main` on the server and runs `docker compose up -d --build`. If the secrets below are not set, the deploy job skips itself, so the workflow stays green before the server exists.

## Repository secrets to add (Settings, Secrets and variables, Actions)

| Secret | Value |
|---|---|
| `DEPLOY_HOST` | Server address (static IP of the Lightsail instance) |
| `DEPLOY_USER` | SSH user on the server |
| `DEPLOY_SSH_KEY` | Private key allowed to log in as that user |
| `DEPLOY_KNOWN_HOSTS` | Output of `ssh-keyscan <host>`, to pin the server's host key |
| `DEPLOY_PATH` | Checkout path on the server, e.g. `/opt/railsahiyog` |

## One-time server setup (not done yet)

1. Create the instance, attach a static IP, open ports 22, 80, 443.
2. Install Docker and the Compose plugin; clone this repo to `DEPLOY_PATH` with a read-only deploy key.
3. Copy `deploy/.env.example` to `deploy/.env` and fill it in.
4. Put a reverse proxy with TLS (for example Caddy) in front of `127.0.0.1:8000`.
