//! Trip-based connection search (RESEARCH.md 9.1 and 9.3).
//!
//! The search state is "on train run R from stop i onwards", not "at station
//! X at time t". Being on a run from an earlier stop is never worse, so that
//! is the only pruning rule, and it stays correct with a maximum wait at each
//! change. The wait window is applied when listing onward trains at a station:
//! only trains leaving in `[arrival + transfer, arrival + max wait]` are boarded.
//!
//! A departure window is handled as a range (profile) search: departures from
//! the source are processed latest first, and the "reached" marks are kept
//! across them, so a later departure that reaches the same run claims it and
//! earlier departures that would only repeat it are skipped.

use std::collections::HashMap;

use crate::SearchLimits;
use crate::geo::{distance_km, min_distance_km};
use crate::timetable::{MINUTES_PER_DAY, StationIdx, Timetable, TrainIdx};

/// One search request. Times are minutes after midnight of `date`.
#[derive(Debug, Clone, PartialEq)]
pub struct Query {
    /// Stations to start from (one station, or every station of a city).
    pub sources: Vec<StationIdx>,
    /// Stations to arrive at.
    pub targets: Vec<StationIdx>,
    /// Travel date, as days since 1970-01-01.
    pub date: i32,
    /// Earliest departure from the source, minutes after midnight (0 to 1,439).
    pub depart_after: i32,
    /// Latest departure from the source, minutes after midnight (inclusive).
    pub depart_before: i32,
    pub limits: SearchLimits,
}

/// Tuning values from DECISIONS.md R1-Q9, R3-Q4 and R3-Q5. All in config.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct SearchOptions {
    /// Detour ellipse factor for long trips (R3-Q5): change only at stations X
    /// with `d(S, X) + d(X, D) <= alpha * d(S, D) + slack`.
    pub detour_alpha: f64,
    /// Larger factor used for short trips, where lines curve more.
    pub short_trip_alpha: f64,
    /// Trips up to this distance use `short_trip_alpha`.
    pub short_trip_km: f64,
    /// Trips from this distance use `detour_alpha`; linear in between.
    pub long_trip_km: f64,
    /// Fixed allowance added to the ellipse, for stations right next to S or D.
    pub detour_slack_km: f64,
    /// Drop journeys longer than this times the fastest journey found.
    pub duration_factor: f64,
    /// Hard cap on journey length, in minutes.
    pub max_duration_minutes: i32,
    /// A change with less spare time than this is a tight connection (R1-Q9).
    pub tight_connection_minutes: i32,
    /// "Best" ranking: arrival + this per change ... (R3-Q4).
    pub change_penalty_minutes: i32,
    /// ... + this per tight connection.
    pub tight_penalty_minutes: i32,
    /// Waits in this range count as comfortable when picking a change station.
    pub comfortable_wait_minutes: (i32, i32),
}

impl Default for SearchOptions {
    fn default() -> Self {
        Self {
            detour_alpha: 1.5,
            short_trip_alpha: 2.0,
            short_trip_km: 150.0,
            long_trip_km: 500.0,
            detour_slack_km: 25.0,
            duration_factor: 2.0,
            max_duration_minutes: 72 * 60,
            tight_connection_minutes: 30,
            change_penalty_minutes: 45,
            tight_penalty_minutes: 30,
            comfortable_wait_minutes: (60, 120),
        }
    }
}

/// How results are ordered (R1-Q10).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum SortBy {
    /// Arrival plus penalties per change and per tight connection.
    Best,
    /// Shortest door-to-door time.
    Fastest,
    FewestChanges,
    ShortestWait,
}

/// One train ridden from one stop to a later one.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Leg {
    pub train: TrainIdx,
    /// Day the train started its run (days since 1970-01-01).
    pub service_day: i32,
    pub board_stop: u16,
    pub alight_stop: u16,
    pub from: StationIdx,
    pub to: StationIdx,
    /// Minutes after midnight of the query date.
    pub departure: i32,
    pub arrival: i32,
}

