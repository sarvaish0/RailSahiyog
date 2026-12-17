# RailSahiyog: Research Report

**Multi-hop train route planner for Indian Railways**
Prepared 17 Dec 2026, scope updated the same day. Sources are linked inline and listed at the end. Anything marked *(unverified)* is my inference, not something a source confirmed.

---

## 0. Scope (agreed 17 Dec 2026)

RailSahiyog is a **connection finder**. Given a source and a destination, it shows the trains you can take, where to get off, how long to wait there (say 2 hours), and which onward train takes you the rest of the way.

| In scope | Out of scope |
|---|---|
| Timetable-based search: direct trains, plus journeys with up to 4 changes (default 1, user can raise it) | Ticket booking, payments, IRCTC accounts |
| Wait at each change station set by the user: minimum 0 min (onward train leaves at or after the first train arrives), maximum 6 h by default, adjustable up to 24 h | Live train tracking / running status |
| Ranking by total time, number of changes, wait length | PNR status |
| Seat availability per leg, checked **after** the journeys are found (via a RapidAPI-style provider) | Delay data and delay prediction (not needed for now) |
| Showing each leg: train number and name, board/alight station, times, wait at the change station | Logging in to or automating irctc.co.in |

**User settings:**

| Setting | Default | Range |
|---|---|---|
| Number of train changes | 1 | 0 to 4 |
| Minimum wait at a change station | 0 min | fixed ("on the clock": the onward train may leave the moment the first one arrives) |
| Maximum wait at a change station | 6 h | up to 24 h |

Sections on booking, IRCTC handoff and legal limits (3.4, 3.5) are kept below as **background only**, for questions from judges.

> **Update 17 Dec 2026:** the project is now built to production level, not hackathon limits. Design decisions from the grilling rounds are in **DECISIONS.md**, which takes precedence where it differs from this report. Main changes: search core in Rust (or Python first), GTFS feed used for development only until its licence is cleared, data.gov.in usable only as a cross-check, seat checks via indianrailapi.com behind a swappable adapter, hosting on one AWS Lightsail server in Mumbai.

---

## 1. TL;DR

- **The gap is real.** Big apps (ixigo, ConfirmTkt, Trainman, RailYatri) find *same-train* alternatives: board earlier, alight later, or split one train into two tickets. None of the sources I checked show any of them suggesting **a change to a different train (Train A → get off at X → wait → Train B)**. IRCTC can *book* a connecting journey (linked PNRs), but does not *find* one.
- **The core is very buildable.** The Indian long-distance network is small by routing standards (~4k long-distance trains, ~5k stations). A routing algorithm like RAPTOR or CSA answers a query in milliseconds on a laptop. A free community timetable (GTFS format) is enough.
- **Staying away from booking keeps it clean.** The app never sells or books tickets, so there is no legal exposure from ticketing.
- **Seat availability comes second:** first find the journeys from the timetable, then check seats for each leg of the best few journeys. IRCTC has no public API for this, so a third-party provider (e.g. on RapidAPI) is the practical source.
- **Delay data is out of scope for now.** It stays in the report only as a possible future add-on.
- **Hackathon verdict: very feasible.** The main engineering care point is handling trains that run on certain weekdays and journeys that span several days.

---

## 2. Problem definition

User enters `source`, `destination`, `date` (optionally class/quota). The system should:

1. Enumerate journeys with up to N changes, where N is set by the user (default 1, max 4).
2. Enforce the user's wait window at each change: onward departure ≥ arrival (0 min minimum) and ≤ arrival + max wait (default 6 h, up to 24 h). Optionally allow nearby-station transfers (e.g. NDLS ↔ NZM ↔ DLI ↔ ANVT in Delhi; CSMT ↔ LTT ↔ DR ↔ BCT in Mumbai; HWH ↔ SDAH ↔ KOAA in Kolkata).
3. Rank each journey by total time, number of changes and wait length.
4. For the top journeys, check seat availability per leg and show it next to each leg.
5. Show each leg clearly: train, board station, get-off station, times, seat status, and how long to wait at the change station. *(Booking is out of scope.)*

Indian-railway specifics that make this different from a city-transit planner:

