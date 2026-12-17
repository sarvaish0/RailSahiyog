# RailSahiyog: Decision Log

Each grilling round lists the questions asked, the answer chosen, and the reasoning, with sources where research was done. Base document: RESEARCH.md. "Design suggestion" marks a choice that rests on reasoning rather than a source.

## Agreed before grilling (17 Dec 2026)

- Connection finder only: shows connecting-train journeys from the timetable. No ticketing, booking, live tracking, PNR or delay data.
- Seat availability checked per leg after routes are found, via a third-party provider.
- Settings: min wait 0 min (fixed); max wait 6 h default, up to 24 h; train changes 1 default, 0 to 4.
- Algorithm: trip-based search with weekday caching (RESEARCH.md section 9).

---

## Round 1 (17 Dec 2026)

### R1-Q1. Hackathon constraints
**Decision (Zenxi):** Build to production level. The hackathon does not limit scope or quality.
**Effect on the rest:** choices below favour correctness, licensing, maintainability and scale over speed of building. Where a fast hackathon option differs, it is noted.

### R1-Q2. Platform
**Decision:** Mobile-first Progressive Web App (installable, works on low-end Android, caches recent searches offline). A native wrapper (Trusted Web Activity or Capacitor) for Play Store listing can come later without a rewrite.
**Reasoning:** Indian travel companies that moved to PWAs reported large gains on low-end phones and poor networks: MakeMyTrip saw conversion triple and reached users in 24% more cities ([web.dev](https://web.dev/case-studies/make-my-trip)); Flipkart tripled time on site ([web.dev](https://web.dev/case-studies/flipkart)). No install also means judges and users open a link. The app needs no device features that only native apps get.

### R1-Q3. Backend language
**Decision:** Python (FastAPI) for the API, data pipeline and seat-check orchestration; the search core in **Rust**, exposed to Python as a module (PyO3) so it ships as one service. A pure-Python/Numba prototype of the search is allowed first to validate correctness, then ported.
**Reasoning:** Production queries with up to 4 changes, 24 h waits and whole-day range searches need predictable low latency and low memory per replica. Rust RAPTOR engines show this is well trodden: `vulture` (Apache-2.0) does RAPTOR, range RAPTOR and multi-day search, answering Berlin-size queries in under 1 ms single-threaded ([docs.rs](https://docs.rs/crate/vulture/latest)); `solari` (Apache-2.0) is a production-oriented RAPTOR engine with memory-mapped timetables ([README](https://raw.githubusercontent.com/ellenhp/solari/main/README.md)). Neither handles our max-wait rule out of the box (RESEARCH.md 9.1), so we still write the trip-based core, but can use them as references and benchmarks. Python stays where libraries matter (GTFS parsing, async HTTP, admin tools).
**Open:** depends on team skills (asked in round 2).

### R1-Q4. Timetable source
**Decision:** Build an ingest layer with pluggable source adapters. Use the community GTFS feed (Mobility Database mdb-2867) for development now. Do **not** treat it as the production source until its licence and upstream are cleared (round 2 question).
**Reasoning (facts found):**
- mdb-2867: latest download 31 Aug 2026, service dates 1 Jan 2025 to 30 Aug 2027, 2 validation errors, **no licence stated** ([Mobility Database](https://mobilitydatabase.org/feeds/gtfs/mdb-2867)). Includes shapes (usable for drawing routes on the map).
- Builder repo: data generated ~9 Nov 2025, needs an API key for an **unnamed upstream API**, no licence file, 6 trains ignored, manual station fixes ([GitHub](https://github.com/Neo2308/indianrailways-gtfs)). So the data's legal origin is unclear.
- RailRadar (independent, not affiliated with IR/CRIS/IRCTC) offers a timetable, station, journey-plan and seat API: free 500 requests/month, ₹999 + GST/month for 30k; terms forbid bulk redistribution or building a competing data service ([docs](https://railradar.in/docs)). Fine as a per-query provider, not as a bulk timetable source.
- data.gov.in timetable is government open data (OGDL) but undated (RESEARCH.md 3.1).
- Inspected the feed itself (download of 17 Dec 2026, feed_version 2026-08-30-02-22-43, publisher P. Radha Krishna): files are agency, calendar, feed_info, routes, shapes, stop_times, stops, trips. **No `transfers.txt`, no parent stations, no class or fare data, no Hindi names** (`tts_stop_name` repeats the English name). 10,594 trips, 8,550 stops, 207k stop times (halts only). Every route has `route_type` 2 (rail), so train category can only be read from the name (e.g. 'RAJDHANI', 'MEMU', 'EMU', 'LOCAL', 'SPL'). It also contains freight/parcel services ('RAPID CARGO', 'VP SPL') that must be filtered out. Data is about 3.5 months old.

### R1-Q5. Which trains to include
**Decision:** Include all non-suburban trains: Rajdhani, Shatabdi, Vande Bharat, Duronto, Superfast, Mail/Express, Jan Shatabdi, Garib Rath, Antyodaya/Jan Sadharan, Passenger, MEMU and DEMU. Exclude city suburban EMU locals. A "Reserved trains only" filter, **off by default**. Unreserved legs are tagged "Unreserved, no seat check".
**Reasoning:** Production users include small-town travellers whose first or last leg is often a passenger/MEMU train to a junction; dropping these would hide exactly the journeys where connections matter most *(design suggestion)*. Passenger trains are unreserved only ([Wikivoyage](https://en.wikivoyage.org/wiki/Rail_travel_in_India)), so seat checks must skip them. Because the feed has no category field, the category is derived from the train name and number at ingest, with a manual override table; parcel and cargo services are dropped. Result flooding is handled by the Pareto filter and grouping in RESEARCH.md 9.4, not by dropping trains.

### R1-Q6. Search input
**Decision:** Date plus an optional departure window ("leave between", default the whole day). The engine runs a range (profile) search over the window and returns the Pareto set over departure time, arrival time and changes.
**Reasoning:** Range RAPTOR is the standard way to answer "leave between X and Y" and is supported by mature engines ([vulture](https://docs.rs/crate/vulture/latest)); the trip-based design supports it the same way (RESEARCH.md 9.3). A whole-day default matches how long-distance rail is planned.

### R1-Q7. Changing between stations in the same city
**Decision:** Yes. Maintain a curated `transfers` table (station pair, transfer minutes, mode note) for the main multi-station cities: Delhi, Mumbai, Kolkata, Chennai, Bengaluru, Hyderabad/Secunderabad, Pune, Ahmedabad, Lucknow, Patna, Kanpur, Prayagraj. Per-pair times (not a flat 90 min), reviewed by hand. Cross-station changes are labelled clearly on the card.
**Reasoning:** The GTFS feed has no transfers or parent stations (checked, see Q4), so a curated table is needed either way for quality. Per-pair times matter: NDLS to NZM is very different from CSMT to LTT *(design suggestion; times to be sourced in a later round)*.

### R1-Q8. Class and quota for seat checks
**Decision:** Show every class per leg when the provider offers an all-classes call; the user's preferred class (default 3A, remembered) drives the "Has seats" filter and sort. General quota by default; Tatkal shown only inside the Tatkal window; Ladies/Senior quotas deferred.
**Reasoning:** The irctc1 RapidAPI host used by an open-source MCP server exposes `check_all_classes` and `check_availability_multiple_dates` besides single-class checks ([LobeHub](https://lobehub.com/fr/mcp/kapurshitij-irctc-mcp)); RailRadar has a seats endpoint but labels it a non-authoritative forecast ([docs](https://railradar.in/docs)). Provider choice is a round 2 question.

### R1-Q9. Tight-connection warning
**Decision:** Yes. Badge "Tight connection" when the wait is under 30 min at the same station. For cross-station changes, the badge applies if the wait after subtracting the transfer time is under 30 min.
**Reasoning:** Even Europe's planners show 5-minute changes but advise allowing at least 20 minutes ([Interrail help](https://help.interrail.com/hc/en-001/articles/17844156204573-Short-transfer-time)); Indian trains run later on average, so 30 min is a sensible floor *(design suggestion)*. IRCTC's linked-PNR refund for missed connections requires a gap of at least 1 minute and at most 5 days ([Zee Business](https://zeebiz.com/india/news-new-irctc-refund-rule-gives-your-money-back-if-you-missed-your-train-113671)), so a 0-min minimum wait is consistent with IRCTC's own rules; the badge just warns.

### R1-Q10. Default sort
**Decision:** Default tab "Best": journeys ordered by arrival time plus a penalty per change and per tight connection (generalized cost). Tabs: Fastest, Fewest changes, Shortest wait, Has seats.
**Reasoning:** Pure "Fastest" with up to 4 changes would push 3-change, 5-minute-wait journeys to the top, which is a poor default for production *(design suggestion)*. Penalty values to be tuned on real queries (round 2).

### R1-Q11. Map
**Decision:** Yes. MapLibre GL with vector tiles from a hosted provider or self-hosted Protomaps (not the public OSM tile server, which is not for production app traffic); draw legs from GTFS shapes where present, straight lines otherwise.
**Reasoning:** The GTFS feed includes shapes ([Mobility Database](https://mobilitydatabase.org/feeds/gtfs/mdb-2867)). Tile provider choice is minor and can change later.

### R1-Q12. Language
**Decision:** Build with i18n from day one. Launch in English and Hindi; add regional languages later.
**Reasoning:** ixigo trains added Hindi in 2016 ([Business Standard](https://www.business-standard.com/amp/article/news-ani/now-ixigo-trains-app-available-in-hindi-116102600436_1.html)); MakeMyTrip launched rail booking in Hindi, Tamil, Telugu, Malayalam and Gujarati ([Inc42](https://inc42.com/?p=25726)). Vernacular support is expected for Indian rail users. Hindi station names need a data source (round 2).

---

## Round 2 (17 Dec 2026)

Questions asked: R2-Q1 team and Rust skills, R2-Q2 licensed timetable route, R2-Q3 seat provider budget, R2-Q4 business model, R2-Q5 accounts and data, R2-Q6 hosting, R2-Q7 how far ahead, R2-Q8 timetable updates, R2-Q9 Hindi station names. Answered so far: Q2.

### R2-Q2. How we get a timetable we can legally use
**Zenxi's input:** Research whether the GTFS feed can be used without a licence from its author. Build our own from data.gov.in side by side. Do not pay for a data provider.

**Findings:**
1. **No licence means no permission by default.** A public repository with no licence can be viewed and forked on GitHub, but that "does not imply that you are permitted to use, modify, or share" it; the default is exclusive copyright ([choosealicense.com](https://choosealicense.com/no-permission/)). The feed's `feed_info.txt` names the publisher (P. Radha Krishna) and gives a contact email, so asking is easy.
2. **But under Indian law, the timetable facts themselves are weakly protected.** Raw facts are not copyrightable; a database is protected only for an original selection or arrangement, and *Eastern Book Co. v. D.B. Modak* (SC, 2007) requires a "modicum of creativity", so purely functional compilations are not protected. India has no separate database right like the EU's ([Intepat summary](https://www.intepat.com/blog/originality-in-database-understanding-copyright-thresholds/), a law-firm blog; check the judgment before relying on it). Train numbers, station codes and times are facts. The GTFS conversion, station fixes and shapes are the author's work and are more likely protected.
3. **The feed's own upstream is unknown.** The builder needs an API key for an unnamed API ([GitHub](https://github.com/Neo2308/indianrailways-gtfs)), so the data may come from a source whose terms forbid reuse. We can't check that without asking.
4. **Others redistribute it, but that is not a licence.** Transitous records a licence per feed only "if known" ([Transitous docs](https://transitous.org/doc/)); Mobility Database lists the feed with no licence ([Mobility Database](https://mobilitydatabase.org/feeds/gtfs/mdb-2867)).
5. **data.gov.in cannot be the main source.** The only railway timetable there is "Indian Railways Time Table for trains available for reservation as on 03.08.2015" ([index of data.gov.in links](https://gist.github.com/sainathadapa/c122ced23381ce81d50cc21b6fc115a0)), about 2,810 trains ([datameet thread](https://groups.google.com/d/msg/datameet/imBhXjArgRA/b_ZLaN-OCgAJ)). It is 11 years old and covers roughly a quarter of today's ~10.6k services. The catalog page now shows no resources. Its licence, the Government Open Data License - India (Feb 2017), does allow commercial use and changes with attribution ([Wikipedia](https://en.wikipedia.org/wiki/National_Data_Sharing_and_Accessibility_Policy)).
6. **datameet/railways** is CC0 (free for any use) but also old (RESEARCH.md 3.1).

**Decision:**
- **Use the GTFS feed now, for development and private testing**, and **email the author** for an explicit open licence (CC-BY 4.0 or ODbL) and the upstream source. Until the answer comes, treat public launch on this feed as a known legal risk.
- **Store only facts** from it in our own schema (train number, name, station codes, times, running days). Do not republish the feed file or its shapes. Credit the author in the app.
- **Build "our own" timetable as a layered merge,** all free: (1) facts from the GTFS feed; (2) datameet stations and coordinates (CC0); (3) data.gov.in 2015 timetable (GODL, with attribution) as a cross-check for station codes and long-running trains; (4) a manual update table for new, changed and special trains, sourced from official Indian Railways and zonal railway notices. Every record keeps its source, so any one source can be dropped later.
- **No paid timetable provider and no scraping** of IRCTC, NTES or other sites.
- **If the author refuses or doesn't reply in ~2 weeks:** keep using facts only (point 2 supports this), drop the author's shapes, draw map lines from our own station coordinates, and get a short legal opinion before public launch.

*(Research, not legal advice.)*

### R2-Q3. Seat availability provider (in progress)
**Zenxi's input:** Proposed [indianrailapi.com](https://indianrailapi.com/) for seat checks. No paid *timetable* provider; whether a small seat-check fee is OK is still open.

**Findings on indianrailapi.com** (read 17 Dec 2026):
- Run by "IndianRailAPI Team", privately owned, no link to Indian Railways; no named company. Data source not stated. Footer © 2026, claims 21K+ student accounts.
- Seat availability endpoint covers SL, 3A, 2A, 1A, CC "and quotas"; also fare, schedule, trains between stations, cancelled/rescheduled/diverted train lists. Whether one call returns all classes is not documented on the pages I could read (the docs page failed to load).
- Plans: Starter ₹0, 50 requests/day, station and train master data only (no seat checks listed). Standard ₹500/month, 500/day, all v2 endpoints. Academic Pro ₹1,000/month, 1,000/day, v2 and v3.
- **Terms:** the site says use is "strictly educational and non-commercial" and not licensed for commercial travel portals or resale; its T&C says any use of its content needs its "prior information and consent".
- Comparison: RailRadar's terms allow showing its data in your own apps (no bulk redistribution), free 500 requests/month, ₹999/month for 30k, but its seat data is labelled a non-authoritative forecast ([docs](https://railradar.in/docs)). The irctc1 RapidAPI host has all-classes and multi-date calls; its terms are not checked yet.

**Provisional decision:**
- Put seat checks behind a provider adapter so the source can be swapped.
- Use indianrailapi.com (Standard, ₹500/month) for development and testing; it fits the 500/day budget with caching and the top-K limits in RESEARCH.md 9.6.
- **Before public launch, get written consent** from indianrailapi.com for our use (a free, non-booking public app), since its terms otherwise limit use to educational, non-commercial projects. If refused, RailRadar is the fallback.
- Budget: ₹500/month for the Standard plan (Zenxi said "yes" on 17 Dec; read as covering this as well as R2-Q4).
- Settled by R2-Q4: the app is free, which supports asking for consent as a non-commercial use.

### R2-Q4. Business model
**Decision (Zenxi):** The app is free of cost for users.
**Effects:** no ads or paid features at launch, so the app stays clearly non-commercial. That matches indianrailapi.com's non-commercial terms (consent still to be requested in writing) and the GODL attribution terms. Running costs (hosting, ₹500/month seat checks) are paid by the team. A later partner or grant route stays open *(design suggestion)*.

### R2-Q1. Team and search-core language
**Decision (Zenxi accepted recommendation):** Write the search core in Rust if a team member can own it; otherwise start in Python with NumPy/Numba and port to Rust only when benchmarks (RESEARCH.md 9.7) show it is too slow. The FastAPI API layer stays in Python either way.

### R2-Q5. Accounts and user data
**Decision (accepted):** No login at launch. Settings, preferred class and recent searches live on the device (browser storage). The server keeps no personal data; logs hold search pairs and dates only, with no IP addresses kept beyond short-term abuse protection.
**Reasoning:** India's DPDP Rules were notified on 14 Nov 2025 with an 18-month phased rollout, and require answering access, correction and erasure requests within 90 days ([PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=2190655)). Holding no personal data keeps those duties minimal.

### R2-Q6. Hosting
**Decision (accepted):** One cloud provider, India region (Mumbai or Hyderabad), containerised services, Redis for the seat-check and search caches. Exact provider picked in round 3.

### R2-Q7. How far ahead users can search
**Decision (accepted):** Any date the timetable covers (the current feed runs to 30 Aug 2027). Seat checks only within the booking window: 60 days ahead, excluding the journey date, since 1 Nov 2024 ([Business Today](https://www.businesstoday.in/india/story/new-train-ticket-booking-rules-top-reservation-related-changes-applicable-from-nov-1-452214-2024-11-01)). Legs beyond it show "Booking not open yet" and use no API call.

### R2-Q8. Timetable updates
**Decision (accepted):** Weekly refresh of all sources into a new versioned timetable build; keep the last few versions for rollback; a manual table for special trains and changes, with source links. Cached search results are keyed by timetable version (RESEARCH.md 9.5).

### R2-Q9. Hindi station names
**Decision (accepted):** Take Hindi names from open data (Wikidata labels, CC0; datameet where present), with manual fixes, matched by station code; fall back to the English name where missing. Coverage to be measured at build time *(not yet verified)*.

---

## Round 3 (17 Dec 2026)

Zenxi accepted every recommendation ("yes"). Q6 was marked for research.

### R3-Q1. Searching by city
**Decision:** Typing a city ("Delhi", "Mumbai") searches from or to all its stations at once (multi-source, multi-target search). Fuzzy matching on name, code, old names (Bombay, Madras, Calcutta) and Hindi. The city-to-stations list is shared with the transfers table (R1-Q7).

### R3-Q2. Number of results
**Decision:** At most 10 journey cards, grouped by train sequence, each with "you can also change at…" and a "Show more" button (RESEARCH.md 9.4).

### R3-Q3. When seats are checked
**Decision:** Automatic seat checks for the top 3 cards; a "Check seats" button on the rest. A daily budget guard reads the remaining quota and switches every card to the button when it runs low.
**Reasoning:** indianrailapi.com Standard allows 500 requests/day (R2-Q3). At ~6 calls per search after dedupe and cache (RESEARCH.md 9.6), fully automatic checks would cap the app at ~80 searches/day *(estimate)*.

### R3-Q4. "Best" ranking weights
**Decision:** Generalized cost = arrival time + 45 min per change + 30 min per tight connection (under 30 min). Values live in config and are tuned on the R3-Q9 test set.

### R3-Q5. Cutting silly journeys
**Decision:** Drop journeys longer than 2× the fastest found (hard cap 72 h) and changes at stations outside the detour ellipse (α = 1.5, higher for short trips). All values in config.

### R3-Q6. Cloud provider (researched)
**Decision:** Start on **one AWS Lightsail instance in Mumbai**, 2 GB RAM / 2 vCPU, US$12/month (~₹1,000), running API, search core and Redis with Docker Compose. Move to the 4 GB bundle (US$24) if the Python prototype needs it. Serve the PWA's static files from a free CDN tier. Revisit managed services when traffic justifies it.
**Reasoning:**
- Lightsail is a fixed monthly price, and Mumbai bundles include half the usual transfer (1.5 TB on the US$12 bundle), still far more than a small app needs ([AWS](https://aws.amazon.com/lightsail/pricing)).
- The whole timetable fits well under 1 GB RAM (RESEARCH.md section 7), so one small VM is enough at launch.
- Oracle's Always Free tier would cost nothing, but Oracle halved the Ampere A1 allowance (to 2 OCPU / 12 GB) from 15 Jun 2026 without public notice and shut down instances over the limit ([InfoQ](https://infoq.com/news/2026/07/oracle-cloud-free-tier-limits/)). Too unpredictable for production; fine for a staging copy.
- Serverless (Cloud Run and similar) loads the timetable on every cold start, which works against a search engine that keeps it in memory *(design suggestion)*.

### R3-Q7. Offline and slow networks
**Decision:** The PWA caches the station list and the last 10 searches for offline use. First-load JavaScript budget about 200 KB; tested on throttled 3G.

### R3-Q8. Monitoring
**Decision:** Error tracking plus self-hosted, cookie-free analytics (Umami or Plausible) with no personal data, consistent with R2-Q5.

### R3-Q9. Proving the search is correct
**Decision:** A golden test set of 30 to 50 real routes with known correct answers, run on every code change. Must include journeys crossing midnight, multi-day trains, weekday-only trains, cross-station changes and max-wait edge cases (RESEARCH.md 9.1).

### R3-Q10. Permission emails
**Decision:** Draft two emails for Zenxi to send: (1) to the GTFS feed author asking for an open licence and the upstream source; (2) to indianrailapi.com asking for written consent for a free, non-booking public app. Drafts posted in the project thread on 17 Dec 2026.

---

## Round 4 (17 Dec 2026)

Zenxi accepted every recommendation ("yes").

- **R4-Q1. Frontend framework:** SvelteKit, chosen to fit the ~200 KB first-load budget (R3-Q7).
- **R4-Q2. Seat results delivery:** The API returns journeys at once, then streams per-leg seat status with Server-Sent Events (RESEARCH.md 9.6).
- **R4-Q3. Same-city transfer times:** Hand-checked table built from official metro and suburban timetables and map distances, reviewed by the team; 90 min default for any pair not yet checked.
- **R4-Q4. Code and releases:** One GitHub repository; CI runs unit tests and the golden route set on every pull request; automatic deploy from the main branch.
- **R4-Q5. Accessibility:** Target WCAG 2.2 AA.
- **R4-Q6. Release plan:** Three stages. (1) Direct and 1-change search, no seat checks. (2) Up to 4 changes plus seat checks. (3) Hindi, map and offline support.

---

## Open follow-ups (not decisions)

- Send the two permission emails (GTFS feed author; indianrailapi.com) and record the replies here.
- If the feed author refuses or does not reply within ~2 weeks, apply the fallback in R2-Q2.
- Measure Hindi name coverage from Wikidata/datameet at the first timetable build (R2-Q9).
