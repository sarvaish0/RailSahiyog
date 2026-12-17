//! Small hand-made networks with answers worked out by hand. They cover the
//! cases R3-Q9 asks the golden set to cover, in a form that runs without the
//! real timetable.

use crate::search::{Query, SearchOptions, SortBy, search};
use crate::timetable::{Service, Timetable, TimetableBuilder};
use crate::{Journey, SearchLimits};

const DAILY: u8 = 0x7f;
const MONDAY: u8 = 1;
/// 2027-01-04, a Monday.
const MON: i32 = 20_822;

fn hm(h: i32, m: i32) -> i32 {
    h * 60 + m
}

fn daily() -> Service {
    Service { first_day: MON - 30, last_day: MON + 30, weekdays: DAILY }
}

fn network(stations: &[&str]) -> TimetableBuilder {
    let mut b = TimetableBuilder::new("test");
    for (i, code) in stations.iter().enumerate() {
        // Stations on a rough line so the detour ellipse never interferes.
        let coords = Some((20.0, 75.0 + i as f64 * 0.5));
        b.add_station(code, code, coords).unwrap();
    }
    b
}

fn query(tt: &Timetable, from: &[&str], to: &[&str], date: i32) -> Query {
    let idx = |c: &&str| tt.station_by_code(c).unwrap();
    Query {
        sources: from.iter().map(idx).collect(),
        targets: to.iter().map(idx).collect(),
        date,
        depart_after: 0,
        depart_before: 1439,
        limits: SearchLimits::default(),
    }
}

fn run(tt: &Timetable, q: &Query) -> Vec<Journey> {
    search(tt, q, &SearchOptions::default(), SortBy::Best).journeys
}

/// Train numbers of each journey, e.g. ["P+R", "D"].
fn trains(tt: &Timetable, journeys: &[Journey]) -> Vec<String> {
    let mut out: Vec<String> = journeys
        .iter()
        .map(|j| {
            j.legs.iter().map(|l| tt.train(l.train).number.clone()).collect::<Vec<_>>().join("+")
        })
        .collect();
    out.sort();
    out
}

#[test]
fn direct_train() {
    let mut b = network(&["A", "B", "C"]);
    b.add_train(
        "D",
        "",
        "",
        daily(),
        &[("A", hm(8, 0), hm(8, 0)), ("B", hm(9, 0), hm(9, 5)), ("C", hm(11, 0), hm(11, 0))],
    )
    .unwrap();
    let tt = b.build();
    let found = run(&tt, &query(&tt, &["A"], &["C"], MON));
    assert_eq!(trains(&tt, &found), ["D"]);
    let j = &found[0];
    assert_eq!((j.departure, j.arrival, j.change_count()), (hm(8, 0), hm(11, 0), 0));
}

/// RESEARCH.md 9.1: arriving at X earlier is not always better when waits are
/// capped. P reaches X at 10:00, Q at 14:00, R leaves X at 19:00. With a 6 h
/// cap only Q then R works, though P arrives at X first.
#[test]
fn max_wait_trap_keeps_the_later_arrival() {
    let mut b = network(&["A", "X", "B"]);
    b.add_train("P", "", "", daily(), &[("A", hm(6, 0), hm(6, 0)), ("X", hm(10, 0), hm(10, 0))])
        .unwrap();
    b.add_train("Q", "", "", daily(), &[("A", hm(5, 0), hm(5, 0)), ("X", hm(14, 0), hm(14, 0))])
        .unwrap();
    b.add_train("R", "", "", daily(), &[("X", hm(19, 0), hm(19, 0)), ("B", hm(22, 0), hm(22, 0))])
        .unwrap();
    let tt = b.build();
    let q = query(&tt, &["A"], &["B"], MON);
    assert_eq!(trains(&tt, &run(&tt, &q)), ["Q+R"]);

    // With a 9 h cap P+R also works, and it leaves later, so it wins.
    let mut wide = q.clone();
    wide.limits = SearchLimits::new(1, 9 * 60).unwrap();
    assert_eq!(trains(&tt, &run(&tt, &wide)), ["P+R"]);

    // With a 4 h cap nothing works.
    let mut narrow = q.clone();
    narrow.limits = SearchLimits::new(1, 4 * 60).unwrap();
    assert!(run(&tt, &narrow).is_empty());
}

#[test]
fn zero_minute_change_is_allowed_and_flagged_tight() {
    let mut b = network(&["A", "X", "B"]);
    b.add_train("P", "", "", daily(), &[("A", hm(6, 0), hm(6, 0)), ("X", hm(10, 0), hm(10, 0))])
        .unwrap();
    b.add_train("R", "", "", daily(), &[("X", hm(10, 0), hm(10, 0)), ("B", hm(12, 0), hm(12, 0))])
        .unwrap();
    let tt = b.build();
    let found = run(&tt, &query(&tt, &["A"], &["B"], MON));
    assert_eq!(trains(&tt, &found), ["P+R"]);
    assert_eq!(found[0].changes[0].wait, 0);
    assert!(found[0].changes[0].tight);
    assert_eq!(found[0].tight_connections, 1);
}