- **Trains run on specific weekdays** and journeys span multiple days. Every stop has a `day` offset (day 1, day 2...). The date of the leg at the transfer station differs from the search date. This is the #1 bug source.
- **Availability is per leg, per class, per quota**, and depends on station-based quotas. A seat that does not exist for B→D may exist for A→D on the same train. This is what ixigo's and Trainman's "alternates" exploit ([ixigo SOP](https://confirmtkthelp.freshdesk.com/support/solutions/articles/44002559209-train-jugaad), [Trainman write-up](https://defcon007.substack.com/p/trainman)).
- **Delays are large.** With a 0-min minimum wait, some connections will look fine on paper but be hard to make in practice. Show the wait time prominently on every change so users can judge. (Delay scoring is out of scope for now.)

---

## 3. Data sources

### 3.1 Static timetable (stations, trains, stops)

| Source | What you get | Licence / status | Use for hackathon? |
|---|---|---|---|
| [datameet/railways](https://github.com/datameet/railways) | `stations.json` (GeoJSON, code, name, zone, lat/lon), `trains.json` (routes, classes, type), `schedules.json` (every stop with day, arr, dep) | **CC0**, but old (3 commits, undated) | Yes, quick start. Expect stale trains. |
| [Indian Railways unofficial GTFS (Mobility Database mdb-2867)](https://mobilitydatabase.org/feeds/gtfs/mdb-2867), built by [Neo2308/indianrailways-gtfs](https://github.com/Neo2308/indianrailways-gtfs) | Full **GTFS** feed, 10,594 routes, service dates Jan 2025 to Aug 2027, feed version 30 Aug 2026. Checked 17 Dec 2026: no transfers.txt, no parent stations, no class/fare data, no Hindi names; train category only in the name; includes cargo/parcel services | Community/unofficial; **no licence stated** (default: all rights reserved); upstream API unnamed; validation shows 2 errors | **Best choice.** GTFS plugs straight into RAPTOR libraries, MOTIS, OpenTripPlanner. Already used by Transitous. |
| [data.gov.in "Indian Railways Train Time Table"](https://www.data.gov.in/catalog/indian-railways-train-time-table) | Train-wise arrival/departure, distance, route | Government Open Data Licence (GODL, commercial use allowed with attribution). The only railway timetable there is dated **3 Aug 2015** (~2,810 trains); the catalog page now lists no resources | Cross-check only (see DECISIONS.md R2-Q2). |
| Scraper services (e.g. [Apify timetable scraper](https://apify.com/jungle_synthesizer/indian-railways-timetable-scraper)) | Schedules, fares, live status | Paid, unofficial | Avoid unless you need fares. |

**Recommendation (updated, see DECISIONS.md R2-Q2):** use the GTFS feed for development, store only timetable facts in our own schema, and ask the author for an open licence before public launch. Merge with datameet (CC0) and data.gov.in (GODL) as cross-checks, plus a manual table for new and special trains. Add your own transfers table for multi-station cities.

### 3.2 Live running status and delay history

> **Scope: out of scope** (both live tracking and historical delay data). Kept as background for a possible future add-on.

- **Official:** NTES (National Train Enquiry System) is the source of truth for running status, but I found no public official API. *(unverified that none exists for partners)*
- **Where Is My Train** (Google) mixes NTES data, GPS, cell-tower triangulation and crowdsourced location, and works offline ([Wikipedia](https://en.wikipedia.org/wiki/Where_Is_My_Train)). No API.
- **Historical delay data, public websites:**
  - [runningstatus.in](https://runningstatus.in/history/station) has per-station and per-train delay history (weekly, monthly).
  - [etrain.info running history](https://etrain.info/train-history), [trainspnrstatus.com running history](https://www.trainspnrstatus.com/running-history), [RailYatri train insights](https://www.railyatri.in/train-insights).
  - An academic paper (RSTGCN, [arXiv 2510.01262](https://arxiv.org/html/2510.01262v1)) scraped runningstatus.in for Sept 2024: **3,892 long-distance trains, 4,735 stations, 9,336 track links, 17 zones**, with scheduled vs actual times. They say they will release the dataset. That is the cleanest delay dataset to watch for.
  - Older work: [Zero-shot Markov model for Indian train delays](https://ar5iv.labs.arxiv.org/html/1806.02825).
- **For the hackathon:** scrape a small, polite sample (e.g. 30 days for the 200 to 500 trains that touch your demo corridors) once, store it, and do not hit these sites at query time. Check each site's terms first; scraping is a grey area.

### 3.3 Seat availability and fares

> **Scope: in scope.** Seats are checked only after the journeys are found. Note that IRCTC itself has no public API, and automated requests to irctc.co.in go against IRCTC's rules (see 3.5), so plan on a third-party provider such as those on RapidAPI, with a mock mode as backup.

- **No official public API.** IRCTC exposes booking only to authorised partners (Principal Service Providers like ixigo, ConfirmTkt, MakeMyTrip, Paytm, EaseMyTrip, Amazon Pay) through licensed integrations ([LastBerth comparison](https://lastberth.com/blog/irctc-direct-vs-third-party-apps-ixigo-confirmtkt), a vendor blog, so treat fee figures as indicative).
- **Unofficial APIs** exist on marketplaces (RapidAPI's [eRail/Indian Railways listings](https://rapidapi.com/blog/directory/erailin-indian-railways), [Zyla "IRCTC API"](https://zylalabs.com/api-marketplace/travel+&+transportation/indian+railways+irctc+api/13971), [parse.bot IRCTC](https://parse.bot/marketplace/4c502fad-322b-4ab2-9e45-a971390708a5/irctc-co-in-api)). They are scrapers under the hood, have tight free-tier quotas, and can break or vanish. Several npm wrappers are deprecated (e.g. [irctc-connect](https://unpkg.com/irctc-connect@3.3.2/README.md)).
- **Practical design:** only check availability for the **top-K candidate journeys' legs** (say K=5; with up to 4 changes that is up to 25 legs, fewer after removing duplicates), cache each `(train, date, from, to, class)` result for 15 to 30 minutes, and have a **mock mode** for the demo so a dead API cannot kill your pitch.

### 3.4 Booking handoff

> **Scope: out of scope.** Kept as background. At most, the app could show a plain "check on IRCTC" link.

- IRCTC already supports **"Connecting Journey Booking"** (Trains menu on the website) that links two PNRs ([Zee Business](https://www.zeebiz.com/india/news-indian-railways-connecting-journey-booking-check-how-to-link-two-pnrs-board-linked-trains-112768)). Rules: first leg's destination must equal second leg's boarding station, same passengers, only confirmed/partially confirmed tickets, gap between 1 minute and 5 days, no boarding-station change, no Vikalp. This maps exactly onto RailSahiyog's output. Older coverage says linked PNRs help get a refund if the first train's delay makes you miss the second ([Swarajya](https://swarajyamag.com/amp/story/insta/now-get-full-refund-if-you-miss-connecting-train-irctc-launches-new-pnr-linking-feature)); confirm current refund rules on IRCTC before claiming it in the pitch.
- **RailOne** (official Indian Railways super-app, launched 1 July 2025) does reserved/unreserved booking, PNR and train status, and single sign-on with RailConnect/UTS ([Business Today](https://www.businesstoday.in/india/story/railone-app-launched-key-features-for-ticket-booking-journey-planning-others-482593-2025-07-01)). No connecting-train search is described.
- **I found no documented deep-link format** that pre-fills an IRCTC search. Safest handoff: a "booking card" per leg (train no., from, to, date, class, quota) with a copy button, plus an "Open IRCTC" button and short steps for the Connecting Journey page. Optionally a second button for a partner app.
- The **IRCTC Affiliate programme** exists but is for *tour packages*, not train tickets, needs ≥1 year of business and ₹25k integration fee, and bans framing IRCTC without permission ([EOI doc](https://irctc.com/assets/images/Affiliate_EOI_Doc_July_Dec_24.pdf)). Not a path for train tickets.

### 3.5 Legal limits (important for judges' questions)

> **Scope:** background only. A timetable-only planner that never books or sells tickets avoids these issues.

- **Railways Act §143** criminalises unauthorised procurement and supply of tickets. The **Supreme Court (9 Jan 2025)** held this covers e-tickets regardless of method ([PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=2092223)).
- **RailYatri vs IRCTC (Delhi HC, 2019):** RailYatri's model of routing bookings through retail agents and collecting money in its wallet was held unauthorised; IRCTC cut off the linked agents' access ([Inc42](https://inc42.com/buzz/delhi-high-court-rules-railyatri-operations-as-unauthorised-after-irctc-complaint)).
- **Counter-example:** Karnataka HC quashed §143 proceedings against the "Tatkalforsure" extension developer, because he "neither procured nor supplied tickets" ([Verdictum](https://www.verdictum.in/court-updates/high-courts/karnataka-high-court-gaurav-dahake-v-union-of-india-proceedings-section143-railways-act-software-developer-tatkalforsure-1550554)).
- **Take-away:** a planner that *recommends* routes and *hands off* to IRCTC, never touching money, credentials or tickets, is on safe ground. Do **not** auto-book, store IRCTC passwords, or resell. Treat scraping of availability as a demo-only stopgap.

*(This is research, not legal advice.)*

---

## 4. Competitors

| Product | What it does relevant to us | Multi-train connections? |
|---|---|---|
| **ixigo** ("Alternate Options", internally "Train Jugaad") | On the same train: change boarding, change destination, change both, or split into two tickets on the same train (Amritsar→Delhi + Delhi→Patna on one train) ([SOP](https://confirmtkthelp.freshdesk.com/support/solutions/articles/44002559209-train-jugaad), [ixigo blog](https://www.ixigo.com/travel-stories/ixigo-train-jugaad-the-sure-shot-way-to-get-confirmed-tickets-story-1174100)). Also "Alternate Travel Plan", which refunds 2X to 3X as coupons if a WL ticket fails ([ixigo](https://www.ixigo.com/trains/alternate-travel), [ConfirmTkt](https://www.confirmtkt.com/alternate-travel-plan)) | **Not described.** Same-train only. |
| **ConfirmTkt** (owned by ixigo) | WL confirmation prediction, alternates, and since **8 May 2026** an AI "Seat Finder" (TARA agent) that suggests alternate trains, routes and boarding points conversationally, in Hindi and English ([AIM](https://analyticsindiamag.com/ai-news/irctc-approved-travel-app-confirmtkt-launches-ai-agent-to-help-book-trains)) | "Alternate routes" mentioned, but no evidence of explicit A→X→B chains with layover reliability. **Closest competitor; watch it.** |
| **Trainman** | WL prediction; lists availability on alternate segments of the same train ([write-up](https://defcon007.substack.com/p/trainman), [YourStory 2014](https://yourstory.com/2014/08/trainman-confirmed-reservation/)) | Not described. |
| **RailYatri** | Big-data predictions, GPS-based running status, train insights / delay stats ([AIM](https://analyticsindiamag.com/deep-tech/railyatri-using-analytics-make-intelligent-travel-predictions)) | Not described. |
| **Where Is My Train** (Google) | Best-in-class offline live status (cell towers + GPS + NTES) ([Wikipedia](https://en.wikipedia.org/wiki/Where_Is_My_Train)) | No; status only. |
| **IRCTC / RailOne** (official) | Booking, PNR, status; IRCTC has **Connecting Journey Booking** for linking PNRs | Books connections, does not find them. |
| **erail.in, redRail, EaseMyTrip** | "Trains between stations" listings ([erail](https://erail.in/trains-between-stations/AMP/PNE), [redRail](https://deshgujarat.com/2026/11/25/how-redrail-helps-passengers-find-and-compare-trains-between-stations/)) | Direct trains only in what I checked. |
| **Indian Railways AI WL predictor** | Railways announced its own AI tool for confirmation prediction ([Daily Pioneer](https://dailypioneer.com/news/waitlist-gets-a-crystal-ball-railways-to-unveil-ai-tool-to-predict-ticket-confirmations)) | No. |

**How they do it (inferred):** all the big players are IRCTC partners with licensed availability access; they run combinatorial search over segments of *one* train because that is cheap (one train's stops, quadratic pairs). Going to *two different trains* multiplies the search and the number of availability calls, and introduces missed-connection risk that they would have to own. That is likely why nobody markets it, and why it is your angle.

**Positioning for the pitch:** "Same-train alternates exist. RailSahiyog finds **different-train connections**, with the wait at each change and seat status for every leg, in one search."

---

## 5. How to build it

### 5.1 Architecture

```
 GTFS / datameet  ──► ETL ──► Timetable store (in-memory arrays + Postgres/SQLite)
                                   │
 User query + settings (max changes, max wait) ──► API ──► Router (RAPTOR / CSA)
                         │  ranked journeys (top K)
                         ▼
                     Availability fetcher (cached, rate-limited, mock mode)
                         │
                         ▼
                     Ranked journeys with per-leg seat status ──► Frontend
```

Suggested stack: Python (FastAPI) or Node for the API; the router in Python with NumPy is fine for this size, or use an existing engine (below). Frontend: React/Next or Flutter; Leaflet map using station lat/lon from datameet.

### 5.2 Routing algorithms

| Algorithm | Idea | Fit |
|---|---|---|
| **RAPTOR** ([Delling, Pajor, Werneck, Transportation Science 2015](https://pubsonline.informs.org/doi/fpi/10.1287/trsc.2014.0534), [PDF](https://i11www.iti.kit.edu/extra/publications/dpw-rbptr-12.pdf)) | Rounds = number of trips; round *k* finds best arrivals with *k* trains. No graph, just arrays of routes and stops. | **Best fit.** The user's "max changes" setting maps directly to the number of rounds (max changes + 1, so at most 5). **McRAPTOR** handles extra criteria (e.g. price). Range-RAPTOR gives all departures in a day. |
| **CSA** (Connection Scan Algorithm; see survey [Bast et al., arXiv 1504.05140](https://arxiv.org/pdf/1504.05140)) | Sort all elementary connections by departure; one linear scan. | Very simple to code (≈50 lines). Good for earliest arrival; profile/multi-criteria versions exist. |
| **Trip-Based routing** ([bicriterion paper](https://arxiv.org/pdf/2111.06654)) | Precompute trip-to-trip transfers. | Overkill for hackathon. |
| **Time-dependent Dijkstra / A\*** | Classic graph search. | Works, but slower and harder to get transfer counts right. |
| **Simple 1-hop join (SQL)** | For each train from S, for each stop X, find trains from X to D departing in [arr, arr+maxWait]. | **Good MVP baseline** for 1 change; explodes at 2 changes. |

**Off-the-shelf engines** that read GTFS:
- **MOTIS** ([GitHub](https://github.com/motis-project/motis)): MIT licence, REST/OpenAPI, GTFS + GTFS-RT, built for low memory. Powers Transitous, which already consumes the Indian Railways GTFS.
- **OpenTripPlanner** ([OSM wiki](https://wiki.openstreetmap.org/wiki/OTP)): Java, uses RAPTOR internally, heavier to set up.
- **Recommendation:** write your own small **trip-based** search in Python (see section 9: it handles the max-wait rule correctly, which plain RAPTOR/CSA do not). Keep MOTIS as a fallback/benchmark.

**India-specific routing details:**
- Expand each train into dated trips: for each operating weekday in the search window, `departure_datetime = service_date + day_offset + time`.
- Transfers: at the same station, the onward train must leave between 0 min and the user's max wait (default 6 h, up to 24 h) after arrival. Optionally, transfers between paired stations in the same city, with a fixed travel time (60 to 120 min) added before the wait window starts.
- A 24 h max wait combined with up to 4 changes means a journey can span several days; carry full datetimes, not just times of day.
- Prune: stop at the user's max changes, drop journeys longer than 1.5 to 2× the fastest option, and drop "backtracking" that adds >30% distance. With 4 changes allowed, this pruning matters, or results fill with silly zig-zags.

### 5.3 Reliability (out of scope for now)

Not part of the current build. A possible future add-on: use past delay records (sources in 3.2) to estimate the chance of missing each change, as P(incoming train's delay > wait time), and show it as a badge.

### 5.4 Ranking

Rank by total travel time, number of changes and total wait. After the seat check, let users sort or filter by seat status too (CNF > RAC > low WL > high WL). Offer sort options: "Fastest", "Fewest changes", "Shortest wait", "Best seats".

### 5.5 Seat availability step

1. Router returns ranked journeys; take the top K (e.g. 5 to 10).
2. Collect unique `(train, date, from, to, class)` legs, dedupe, check cache.
3. Call the availability provider for missing legs with a concurrency limit and timeout; show results progressively.
4. Bonus: for a leg that is WL, also try ixigo-style same-train tweaks (board one stop earlier) cheaply, since you have the stop list.

---

## 6. Feasibility for a hackathon

| Component | Difficulty | Time (2 to 3 devs) | Risk |
|---|---|---|---|
| Load GTFS / datameet, build stations search | Low | 3 to 4 h | Station-name fuzziness; use codes + aliases |
| 1-change search (SQL join) | Low | 3 h | Day-offset bugs |
| Trip-based search with up to 4 changes + user wait window + multi-station cities | Medium | 6 to 10 h | Correct date handling across multiple days |
| Seat availability per leg (third-party API) | Medium/High | 3 to 6 h | No official API; free-tier quota; build mock mode first |
| ~~IRCTC handoff cards~~ | | | Out of scope |
| UI with map + journey cards | Medium | 8 h | Scope creep |

**MVP for the demo:** 3 to 5 showcase pairs where no direct train exists or it is inconvenient (e.g. small town to metro via a big junction). Show the change station, the wait, the onward train and seat status for each leg, on a map. Cache seat results for the demo pairs so a dead API cannot break the pitch.

**What to say to judges about limits:** RailSahiyog plans journeys from the published timetable; it does not book tickets, track trains live, or show PNR status. Users book each leg on IRCTC themselves.

---

## 7. Scalability

- **Data size:** ~10.6k GTFS routes, ~4–5k stations with long-distance service. A year of dated trips is still only a few million stop events. All of it fits in **well under 1 GB RAM**. *(estimate)*
- **Query speed:** RAPTOR on networks of this size answers in milliseconds per query on one core (published benchmarks are on much larger networks like London and Germany, [RAPTOR paper](https://i11www.iti.kit.edu/extra/publications/dpw-rbptr-12.pdf)). Routing is **not** the bottleneck.
- **Real bottleneck: availability calls.** Every search fans out to many legs. Mitigations: cache aggressively (availability changes slowly except near Tatkal hours), batch by train, only fetch for top-K, precompute popular O-D pairs overnight, back off on errors.
- **Horizontal scale:** routers are stateless once data is loaded, so run N replicas behind a load balancer; refresh timetable nightly; Redis for caching availability and query results.
- **Production path:** (a) partner with or sell to an existing IRCTC partner (ixigo/ConfirmTkt) as a "connecting trains" module; (b) apply to become an authorised agent/partner (expensive, slow); (c) pitch to CRIS/RailOne as a planner feature, since IRCTC already has the booking side. Option (a) or (c) is most realistic.
- **Operational risks:** unofficial data sources breaking, timetable changes (new trains, special trains), legal exposure if you ever touch booking or payments.

---

## 8. Suggested next steps

1. Download the Indian Railways GTFS, load it, and print all trains through a test junction (e.g. Itarsi, Pt. DDU, Vijayawada).
2. Implement direct + 1-change search with correct day offsets and the wait window (0 min to 6 h default, up to 24 h).
3. Move to the trip-based search from section 9 for up to 4 changes; add pruning and nearby-station transfers for Delhi, Mumbai, Kolkata.
4. Add ranking (fastest, fewest changes, shortest wait) and the leg-by-leg journey card with wait time.
5. Build the UI with a map.
6. Add the seat check for the top journeys: pick a RapidAPI provider, add caching and a mock mode.
7. Pitch slide: "same-train alternates" (competitors) vs "different-train connections with clear waits" (us).

---

## 9. Making it efficient (deep dive)

This section goes deeper on speed and cost, within the agreed scope: timetable search with up to 4 changes and a user-set wait window (0 min to 6 h default, up to 24 h), then seat checks on the results. Figures quoted from papers are theirs; figures for RailSahiyog are my estimates and are marked *(estimate)*.

### 9.1 The one trap: a maximum wait breaks "earliest arrival is best"

Classic RAPTOR and CSA keep, for each station, only the **earliest arrival** and throw away later ones. That is safe when waiting is unlimited. With a **maximum wait**, it is not:

> You reach Itarsi at 10:00 by train P, or at 14:00 by train Q. The onward train leaves at 19:00. With a 6 h max wait, only the 14:00 arrival can catch it. Plain RAPTOR keeps 10:00, drops 14:00, and **misses the journey**.

Three ways around it, best first:

1. **Trip-based search (recommended).** Treat "being on train T from stop i onwards" as the state, not "being at station X at time t". Being on a train earlier in its stop sequence is always at least as good, so pruning stays correct. The wait window becomes a rule on each change, applied when you list the onward trains at a station: only trains departing in `[arrival, arrival + maxWait]`. This is the idea behind Trip-Based Public Transit Routing ([Witt, arXiv 1504.07149](https://arxiv.org/abs/1504.07149)), which answers full-day Pareto queries on London in about 70 ms after ~30 s of preprocessing. You don't need its preprocessing: generate the changes on the fly (see 9.3).
2. **RAPTOR with extra labels.** Keep a small set ("bag") of arrivals per station per round instead of one, as McRAPTOR does ([Delling et al.](https://i11www.iti.kit.edu/extra/publications/dpw-rbptr-12.pdf)). Correct, but slower and fiddlier.
3. **Plain RAPTOR + post-filter.** Run normal RAPTOR, then drop journeys whose waits exceed the limit. Fast and simple, but it **silently misses valid journeys**. Fine only as a first prototype.

### 9.2 Algorithm comparison for this network

| | RAPTOR | CSA | Trip-based (on the fly) | Transfer Patterns |
|---|---|---|---|---|
| Idea | Rounds = trains taken; scan routes touched in the last round | One pass over all train "hops" sorted by departure time | Breadth-first over trains; round k = k trains | Precompute which change stations optimal trips use, per station pair |
| Published speed | London 20.8k stops, 5.1M departures: **7.3 ms** per query; 2-hour range query 87 ms ([paper](https://i11www.iti.kit.edu/extra/publications/dpw-rbptr-12.pdf)) | London **1.2 ms**, Germany (46M connections) **45 ms** earliest arrival ([CSA paper](https://arxiv.org/pdf/1703.05997)) | London full-day Pareto ~70 ms with preprocessing ([Witt](https://arxiv.org/abs/1504.07149)) | Very fast lookups, very heavy precompute; Google's production approach ([Google Research](https://research.google/blog/an-update-on-fast-transit-routing-with-transfer-patterns/)) |
| Max changes (0–4) | Natural: stop after max changes + 1 rounds | Needs extra per-leg labels | Natural: stop after max changes + 1 rounds | Natural |
| Max wait window | Breaks pruning (9.1) | Breaks pruning (9.1) | **Handled cleanly** | Must be baked into precompute |
| Hackathon fit | Good | Good for direct/fastest only | **Best** | No |

**Size check:** Indian Railways is small next to these benchmarks. ~10.6k GTFS routes, each mostly one train number with a weekly pattern; ~250k stop events per day *(estimate: ~10k trains × ~25 stops)*. London has ~5M departures per day. So millisecond-to-low-hundreds-of-ms queries are realistic even in Python, if the inner loops run on arrays (NumPy/Numba) or in a compiled language. *(estimate)*

### 9.3 Recommended search design

**Preprocessing (once, at startup or nightly):**
- Parse GTFS once into compact arrays and save to a binary file (`.npz`/pickle), so the server starts in seconds, not minutes.
- Per train: stop list, arrival/departure offsets (minutes from the train's start, including day offsets), and a **weekday bitmask** of the days it starts.
- Per station: all departures in a week, **sorted by time-of-week** (0 to 10,079 minutes). Weekly is enough because Indian timetables repeat weekly. One binary search finds "trains leaving X between t and t + maxWait".
- Station coordinates (from datameet) for geographic pruning.

**Query (trip-based, rounds = max changes + 1, max 5):**
1. Round 1: every train leaving the source on the chosen date (or a window, e.g. whole day). Walk each one's later stops. If it reaches the destination, record a direct journey.
2. Round k+1: for each (train, stop) reached in round k, look up departures at that stop in `[arrival, arrival + maxWait]` (binary search), and board each onward train at that stop.
3. **Dominance:** keep, per train-run, the earliest stop index you boarded it at. If you already board the same train run at an earlier (or the same) stop in an earlier or the same round, skip.
4. Record every arrival at the destination as a candidate journey with: arrival time, number of changes, total wait, legs.

**Pruning (this is where the speed comes from):**
- **Target pruning:** once you have a journey arriving at time A*, drop any branch whose current time already exceeds `A* + slack` (e.g. slack = 50% of the fastest travel time), since the user won't want it. *(design suggestion)*
- **Geographic "ellipse" pruning:** only change at stations X where `dist(S,X) + dist(X,D) ≤ α · dist(S,D)`, with α ≈ 1.3 to 1.6. This kills zig-zags early and is cheap with lat/lon. Use a higher α for short trips, where rail lines curve more. *(design suggestion; tune on real queries)*
- **Don't re-use a train:** never board the same train run twice, and never change back to a station already on the journey (no loops).
- **Total duration cap:** e.g. 3× the fastest journey found, or a fixed 72 h. With 4 changes × 24 h waits, journeys can otherwise stretch over a week.
- **Order the queue by "how promising":** process branches closer to the destination first, so a good A* is found early and target pruning bites sooner.

**Multi-day handling:** convert everything to absolute minutes from the search date's midnight. A train that started yesterday and passes your source today still counts. Look back by the longest run time (~3 days) when listing "trains passing the source today".

### 9.4 Ranking, grouping and deduplicating results

With up to 4 changes, the raw candidate list can be thousands of near-identical journeys. Three steps keep it useful:

1. **Pareto filter** on (arrival time, number of changes, total wait): drop any journey that is worse or equal on all three than another one.
2. **Group by train sequence.** Two trains often share several stations, so "Train A then Train B" can change at Itarsi, Bhopal *or* Jhansi. Show **one** card per train sequence, with the recommended change station (e.g. the one with a wait closest to a comfortable 1 to 2 h, or the biggest junction), plus "you can also change at: …".
3. **Diversity:** return at most N results (e.g. 10), with a mix: best by arrival, by fewest changes, by shortest wait. Sort tabs: "Fastest", "Fewest changes", "Shortest wait", "Has seats".

### 9.5 Caching search results

- The timetable is static between updates, and it repeats weekly. So a search result depends only on **(source, destination, weekday, max changes, max wait, timetable version)**. Cache it (Redis or in-memory LRU) and reuse it for every date with the same weekday. *(design suggestion)*
- Precompute popular pairs (big city to big city, and your demo pairs) overnight.
- A cache hit makes the routing cost zero; only seat checks remain.

### 9.6 Making seat checks fast and cheap

Seat checks are the slow, rate-limited, paid part. Rules of thumb:

- **Route first, seats second (as agreed).** Show journeys straight away, then fill in seat status per leg as results arrive (Server-Sent Events or WebSocket). Users see results in well under a second even if seat calls take several seconds.
- **Check only what will be shown:** top K journey cards (e.g. 5 to 10), not every candidate.
- **Deduplicate legs:** many cards share a leg (same train, same from/to, same date). One call per unique `(train, from, to, date, class, quota)`.
- **Prefer calls that return more per request.** Some RapidAPI IRCTC wrappers have "all classes" and "nearby dates" endpoints (e.g. the irctc1 host used by [this IRCTC MCP project](https://lobehub.com/fr/mcp/kapurshitij-irctc-mcp)). One "all classes" call replaces several per-class calls, and multi-date results can pre-fill the cache for nearby dates. Check exactly what your chosen provider offers.
- **Per-search budget:** cap calls per search (e.g. 15). Check legs shared by the most cards first, then the top-ranked cards. Stop when every shown card has an answer.
- **Concurrency limit:** run calls in parallel, but behind a semaphore sized to the plan's rate limit (e.g. `asyncio.Semaphore(n)` in Python; see [this explainer](https://rednafi.com/python/limit-concurrency-with-semaphore/)). Retry with exponential backoff on 429/5xx; the IRCTC MCP project notes a 403 can also mean the limit was exceeded.
- **Watch your quota in real time.** RapidAPI sends `x-ratelimit-requests-remaining` and `x-ratelimit-requests-reset` on each response, and free plans also send a monthly hard-limit set (`x-rate-limit-rapid-free-plans-hard-limit-*`) ([RapidAPI docs](https://docs.rapidapi.com/docs/response-headers)). Read these; when remaining is low, switch to cached/mock answers instead of failing. Going past the plan limit can incur overage charges on paid plans (same source).
- **Request coalescing ("single-flight"):** if two users ask about the same leg at the same moment, make one upstream call and share the answer.
- **Cache with a TTL that depends on how close the journey is** *(design suggestion)*:
  - more than 7 days away: 1 to 3 h
  - 1 to 7 days away: 15 to 30 min
  - Tatkal window (opens the day before travel; agents are blocked for the first 30 min, per [LastBerth](https://lastberth.com/blog/irctc-direct-vs-third-party-apps-ixigo-confirmtkt)): 2 to 5 min, or don't cache
- **Skip impossible checks:** bookings open only 60 days ahead (excluding the journey date) since 1 Nov 2024 ([Business Today](https://www.businesstoday.in/india/story/new-train-ticket-booking-rules-top-reservation-related-changes-applicable-from-nov-1-452214-2024-11-01)). For legs further out, show "booking not open yet" and spend no call.
- **Mock mode** with recorded responses for the demo pairs, behind one switch.

**Budget example** *(estimate)*: 10 cards × up to 5 legs = 50 legs → ~15 unique after dedupe → ~5 to 8 calls after cache hits on a warm cache. Free plans on RapidAPI often have small monthly caps, so check your provider's pricing page and plan the demo around cached data.

### 9.7 Implementation choices

- **Python:** [pyraptor](https://www.github.com/lmeulen/pyraptor) (MIT) implements RAPTOR, rRAPTOR, McRAPTOR and rMcRAPTOR on GTFS. Good for reading and benchmarking, but it builds a timetable for one date and does not do target pruning, and it doesn't handle the max-wait rule. Use it as a reference; write the trip-based search yourself.
- **Speed in Python:** keep data in NumPy arrays and put the inner loop in a Numba-compiled function; avoid Python objects per stop event. If that's still slow, the core is small enough (~300 lines) to port to Rust or Go later. *(design suggestion)*
- **Benchmark early:** pick 20 real station pairs (short, long, small-town-to-metro), time them with max changes 1 and 4 and max wait 6 h and 24 h, and log candidates explored per query. Tune α and the duration cap on that set.

---

## Sources

- datameet railways data: https://github.com/datameet/railways
- Indian Railways unofficial GTFS (Mobility Database): https://mobilitydatabase.org/feeds/gtfs/mdb-2867
- GTFS builder repo: https://github.com/Neo2308/indianrailways-gtfs
- data.gov.in timetable: https://www.data.gov.in/catalog/indian-railways-train-time-table
- Apify Indian Railways scraper: https://apify.com/jungle_synthesizer/indian-railways-timetable-scraper
- runningstatus.in station delay history: https://runningstatus.in/history/station
- etrain.info running history: https://etrain.info/train-history
- trainspnrstatus running history: https://www.trainspnrstatus.com/running-history
- RailYatri train insights: https://www.railyatri.in/train-insights
- RSTGCN train delay paper: https://arxiv.org/html/2510.01262v1
- Zero-shot Markov delay model: https://ar5iv.labs.arxiv.org/html/1806.02825
- Where Is My Train: https://en.wikipedia.org/wiki/Where_Is_My_Train
- RapidAPI eRail directory: https://rapidapi.com/blog/directory/erailin-indian-railways
- Zyla IRCTC API: https://zylalabs.com/api-marketplace/travel+&+transportation/indian+railways+irctc+api/13971
- parse.bot IRCTC API: https://parse.bot/marketplace/4c502fad-322b-4ab2-9e45-a971390708a5/irctc-co-in-api
- irctc-connect deprecation: https://unpkg.com/irctc-connect@3.3.2/README.md
- LastBerth, IRCTC vs third-party apps: https://lastberth.com/blog/irctc-direct-vs-third-party-apps-ixigo-confirmtkt
- IRCTC connecting journey rules (Zee Business): https://www.zeebiz.com/india/news-indian-railways-connecting-journey-booking-check-how-to-link-two-pnrs-board-linked-trains-112768
- Linked PNR refund (Swarajya): https://swarajyamag.com/amp/story/insta/now-get-full-refund-if-you-miss-connecting-train-irctc-launches-new-pnr-linking-feature
- RailOne launch (Business Today): https://www.businesstoday.in/india/story/railone-app-launched-key-features-for-ticket-booking-journey-planning-others-482593-2025-07-01
- IRCTC Affiliate EOI: https://irctc.com/assets/images/Affiliate_EOI_Doc_July_Dec_24.pdf
- PIB on SC judgment, §143: https://pib.gov.in/PressReleasePage.aspx?PRID=2092223
- RailYatri Delhi HC ruling (Inc42): https://inc42.com/buzz/delhi-high-court-rules-railyatri-operations-as-unauthorised-after-irctc-complaint
- Tatkalforsure Karnataka HC (Verdictum): https://www.verdictum.in/court-updates/high-courts/karnataka-high-court-gaurav-dahake-v-union-of-india-proceedings-section143-railways-act-software-developer-tatkalforsure-1550554
- ixigo Alternate Options SOP: https://confirmtkthelp.freshdesk.com/support/solutions/articles/44002559209-train-jugaad
- ixigo Train Jugaad blog: https://www.ixigo.com/travel-stories/ixigo-train-jugaad-the-sure-shot-way-to-get-confirmed-tickets-story-1174100
- ixigo Alternate Travel: https://www.ixigo.com/trains/alternate-travel
- ConfirmTkt Alternate Travel Plan: https://www.confirmtkt.com/alternate-travel-plan
- ConfirmTkt AI Seat Finder (AIM): https://analyticsindiamag.com/ai-news/irctc-approved-travel-app-confirmtkt-launches-ai-agent-to-help-book-trains
- Trainman write-up: https://defcon007.substack.com/p/trainman
- Trainman WL prediction (YourStory): https://yourstory.com/2014/08/trainman-confirmed-reservation/
- RailYatri analytics (AIM): https://analyticsindiamag.com/deep-tech/railyatri-using-analytics-make-intelligent-travel-predictions
- Railways AI WL predictor (Daily Pioneer): https://dailypioneer.com/news/waitlist-gets-a-crystal-ball-railways-to-unveil-ai-tool-to-predict-ticket-confirmations
- erail trains between stations: https://erail.in/trains-between-stations/AMP/PNE
- redRail (DeshGujarat): https://deshgujarat.com/2026/11/25/how-redrail-helps-passengers-find-and-compare-trains-between-stations/
- RAPTOR (Transportation Science): https://pubsonline.informs.org/doi/fpi/10.1287/trsc.2014.0534
- RAPTOR PDF (KIT): https://i11www.iti.kit.edu/extra/publications/dpw-rbptr-12.pdf
- Route Planning in Transportation Networks survey: https://arxiv.org/pdf/1504.05140
- Trip-Based routing: https://arxiv.org/pdf/2111.06654
- MOTIS: https://github.com/motis-project/motis
- OpenTripPlanner: https://wiki.openstreetmap.org/wiki/OTP
- CSA paper (Dibbelt et al.): https://arxiv.org/pdf/1703.05997
- Trip-Based Public Transit Routing (Witt): https://arxiv.org/abs/1504.07149
- Transfer Patterns (Google Research): https://research.google/blog/an-update-on-fast-transit-routing-with-transfer-patterns/
- pyraptor: https://www.github.com/lmeulen/pyraptor
- RapidAPI response headers: https://docs.rapidapi.com/docs/response-headers
- IRCTC MCP project using RapidAPI irctc1: https://lobehub.com/fr/mcp/kapurshitij-irctc-mcp
- asyncio semaphore concurrency limit: https://rednafi.com/python/limit-concurrency-with-semaphore/
- 60-day advance reservation rule (Business Today): https://www.businesstoday.in/india/story/new-train-ticket-booking-rules-top-reservation-related-changes-applicable-from-nov-1-452214-2024-11-01