/// Where and how a change between two legs happens.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Change {
    /// Station where the earlier train is left.
    pub alight_at: StationIdx,
    /// Station where the next train is boarded (another station in the same
    /// city for a cross-station change).
    pub board_at: StationIdx,
    pub alight_stop: u16,
    pub board_stop: u16,
    pub arrival: i32,
    pub departure: i32,
    /// `departure - arrival`, including any transfer time.
    pub wait: i32,
    pub transfer_minutes: i32,
    pub tight: bool,
}

/// A journey card: one train sequence with its recommended change stations.
#[derive(Debug, Clone, PartialEq)]
pub struct Journey {
    pub legs: Vec<Leg>,
    /// `changes[i]` sits between `legs[i]` and `legs[i + 1]`.
    pub changes: Vec<Change>,
    /// Other places to make each change on the same two trains.
    pub alternatives: Vec<Vec<Change>>,
    pub departure: i32,
    pub arrival: i32,
    pub total_wait: i32,
    pub tight_connections: usize,
    /// Generalized cost used by [`SortBy::Best`], in minutes.
    pub cost: i32,
}

impl Journey {
    pub fn duration(&self) -> i32 {
        self.arrival - self.departure
    }

    pub fn change_count(&self) -> usize {
        self.legs.len() - 1
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct SearchResult {
    /// Journey cards, ordered as asked.
    pub journeys: Vec<Journey>,
    /// Number of (train run, boarding stop) states the search looked at.
    pub states_explored: usize,
}

/// Runs a search. `sort` orders the returned journey cards.
pub fn search(
    tt: &Timetable,
    query: &Query,
    options: &SearchOptions,
    sort: SortBy,
) -> SearchResult {
    let mut engine = Engine::new(tt, query, options);
    engine.run();
    let raw = engine.journeys();
    let states_explored = engine.entries.len();
    let mut journeys = finish(tt, query, options, raw);
    sort_journeys(&mut journeys, sort);
    SearchResult { journeys, states_explored }
}

/// Orders journeys in place.
pub fn sort_journeys(journeys: &mut [Journey], sort: SortBy) {
    match sort {
        SortBy::Best => journeys.sort_by_key(|j| (j.cost, j.arrival, -j.departure)),
        SortBy::Fastest => journeys.sort_by_key(|j| (j.duration(), j.arrival, j.change_count())),
        SortBy::FewestChanges => {
            journeys.sort_by_key(|j| (j.change_count(), j.arrival, -j.departure))
        }
        SortBy::ShortestWait => journeys.sort_by_key(|j| (j.total_wait, j.arrival, -j.departure)),
    }
}

// ---------------------------------------------------------------------------
// The search itself

#[derive(Debug, Clone, Copy)]
struct Entry {
    train: TrainIdx,
    service_day: i32,
    board: u16,
    /// Last stop position to scan (inclusive). Stops after it were already
    /// scanned from an earlier boarding of the same run.
    end: u16,
    /// Entry this one changed from, and the stop it left that train at.
    parent: Option<(u32, u16)>,
    round: u8,
    seed_departure: i32,
}

fn run_key(train: TrainIdx, service_day: i32) -> u64 {
    (u64::from(train) << 32) | u64::from(service_day as u32)
}

struct Engine<'a> {
    tt: &'a Timetable,
    query: &'a Query,
    options: &'a SearchOptions,
    is_source: Vec<bool>,
    is_target: Vec<bool>,
    /// 0 = not checked yet, 1 = inside the detour ellipse, 2 = outside.
    ellipse: Vec<u8>,
    ellipse_limit: Option<f64>,
    /// `reached[k][run]`: earliest stop position the run was boarded at with
    /// at most `k` changes, by a departure at or after the current one.
    reached: Vec<HashMap<u64, u16>>,
    entries: Vec<Entry>,
    /// (entry, stop position where it reaches a target).
    arrivals: Vec<(u32, u16)>,
    /// Shortest journey found so far, in minutes (target pruning, 9.3).
    fastest: i32,
}

impl<'a> Engine<'a> {
    fn new(tt: &'a Timetable, query: &'a Query, options: &'a SearchOptions) -> Self {
        let n = tt.stations().len();
        let mut is_source = vec![false; n];
        let mut is_target = vec![false; n];
        for &s in &query.sources {
            is_source[s as usize] = true;
        }
        for &t in &query.targets {
            is_target[t as usize] = true;
        }
        let ellipse_limit = ellipse_limit(tt, query, options);
        let rounds = usize::from(query.limits.max_changes) + 1;
        Self {
            tt,
            query,
            options,
            is_source,
            is_target,
            ellipse: vec![0; n],
            ellipse_limit,
            reached: vec![HashMap::new(); rounds],
            entries: Vec::new(),
            arrivals: Vec::new(),
            fastest: i32::MAX,
        }
    }