#[test]
fn change_after_midnight_onto_next_days_train() {
    let mut b = network(&["A", "X", "B"]);
    // P leaves 22:00 and reaches X at 01:30 the next day; R leaves X daily at 03:00.
    b.add_train(
        "P",
        "",
        "",
        daily(),
        &[("A", hm(22, 0), hm(22, 0)), ("X", hm(25, 30), hm(25, 30))],
    )
    .unwrap();
    b.add_train("R", "", "", daily(), &[("X", hm(3, 0), hm(3, 0)), ("B", hm(5, 0), hm(5, 0))])
        .unwrap();
    let tt = b.build();
    let found = run(&tt, &query(&tt, &["A"], &["B"], MON));
    assert_eq!(trains(&tt, &found), ["P+R"]);
    let r = &found[0].legs[1];
    assert_eq!(r.service_day, MON + 1, "R must be the run of the next day");
    assert_eq!(found[0].arrival, 1440 + hm(5, 0));
}

/// A Monday-only train that passes the source on Tuesday is found on
/// Tuesday, and not on Wednesday.
#[test]
fn weekday_only_multi_day_train() {
    let mut b = network(&["O", "A", "B"]);
    let mondays = Service { first_day: MON - 30, last_day: MON + 30, weekdays: MONDAY };
    b.add_train(
        "W",
        "",
        "",
        mondays,
        &[("O", hm(20, 0), hm(20, 0)), ("A", hm(30, 0), hm(30, 10)), ("B", hm(50, 0), hm(50, 0))],
    )
    .unwrap();
    let tt = b.build();
    let tuesday = run(&tt, &query(&tt, &["A"], &["B"], MON + 1));
    assert_eq!(trains(&tt, &tuesday), ["W"]);
    assert_eq!(tuesday[0].legs[0].service_day, MON);
    assert_eq!(tuesday[0].departure, hm(6, 10));
    assert_eq!(tuesday[0].arrival, 1440 + hm(2, 0));
    assert!(run(&tt, &query(&tt, &["A"], &["B"], MON + 2)).is_empty());
    // From the origin it runs on Mondays only.
    assert_eq!(trains(&tt, &run(&tt, &query(&tt, &["O"], &["B"], MON))), ["W"]);
    assert!(run(&tt, &query(&tt, &["O"], &["B"], MON + 1)).is_empty());
}

#[test]
fn cross_station_change_needs_the_transfer_time() {
    let mut b = network(&["A", "X1", "X2", "B"]);
    b.add_train("P", "", "", daily(), &[("A", hm(6, 0), hm(6, 0)), ("X1", hm(10, 0), hm(10, 0))])
        .unwrap();
    // R1 leaves X2 too soon after the 60 min transfer; R2 is fine.
    b.add_train(
        "R1",
        "",
        "",
        daily(),
        &[("X2", hm(10, 45), hm(10, 45)), ("B", hm(12, 0), hm(12, 0))],
    )
    .unwrap();
    b.add_train(
        "R2",
        "",
        "",
        daily(),
        &[("X2", hm(11, 15), hm(11, 15)), ("B", hm(13, 0), hm(13, 0))],
    )
    .unwrap();
    b.add_transfer("X1", "X2", 60).unwrap();
    let tt = b.build();
    let found = run(&tt, &query(&tt, &["A"], &["B"], MON));
    assert_eq!(trains(&tt, &found), ["P+R2"]);
    let change = &found[0].changes[0];
    assert_eq!(tt.station(change.alight_at).code, "X1");
    assert_eq!(tt.station(change.board_at).code, "X2");
    assert_eq!((change.wait, change.transfer_minutes), (75, 60));
    assert!(change.tight, "15 min spare after the transfer is tight");
}

#[test]
fn departure_window_and_pareto_set() {
    let mut b = network(&["A", "B"]);
    b.add_train("E", "", "", daily(), &[("A", hm(6, 0), hm(6, 0)), ("B", hm(10, 0), hm(10, 0))])
        .unwrap();
    // Leaves later and arrives earlier: E is dominated.
    b.add_train("F", "", "", daily(), &[("A", hm(7, 0), hm(7, 0)), ("B", hm(9, 0), hm(9, 0))])
        .unwrap();
    b.add_train("G", "", "", daily(), &[("A", hm(18, 0), hm(18, 0)), ("B", hm(21, 0), hm(21, 0))])
        .unwrap();
    let tt = b.build();
    let mut q = query(&tt, &["A"], &["B"], MON);
    assert_eq!(trains(&tt, &run(&tt, &q)), ["F", "G"]);
    q.depart_after = hm(12, 0);
    assert_eq!(trains(&tt, &run(&tt, &q)), ["G"]);
    q.depart_after = hm(6, 30);
    q.depart_before = hm(7, 0);
    assert_eq!(trains(&tt, &run(&tt, &q)), ["F"], "both window ends are inclusive");
}

