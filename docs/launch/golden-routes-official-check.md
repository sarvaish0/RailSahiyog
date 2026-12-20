# Golden routes: check against the official timetable

Checked 18 Dec 2026 (IST) against the Train Schedule page of NTES, the National Train Enquiry System run by CRIS for Indian Railways (https://enquiry.indianrail.gov.in/mntes/). Every train in the 22 golden cases (44 distinct trains) was looked up one by one, and for each leg the boarding time, alighting time, day offset and days of running were compared with the pinned GTFS feed (mdb-2867, feed_version 2026-08-30-02-22-43).

NTES shows the timetable in force today. The feed is from 30 Aug 2026, so a difference means the feed is out of date, not that the search engine is wrong. The golden tests run against the pinned feed and still pass; this report says which cases would give a different answer on today's official timetable.

## Result

- **Train numbers, names, station codes and running days: all match.** No train in the set has been withdrawn or renumbered. The 37272 Bandel to Howrah local is typed SUBURBAN and the 00901 is typed PARCEL EXPRESS on NTES, which confirms both "filtered" cases.
- **Times: 39 of 44 trains match to the minute at the stations used.** Five differ.
- **One case no longer holds on the official timetable:** `mao-ghy-four-changes`, second journey.

## Differences

| Train | Station | Feed | NTES (official) | Cases that use it | Effect |
|---|---|---|---|---|---|
| 12134 MAJN CSMT SF EXP | Madgaon (MAO) dep | 22:10 day 1 | **18:50** day 1 | mao-ghy-four-changes | **Breaks the journey** (see below) |
| 12134 | Thane (TNA) arr | 09:43 day 2 | **03:48** day 2 | mao-ghy-four-changes | as above |
| 12617 Mangladweep Exp | Madgaon (MAO) dep | 01:20 day 2 | 03:10 day 2 | mao-ghy-four-changes, mao-ghy-three-changes-cap | None: same day, Kalyan arrival 13:27 unchanged |
| 22634 NZM TVC SF EXP | Sindhudurg (SNDD) arr | 00:48 day 3 | 23:36 day 2 | cdgr-sndd-three-changes-zero-minute-change | None: arrives earlier, still the last leg |
| 22113 LTT TVCN SF EXP | Sindhudurg (SNDD) arr | 01:34 day 2 | 00:38 day 2 | cdgr-sndd-three-changes-zero-minute-change | None, but the case description quotes 01:34 |
| 12742 PNBE VSG EXP | Chiplun (CHI) arr | 21:30 day 2 | 21:10 day 2 | jhd-chi-overnight-wait-at-limit, -one-minute-over | None: the 955-minute wait at Patna is unchanged |

**mao-ghy-four-changes, journey 2** (12134 MAO to TNA, then 11059 TNA to BSL, ...). In the feed, 12134 reaches Thane at 09:43 and 11059 leaves at 11:15, a 92-minute wait. On the official timetable 12134 reaches Thane at 03:48, so the wait is 7 h 27 min, over the case's 360-minute cap. On today's timetable the app would not offer this journey, and the case would fail once the feed is refreshed. Journey 1 of the same case (via Kalyan, Satna, Prayagraj, Varanasi) still holds.

## What to do

1. Leave the cases pinned to the current feed for now: they test the engine, and the engine is right for the data it has.
2. When the timetable is next rebuilt from a newer feed, re-run the golden set. Expect `mao-ghy-four-changes` to fail; replace its second journey with one the engine and the oracle agree on, and fix the 01:34 in the `cdgr-sndd` description.
3. The feed is 3.5 months behind the official timetable on at least 5 of 44 trains (about 11%). That is a launch risk on its own: add the manual update table (DECISIONS.md R2-Q2, point 4) or a fresher feed before public launch, and show "Timetable as of <date>, check NTES before you travel" on every result.

## Trains that match

00901, 11059, 11447, 12002, 12163, 12262, 12301, 12501, 12602, 12801, 12834, 12842, 12951 (Mumbai Central, Borivali, Kota and New Delhi), 12953, 12957, 12976, 13006, 13031, 15160, 15614, 15660, 15934, 18011, 18012, 19045, 19489, 20153, 20505, 20627, 20872, 22350, 22436, 22504, 22644, 22893, 22953, 37272, 56815, 66610.

Checked by Claude, reading NTES pages in a browser; the same check should be repeated by a person for any case whose answer is disputed.