    /// Longest journey still worth exploring. [`finish`] drops every journey
    /// longer than `duration_factor` times the fastest one, and the fastest
    /// can only get shorter, so branches past this cap can never be shown.
    fn duration_cap(&self) -> i32 {
        let hard = self.options.max_duration_minutes;
        if self.fastest == i32::MAX {
            return hard;
        }
        let soft = (f64::from(self.fastest) * self.options.duration_factor).ceil();
        if soft >= f64::from(hard) { hard } else { soft as i32 }
    }

    fn run(&mut self) {
        let q = self.query;
        if q.sources.iter().any(|s| self.is_target[*s as usize]) {
            return; // Same place: nothing to search.
        }
        let mut seeds: Vec<(i32, TrainIdx, u16, i32)> = Vec::new();
        for &source in &q.sources {
            self.tt.for_each_departure(
                source,
                q.date,
                q.depart_after.max(0),
                q.depart_before.min(MINUTES_PER_DAY - 1),
                |train, stop, day, dep| seeds.push((dep, train, stop, day)),
            );
        }
        // Latest departure first, so later departures claim runs first.
        seeds.sort_unstable_by(|a, b| b.cmp(a));
        let mut i = 0;
        while i < seeds.len() {
            let departure = seeds[i].0;
            let mut current = Vec::new();
            while i < seeds.len() && seeds[i].0 == departure {
                let (_, train, stop, day) = seeds[i];
                if let Some(id) = self.board(0, train, day, stop, None, departure) {
                    current.push(id);
                }
                i += 1;
            }
            for round in 0..self.reached.len() {
                if current.is_empty() {
                    break;
                }
                current = self.scan_round(round, &current);
            }
        }
    }

    /// Boards `train` (run starting on `day`) at stop `stop` with `round`
    /// changes so far, unless that run was already boarded at this stop or an
    /// earlier one with no more changes.
    fn board(
        &mut self,
        round: usize,
        train: TrainIdx,
        day: i32,
        stop: u16,
        parent: Option<(u32, u16)>,
        seed_departure: i32,
    ) -> Option<u32> {
        let key = run_key(train, day);
        let last = (self.tt.stops(train).len() - 1) as u16;
        let end = match self.reached[round].get(&key) {
            Some(&b) if b <= stop => return None,
            Some(&b) => b,
            None => last,
        };
        for level in &mut self.reached[round..] {
            let mark = level.entry(key).or_insert(u16::MAX);
            *mark = (*mark).min(stop);
        }
        let id = self.entries.len() as u32;
        self.entries.push(Entry {
            train,
            service_day: day,
            board: stop,
            end,
            parent,
            round: round as u8,
            seed_departure,
        });
        Some(id)
    }

