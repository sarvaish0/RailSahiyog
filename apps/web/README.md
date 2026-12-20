# RailSahiyog web app

Mobile-first SvelteKit PWA (static build, `@sveltejs/adapter-static`), stage 3 of the release plan (DECISIONS.md R4-Q6): search, results, journey detail with a map, English and Hindi, and offline use.

```sh
npm ci
npm run dev        # local dev server on :5173 (run the API on :8000 too)
npm run check      # type check (app and service worker)
npm run lint       # prettier + eslint
npm test           # vitest unit tests
npm run build      # static output in build/
npm run size       # first-load JavaScript per page, fails over 200 KB gzipped
```

## Settings (build time)

| Variable                 | Default                     | Use                                                                                                                                                           |
| ------------------------ | --------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `PUBLIC_API_BASE_URL`    | `http://localhost:8000`     | The API. Its `RAILSAHIYOG_CORS_ORIGINS` must include this app's origin.                                                                                       |
| `PUBLIC_MAP_TILE_URL`    | OpenStreetMap's tile server | Map tiles. Production uses Geoapify raster tiles with a domain-restricted key (`docs/launch/MAP-TILES.md`); the OSM server is for light development use only. |
| `PUBLIC_MAP_ATTRIBUTION` | OpenStreetMap credit        | Credit line on the map, as the tile provider requires (Geoapify, OpenMapTiles and OpenStreetMap; see `.env.example`).                                         |
| `RELEASE_BUILD`          | unset                       | Set to `1` on the release build: the build then fails if either map setting above is missing.                                                                 |

## How it is built

- **Pages:** `/` search form and saved searches, `/results` journey cards (sort tabs, Check seats, Show more), `/journey` one journey as a timeline with alternatives and the map. Results and journey pages read everything from the URL, so links can be shared and reopened.
- **Data:** `/stations` is fetched once after the first paint and powers the station picker (`src/lib/places.ts`: cities by name or old name, station codes, words inside names, busy stations first). Searches use `/search/stream` (journeys at once, then seats for the top 3 cards), `/seats/stream` for the Check seats button and `/search` for Show more.
- **Seats:** shown per leg. When the API's provider is the mock, every card with seat results says "Sample data, not real availability" and the page carries a banner.
- **Offline (R3-Q7):** the service worker (`src/service-worker/`) caches the app shell and the station list. The last 10 searches and their results are kept in `localStorage` (`src/lib/recent.ts`) and open offline with a note saying when they were saved.
- **Language (R1-Q12):** `src/lib/messages.ts` holds every English and Hindi string; a test checks both have the same keys and placeholders. Station and train names stay in English until Hindi names are imported (R2-Q9).
- **Map:** Leaflet, loaded only when the map scrolls into view, so it is not part of the first load. Lines are straight between stations: the timetable facts we keep have no track shapes (R2-Q2).
- **Accessibility (R4-Q5):** checked with axe-core (WCAG 2.2 AA rules) on every page in both languages with no violations; the station picker follows the WAI-ARIA combobox pattern; touch targets are at least 44 px; reduced motion is respected.

No booking, ticketing, live running, PNR or delay data. The footer says the app is not affiliated with Indian Railways or IRCTC.

## The sea theme

The app is drawn as a voyage: legs are boats on a current, changes are buoys,
a long wait is a harbour, a station-to-station walk is a ferry, and how much
time a change leaves is the sea state (calm, choppy, stormy). Every picture
sits next to words that say the same thing.

- `Ocean.svelte` draws the background: sky, sun or moon, three parallax wave
  layers and a depth shade that darkens as you scroll. The sky follows the
  journey's departure time (dawn, noon, dusk, night), set through
  `setSea()` in `#lib/sea.svelte.ts`.
- `caustics.ts` is a small WebGL light pattern (OGL). It loads only on
  phones that get full motion, after the page is idle, at half resolution and
  30 frames a second.
- Motion has three levels on `html[data-motion]`: `full`; `lite` for phones
  with under 4 GB memory, under 4 cores, or data saver on (back wave layers,
  blur and the shader off); `none` for reduced-motion users. All animation
  pauses while the tab is hidden (`html[data-hidden]`).
- The water sound on opening a journey is off by default (speaker button in
  the header) and is synthesised, so there is no audio file to download.
- Text always sits on a panel, the driftwood banner or a clear patch of sky.
  Contrast was checked on all four skies in English and Hindi with axe-core.
  axe cannot see the fixed sky behind the home page heading, so that heading
  was measured by hand: 9.7:1 or better.
