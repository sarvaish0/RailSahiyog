# Free deploy without a card: Render (API) + Cloudflare Pages (web app)

Chosen on 20 Dec 2026 because there's no credit card for Oracle or Lightsail. Everything here is free and needs no card. Seat checks stay on the **mock provider** (sample data, labelled in the app).

| Part | Where | Cost | Limits |
|---|---|---|---|
| API (FastAPI + Rust search core) | Render free web service, Singapore region, Docker | ₹0, no card | 512 MB RAM (the API uses about 165 MB with the full timetable), **sleeps after 15 min without traffic and takes about a minute to wake**, 750 hours/month |
| Web app | Cloudflare Pages free, direct upload or Git | ₹0, no card | unlimited static traffic |
| Map tiles | Geoapify free plan | ₹0, no card | 12,000 tiles a day |

No Redis: the seat cache and the daily count stay in memory (`RAILSAHIYOG_SEAT_STORE=memory`). That's fine on the mock provider. Before switching to a real seat provider, move to a server with Redis (ORACLE-RUNBOOK.md or the Lightsail plan) so that a restart can't overspend its daily limit.

Measured on 20 Dec 2026: the full timetable loads in about 160 MB, the heaviest 4-change searches peak at 165 MB and answer in under 0.25 s, and the timetable build in `services/api/Dockerfile.render` works on the pinned feed.

## 1. API on Render

1. Sign up at render.com with GitHub or email. No card is needed.
2. New, Web Service, then pick the repository (connect GitHub, or paste a public repo URL).
3. Settings:

| Setting | Value |
|---|---|
| Name | `railsahiyog-api` (gives `https://railsahiyog-api.onrender.com`) |
| Region | Singapore (closest to India) |
| Branch | `main` |
| Language | Docker |
| Dockerfile path | `services/api/Dockerfile.render` |
| Docker build context | `.` (repository root) |
| Instance type | **Free** |
| Health check path | `/health` |

4. Environment variables:

| Key | Value |
|---|---|
| `RAILSAHIYOG_ENVIRONMENT` | `production` |
| `RAILSAHIYOG_CORS_ORIGINS` | `["https://railsahiyog.pages.dev"]` |

5. Create. The first build compiles the Rust core and builds the timetable, which takes a few minutes. Then open `https://railsahiyog-api.onrender.com/health`.

Every push to `main` redeploys automatically.

## 2. Map key (Geoapify)

Sign up at geoapify.com (free, no card) and create a project. Copy the API key and restrict it to `railsahiyog.pages.dev` (HTTP referrer).

## 3. Web app on Cloudflare Pages

Sign up at dash.cloudflare.com (free, no card). Go to Workers & Pages, Create, Pages.

- **Easiest:** use "Upload assets", name the project `railsahiyog`, and drop in the `build` folder (the release build, made with the values below).
- **Or** use "Connect to Git": root directory `apps/web`, build command `npm ci && npm run build`, output `build`, and these variables:

| Variable | Value |
|---|---|
| `NODE_VERSION` | `22` |
| `RELEASE_BUILD` | `1` |
| `PUBLIC_API_BASE_URL` | `https://railsahiyog-api.onrender.com` |
| `PUBLIC_MAP_TILE_URL` | `https://maps.geoapify.com/v1/tile/osm-bright/{z}/{x}/{y}{r}.png?apiKey=<key>` |
| `PUBLIC_MAP_ATTRIBUTION` | the line in `apps/web/.env.example` |

## 4. Checks

- `https://railsahiyog-api.onrender.com/health` answers with `"seat_provider":"mock"`.
- On `https://railsahiyog.pages.dev`, a search returns journeys. The first search after a quiet spell can take about a minute while the API wakes up.
- Seat lines say "Sample data". Map tiles load from Geoapify, with the credit line.

## Later

- If the one-minute wake-up hurts, Render's Starter plan (US$7/month, needs a card) stays awake. So does any of the server plans.
- A custom domain works on both Render and Cloudflare Pages for free once you buy one.