/// R3-Q5: journeys over twice as long as the fastest one are dropped.
#[test]
fn slow_journeys_are_dropped() {
    let mut b = network(&["A", "B"]);
    b.add_train("F", "", "", daily(), &[("A", hm(7, 0), hm(7, 0)), ("B", hm(9, 0), hm(9, 0))])
        .unwrap();
    b.add_train("S", "", "", daily(), &[("A", hm(12, 0), hm(12, 0)), ("B", hm(16, 1), hm(16, 1))])
        .unwrap();
    let tt = b.build();
    assert_eq!(trains(&tt, &run(&tt, &query(&tt, &["A"], &["B"], MON))), ["F"]);
}

#[test]
fn direct_beats_a_change_that_arrives_at_the_same_time() {
    let mut b = network(&["A", "X", "B"]);
    b.add_train(
        "D",
        "",
        "",
        daily(),
        &[("A", hm(8, 0), hm(8, 0)), ("X", hm(9, 0), hm(9, 0)), ("B", hm(12, 0), hm(12, 0))],
    )
    .unwrap();
    b.add_train("R", "", "", daily(), &[("X", hm(9, 30), hm(9, 30)), ("B", hm(12, 0), hm(12, 0))])
        .unwrap();
    let tt = b.build();
    assert_eq!(trains(&tt, &run(&tt, &query(&tt, &["A"], &["B"], MON))), ["D"]);
}

#[test]
fn no_changes_when_max_changes_is_zero() {
    let mut b = network(&["A", "X", "B"]);
    b.add_train("P", "", "", daily(), &[("A", hm(6, 0), hm(6, 0)), ("X", hm(10, 0), hm(10, 0))])
        .unwrap();
    b.add_train("R", "", "", daily(), &[("X", hm(11, 0), hm(11, 0)), ("B", hm(12, 0), hm(12, 0))])
        .unwrap();
    let tt = b.build();
    let mut q = query(&tt, &["A"], &["B"], MON);
    q.limits = SearchLimits::new(0, 360).unwrap();
    assert!(run(&tt, &q).is_empty());
}

#[test]
fn two_changes_when_allowed() {
    let mut b = network(&["A", "X", "Y", "B"]);
    b.add_train("P", "", "", daily(), &[("A", hm(6, 0), hm(6, 0)), ("X", hm(8, 0), hm(8, 0))])
        .unwrap();
    b.add_train("Q", "", "", daily(), &[("X", hm(9, 0), hm(9, 0)), ("Y", hm(10, 0), hm(10, 0))])
        .unwrap();
    b.add_train("R", "", "", daily(), &[("Y", hm(11, 0), hm(11, 0)), ("B", hm(12, 0), hm(12, 0))])
        .unwrap();
    let tt = b.build();
    let mut q = query(&tt, &["A"], &["B"], MON);
    assert!(run(&tt, &q).is_empty(), "needs two changes");
    q.limits = SearchLimits::new(2, 360).unwrap();
    assert_eq!(trains(&tt, &run(&tt, &q)), ["P+Q+R"]);
}

/// Two trains that share X and Y give one card, changing where the wait is
/// most comfortable, with the other station listed as an alternative.
#[test]
fn one_card_per_train_pair_with_alternatives() {
    let mut b = network(&["A", "X", "Y", "B"]);
    b.add_train(
        "P",
        "",
        "",
        daily(),
        &[("A", hm(6, 0), hm(6, 0)), ("X", hm(8, 0), hm(8, 5)), ("Y", hm(9, 0), hm(9, 0))],
    )
    .unwrap();
    b.add_train(
        "R",
        "",
        "",
        daily(),
        &[("X", hm(9, 30), hm(9, 35)), ("Y", hm(10, 15), hm(10, 20)), ("B", hm(12, 0), hm(12, 0))],
    )
    .unwrap();
    let tt = b.build();
    let found = run(&tt, &query(&tt, &["A"], &["B"], MON));
    assert_eq!(trains(&tt, &found), ["P+R"]);
    let j = &found[0];
    // X: arrive 08:00, leave 09:35 (95 min, comfortable). Y: 80 min, also
    // comfortable; the tie goes to the earlier change.
    assert_eq!(tt.station(j.changes[0].alight_at).code, "X");
    let alt: Vec<_> =
        j.alternatives[0].iter().map(|c| tt.station(c.alight_at).code.as_str()).collect();
    assert_eq!(alt, ["Y"]);
}