    fn scan_round(&mut self, round: usize, current: &[u32]) -> Vec<u32> {
        let can_change = round < usize::from(self.query.limits.max_changes);
        let max_wait = i32::from(self.query.limits.max_wait_minutes);
        let mut next = Vec::new();
        let mut onward: Vec<(TrainIdx, u16, i32)> = Vec::new();
        for &id in current {
            let entry = self.entries[id as usize];
            let base = (entry.service_day - self.query.date) * MINUTES_PER_DAY;
            let stops = self.tt.stops(entry.train);
            for pos in entry.board + 1..=entry.end {
                let stop = stops[pos as usize];
                let arrival = base + stop.arrival;
                let cap = self.duration_cap();
                if arrival - entry.seed_departure > cap {
                    break;
                }
                let station = stop.station;
                if self.is_target[station as usize] {
                    self.arrivals.push((id, pos));
                    self.fastest = self.fastest.min(arrival - entry.seed_departure);
                    break; // Riding on only arrives later.
                }
                if !can_change || self.is_source[station as usize] || !self.in_ellipse(station) {
                    continue;
                }
                // Same-station change, then any cross-station changes.
                let mut places = vec![(station, 0)];
                places.extend(
                    self.tt.transfers_from(station).iter().map(|t| (t.to, i32::from(t.minutes))),
                );
                for (board_at, transfer) in places {
                    if self.is_source[board_at as usize]
                        || self.is_target[board_at as usize]
                        || (board_at != station && !self.in_ellipse(board_at))
                    {
                        continue;
                    }
                    onward.clear();
                    self.tt.for_each_departure(
                        board_at,
                        self.query.date,
                        arrival + transfer,
                        (arrival + max_wait).min(entry.seed_departure + cap),
                        |train, stop, day, _| onward.push((train, stop, day)),
                    );
                    for &(train, stop, day) in &onward {
                        if train == entry.train {
                            continue; // Never get back on the same train.
                        }
                        if let Some(new_id) = self.board(
                            round + 1,
                            train,
                            day,
                            stop,
                            Some((id, pos)),
                            entry.seed_departure,
                        ) {
                            next.push(new_id);
                        }
                    }
                }
            }
        }
        next
    }

    fn in_ellipse(&mut self, station: StationIdx) -> bool {
        let Some(limit) = self.ellipse_limit else {
            return true;
        };
        let cached = &mut self.ellipse[station as usize];
        if *cached == 0 {
            let inside = match self.tt.station(station).coords {
                None => true,
                Some(at) => {
                    let to_source = min_distance_km(self.tt, &self.query.sources, at);
                    let to_target = min_distance_km(self.tt, &self.query.targets, at);
                    match (to_source, to_target) {
                        (Some(a), Some(b)) => a + b <= limit,
                        _ => true,
                    }
                }
            };
            *cached = if inside { 1 } else { 2 };
        }
        *cached == 1
    }

