# Map tiles: provider choice

**Recommendation: Geoapify, free plan, raster tiles (`osm-bright` style).** Wired in through `PUBLIC_MAP_TILE_URL` and `PUBLIC_MAP_ATTRIBUTION` (apps/web/.env.example); a release build (`RELEASE_BUILD=1`) fails if either is missing, so the app can never ship on OpenStreetMap's own tile server.

The map is small: Leaflet raster tiles, zoom 12 at most, shown only when a journey's map scrolls into view. A typical view loads about 15 to 30 tiles.

## Options compared (read 17 Dec 2026)

| Provider | Free allowance | Commercial use on free plan | Next step up | Notes |
|---|---|---|---|---|
| **Geoapify** | 3,000 credits/day; a tile is 0.25 credit, so **12,000 tiles/day** (~360k/month), about 400 to 800 map views a day | **Yes**, including production, within the quota | US$59/month (10,000 credits/day) | Leaflet URL `https://maps.geoapify.com/v1/tile/<style>/{z}/{x}/{y}{r}.png?apiKey=…`; free plan needs "Powered by Geoapify" plus OpenMapTiles and OpenStreetMap credit ([pricing](https://geoapify.com/pricing), [map tiles](https://www.geoapify.com/map-tiles)) |
| Stadia Maps | 200,000 credits/month, 1 per raster tile (~6,600 tiles/day) | **No** | US$20/month for 1M credits | Good value once paid ([pricing](https://stadiamaps.com/pricing/)) |
| MapTiler | 5,000 sessions or 100k requests/month | **No**: "testing, PoC, prototyping, personal, or non-commercial use" | US$30/month (Flex) | ([pricing](https://www.maptiler.com/cloud/pricing/)) |
| OpenStreetMap tile server | none for apps | n/a | n/a | Its usage policy rules out app traffic; development only |

Why Geoapify: the largest free allowance, and the only one whose free plan plainly allows production use. RailSahiyog is free and non-commercial (R2-Q4), but a "non-commercial" free tier is a judgement the provider makes, and Geoapify removes that question. It was not close enough to need a choice from you. If traffic outgrows 12,000 tiles a day, Stadia's US$20 plan is the cheaper paid step (swap the URL and the credit line; nothing else changes).

## Setup

1. Sign up at geoapify.com (free plan, no card), create a project, copy its API key.
2. In the project's API key settings, restrict the key to your web app's domain (HTTP referrer), since the key is visible in the page.
3. On Cloudflare Pages set `PUBLIC_MAP_TILE_URL`, `PUBLIC_MAP_ATTRIBUTION` and `RELEASE_BUILD=1` (deploy/README.md, step 7).

## Risk to check: how India's borders are drawn

All of these providers draw OpenStreetMap data, which shows India's northern borders as on the ground, not as the Survey of India draws them. The OSM India community advises Indian apps to use an India-specific rendering or host their own tiles for this reason ([OSM wiki](https://wiki.openstreetmap.org/wiki/India/Rendering_server)). The 2021 geospatial guidelines replaced licences with self-certification, but depicting India's external boundary differently can still draw complaints or takedown requests. The route map mostly shows zoomed-in rail lines, and the disputed borders appear only on northern routes at low zoom. Options, cheapest first: keep the map's minimum zoom high enough that border lines rarely show; or move to an India-compliant source (Mappls/MapmyIndia, or self-hosted tiles with Survey of India boundaries) before a large public launch. Not legal advice.