#[test]
fn city_to_city_uses_every_station() {
    let mut b = network(&["A1", "A2", "B1", "B2"]);
    b.add_train("S", "", "", daily(), &[("A2", hm(9, 0), hm(9, 0)), ("B1", hm(12, 0), hm(12, 0))])
        .unwrap();
    let tt = b.build();
    assert_eq!(trains(&tt, &run(&tt, &query(&tt, &["A1", "A2"], &["B1", "B2"], MON))), ["S"]);
}

#[test]
fn train_outside_its_date_range_is_ignored() {
    let mut b = network(&["A", "B"]);
    let ended = Service { first_day: MON - 30, last_day: MON - 1, weekdays: DAILY };
    b.add_train("Old", "", "", ended, &[("A", hm(8, 0), hm(8, 0)), ("B", hm(9, 0), hm(9, 0))])
        .unwrap();
    let tt = b.build();
    assert!(run(&tt, &query(&tt, &["A"], &["B"], MON)).is_empty());
}

/// A chain of five trains, each change after midnight of a new day, needs
/// four changes: found with 4, not with 3. Times keep counting from the
/// search date, so the last leg arrives on day 3.
#[test]
fn four_changes_across_three_midnights() {
    let mut b = network(&["A", "V", "W", "X", "Y", "B"]);
    let legs =
        [("P", "A", "V"), ("Q", "V", "W"), ("R", "W", "X"), ("S", "X", "Y"), ("T", "Y", "B")];
    for (i, (train, from, to)) in legs.iter().enumerate() {
        // Each train leaves at 22:00 + 3 h per leg and runs 3 h, crossing midnight on some.
        let dep = hm(22, 0) + i as i32 * hm(4, 0);
        let start = dep.rem_euclid(1440);
        b.add_train(
            train,
            "",
            "",
            daily(),
            &[(from, start, start), (to, start + hm(3, 0), start + hm(3, 0))],
        )
        .unwrap();
    }
    let tt = b.build();
    let mut q = query(&tt, &["A"], &["B"], MON);
    q.depart_after = hm(21, 0);
    q.limits = SearchLimits::new(3, 360).unwrap();
    assert!(run(&tt, &q).is_empty(), "needs four changes");
    q.limits = SearchLimits::new(4, 360).unwrap();
    let found = run(&tt, &q);
    assert_eq!(trains(&tt, &found), ["P+Q+R+S+T"]);
    let j = &found[0];
    assert_eq!(j.change_count(), 4);
    assert_eq!(j.departure, hm(22, 0));
    // 22:00 + 4 legs of 4 h + 3 h for the last = 17:00 two days later.
    assert_eq!(j.arrival, hm(22, 0) + 4 * hm(4, 0) + hm(3, 0));
    assert!(j.changes.iter().all(|c| c.wait == 60 && !c.tight));
    assert_eq!(j.total_wait, 4 * 60);
}

/// With more changes allowed, a slower many-change journey does not hide
/// the faster one, and journeys over twice the fastest are pruned.
#[test]
fn extra_changes_only_add_faster_or_fewer_change_options() {
    let mut b = network(&["A", "X", "Y", "B"]);
    // Direct, slow: 06:00 to 20:00.
    b.add_train("D", "", "", daily(), &[("A", hm(6, 0), hm(6, 0)), ("B", hm(20, 0), hm(20, 0))])
        .unwrap();
    // Two changes, faster: arrives 12:00.
    b.add_train("P", "", "", daily(), &[("A", hm(6, 0), hm(6, 0)), ("X", hm(7, 0), hm(7, 0))])
        .unwrap();
    b.add_train("Q", "", "", daily(), &[("X", hm(7, 30), hm(7, 30)), ("Y", hm(9, 0), hm(9, 0))])
        .unwrap();
    b.add_train("R", "", "", daily(), &[("Y", hm(10, 0), hm(10, 0)), ("B", hm(12, 0), hm(12, 0))])
        .unwrap();
    let tt = b.build();
    let mut q = query(&tt, &["A"], &["B"], MON);
    q.limits = SearchLimits::new(4, 360).unwrap();
    // The direct train takes 14 h, more than twice the 6 h of P+Q+R: dropped.
    assert_eq!(trains(&tt, &run(&tt, &q)), ["P+Q+R"]);
    q.limits = SearchLimits::new(0, 360).unwrap();
    assert_eq!(trains(&tt, &run(&tt, &q)), ["D"]);
}