    /// Every journey found, as its legs.
    fn journeys(&self) -> Vec<Vec<Leg>> {
        self.arrivals
            .iter()
            .map(|&(id, pos)| {
                let mut legs = Vec::with_capacity(usize::from(self.entries[id as usize].round) + 1);
                let (mut id, mut alight) = (id, pos);
                loop {
                    let e = self.entries[id as usize];
                    let stops = self.tt.stops(e.train);
                    let base = (e.service_day - self.query.date) * MINUTES_PER_DAY;
                    let (b, a) = (stops[e.board as usize], stops[alight as usize]);
                    legs.push(Leg {
                        train: e.train,
                        service_day: e.service_day,
                        board_stop: e.board,
                        alight_stop: alight,
                        from: b.station,
                        to: a.station,
                        departure: base + b.departure,
                        arrival: base + a.arrival,
                    });
                    match e.parent {
                        Some((parent, at)) => {
                            id = parent;
                            alight = at;
                        }
                        None => break,
                    }
                }
                legs.reverse();
                legs
            })
            .collect()
    }
}

/// The detour ellipse bound `alpha * d(S, D) + slack`, or `None` when the
/// sources or targets have no coordinates.
fn ellipse_limit(tt: &Timetable, query: &Query, options: &SearchOptions) -> Option<f64> {
    let mut direct: Option<f64> = None;
    for &s in &query.sources {
        for &t in &query.targets {
            if let (Some(a), Some(b)) = (tt.station(s).coords, tt.station(t).coords) {
                let d = distance_km(a, b);
                direct = Some(direct.map_or(d, |x: f64| x.min(d)));
            }
        }
    }
    let d = direct?;
    let o = options;
    let alpha = if d <= o.short_trip_km {
        o.short_trip_alpha
    } else if d >= o.long_trip_km {
        o.detour_alpha
    } else {
        let f = (d - o.short_trip_km) / (o.long_trip_km - o.short_trip_km);
        o.short_trip_alpha + f * (o.detour_alpha - o.short_trip_alpha)
    };
    Some(alpha * d + o.detour_slack_km)
}

// ---------------------------------------------------------------------------
// From raw journeys to journey cards (RESEARCH.md 9.4)

fn finish(
    tt: &Timetable,
    query: &Query,
    options: &SearchOptions,
    raw: Vec<Vec<Leg>>,
) -> Vec<Journey> {
    if raw.is_empty() {
        return Vec::new();
    }
    // 1. Duration caps (R3-Q5).
    let duration = |legs: &[Leg]| legs[legs.len() - 1].arrival - legs[0].departure;
    let fastest = raw.iter().map(|l| duration(l)).min().unwrap_or(0);
    let cap = ((f64::from(fastest) * options.duration_factor).ceil() as i32)
        .min(options.max_duration_minutes);
    let mut raw: Vec<Vec<Leg>> = raw.into_iter().filter(|l| duration(l) <= cap).collect();

    // 2. Pareto filter on (later departure, earlier arrival, fewer changes).
    raw.sort_by_key(|l| (-l[0].departure, l[l.len() - 1].arrival, l.len()));
    raw.dedup();
    let levels = usize::from(query.limits.max_changes) + 1;
    // Per change count c: best arrival with at most c changes so far, the
    // latest departure and fewest changes among journeys with that arrival.
    let mut best: Vec<Option<(i32, i32, usize)>> = vec![None; levels];
    let mut kept: Vec<Vec<Leg>> = Vec::new();
    for legs in raw {
        let (dep, arr, ch) = (legs[0].departure, legs[legs.len() - 1].arrival, legs.len() - 1);
        let dominated = match best[ch] {
            Some((b_arr, _, _)) if b_arr < arr => true,
            Some((b_arr, b_dep, b_ch)) if b_arr == arr => b_dep > dep || b_ch < ch,
            _ => false,
        };
        if dominated {
            continue;
        }
        for slot in &mut best[ch..] {
            *slot = match *slot {
                Some((b_arr, b_dep, b_ch)) if b_arr == arr => {
                    Some((arr, b_dep.max(dep), b_ch.min(ch)))
                }
                Some((b_arr, _, _)) if b_arr < arr => *slot,
                _ => Some((arr, dep, ch)),
            };
        }
        kept.push(legs);
    }

    // 3. One card per train sequence.
    let mut groups: HashMap<Vec<(TrainIdx, i32)>, Vec<Leg>> = HashMap::new();
    let mut order = Vec::new();
    for legs in kept {
        let key: Vec<(TrainIdx, i32)> = legs.iter().map(|l| (l.train, l.service_day)).collect();
        groups.entry(key).or_insert_with_key(|key| {
            order.push(key.clone());
            legs
        });
    }
    let excluded: Vec<StationIdx> =
        query.sources.iter().chain(query.targets.iter()).copied().collect();
    order
        .into_iter()
        .map(|key| {
            let legs = groups.remove(&key).expect("grouped journey");
            build_card(tt, query, options, legs, &excluded)
        })
        .collect()
}

/// Picks the recommended change stations and lists the others.
fn build_card(
    tt: &Timetable,
    query: &Query,
    options: &SearchOptions,
    mut legs: Vec<Leg>,
    excluded: &[StationIdx],
) -> Journey {
    let mut changes = Vec::new();
    let mut alternatives = Vec::new();
    for i in 0..legs.len().saturating_sub(1) {
        let mut options_here = change_options(tt, query, options, &legs[i], &legs[i + 1], excluded);
        if options_here.is_empty() {
            // Cannot happen for a journey the search built, but keep its own change.
            options_here.push(make_change(
                tt,
                query,
                options,
                &legs[i],
                &legs[i + 1],
                legs[i].alight_stop,
                legs[i + 1].board_stop,
            ));
        }
        let pick = recommended(&options_here, options);
        let chosen = options_here.remove(pick);
        set_change(tt, query, &mut legs, i, &chosen);
        changes.push(chosen);
        alternatives.push(options_here);
    }
    let departure = legs[0].departure;
    let arrival = legs[legs.len() - 1].arrival;
    let total_wait = changes.iter().map(|c| c.wait).sum();
    let tight_connections = changes.iter().filter(|c| c.tight).count();
    let cost = arrival
        + options.change_penalty_minutes * changes.len() as i32
        + options.tight_penalty_minutes * tight_connections as i32;
    Journey { legs, changes, alternatives, departure, arrival, total_wait, tight_connections, cost }
}

/// Every place to change from `a` to `b` that keeps both legs non-empty and
/// meets the wait rules: same station, or a listed cross-station transfer.
fn change_options(
    tt: &Timetable,
    query: &Query,
    options: &SearchOptions,
    a: &Leg,
    b: &Leg,
    excluded: &[StationIdx],
) -> Vec<Change> {
    let a_stops = tt.stops(a.train);
    let b_stops = tt.stops(b.train);
    let mut found = Vec::new();
    for x in a.board_stop + 1..a_stops.len() as u16 {
        let xs = a_stops[x as usize].station;
        if excluded.contains(&xs) {
            continue;
        }
        for y in 0..b.alight_stop {
            let ys = b_stops[y as usize].station;
            if excluded.contains(&ys) {
                continue;
            }
            if tt.transfer_minutes(xs, ys).is_none() {
                continue;
            }
            let change = make_change(tt, query, options, a, b, x, y);
            let max_wait = i32::from(query.limits.max_wait_minutes);
            if change.wait >= change.transfer_minutes && change.wait <= max_wait {
                found.push(change);
            }
        }
    }
    found
}

fn make_change(
    tt: &Timetable,
    query: &Query,
    options: &SearchOptions,
    a: &Leg,
    b: &Leg,
    alight_stop: u16,
    board_stop: u16,
) -> Change {
    let a_stop = tt.stops(a.train)[alight_stop as usize];
    let b_stop = tt.stops(b.train)[board_stop as usize];
    let arrival = (a.service_day - query.date) * MINUTES_PER_DAY + a_stop.arrival;
    let departure = (b.service_day - query.date) * MINUTES_PER_DAY + b_stop.departure;
    let transfer_minutes = tt.transfer_minutes(a_stop.station, b_stop.station).map_or(0, i32::from);
    let wait = departure - arrival;
    Change {
        alight_at: a_stop.station,
        board_at: b_stop.station,
        alight_stop,
        board_stop,
        arrival,
        departure,
        wait,
        transfer_minutes,
        tight: wait - transfer_minutes < options.tight_connection_minutes,
    }
}

/// Index of the change to recommend: spare time closest to the comfortable
/// range, then same-station changes, then the earliest change.
fn recommended(found: &[Change], options: &SearchOptions) -> usize {
    let (lo, hi) = options.comfortable_wait_minutes;
    let score = |c: &Change| {
        let spare = c.wait - c.transfer_minutes;
        let off = if spare < lo {
            lo - spare
        } else if spare > hi {
            spare - hi
        } else {
            0
        };
        (off, c.transfer_minutes, c.arrival)
    };
    (0..found.len()).min_by_key(|&i| score(&found[i])).unwrap_or(0)
}

/// Moves the change between `legs[i]` and `legs[i + 1]` to `change`.
fn set_change(tt: &Timetable, query: &Query, legs: &mut [Leg], i: usize, change: &Change) {
    legs[i].alight_stop = change.alight_stop;
    legs[i].to = change.alight_at;
    legs[i].arrival = change.arrival;
    legs[i + 1].board_stop = change.board_stop;
    legs[i + 1].from = change.board_at;
    legs[i + 1].departure = change.departure;
    debug_assert_eq!(
        legs[i + 1].departure,
        (legs[i + 1].service_day - query.date) * MINUTES_PER_DAY
            + tt.stops(legs[i + 1].train)[change.board_stop as usize].departure
    );
}
