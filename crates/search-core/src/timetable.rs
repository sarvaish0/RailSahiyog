//! The in-memory timetable the search runs on.
//!
//! Times are whole minutes. A train's stop times are offsets from midnight of
//! its *service day* (the day it starts from its origin), so a stop reached on
//! the second night of a run has an offset above 1,440. Days are counted from
//! 1 January 1970 (day 0, a Thursday).

use std::collections::HashMap;
use std::fmt;

/// Index of a station in [`Timetable::stations`].
pub type StationIdx = u32;
/// Index of a train in [`Timetable::trains`].
pub type TrainIdx = u32;

pub const MINUTES_PER_DAY: i32 = 1440;

/// Day of the week of a day number, Monday = 0 to Sunday = 6.
pub fn weekday(day: i32) -> u8 {
    // Day 0 (1970-01-01) was a Thursday.
    (day + 3).rem_euclid(7) as u8
}

/// The days a train starts its run from the origin.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Service {
    /// First service day (inclusive).
    pub first_day: i32,
    /// Last service day (inclusive).
    pub last_day: i32,
    /// Bit 0 is Monday, bit 6 is Sunday.
    pub weekdays: u8,
}

impl Service {
    pub fn runs_on(&self, day: i32) -> bool {
        day >= self.first_day && day <= self.last_day && self.weekdays & (1 << weekday(day)) != 0
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Station {
    pub code: String,
    pub name: String,
    /// Latitude and longitude in degrees, if known.
    pub coords: Option<(f64, f64)>,
}

#[derive(Debug, Clone, PartialEq)]
pub struct Train {
    pub number: String,
    pub name: String,
    pub category: String,
    pub service: Service,
    /// Range of this train's stops in the timetable's stop arrays.
    first_stop: u32,
    stop_count: u32,
}

/// One stop of a train, as seen from outside the timetable.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct StopTime {
    pub station: StationIdx,
    /// Minutes after midnight of the service day.
    pub arrival: i32,
    pub departure: i32,
}

/// A departure from a station, in the per-station index.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) struct DepartureEvent {
    /// Minute of the day the train leaves (0 to 1,439).
    pub time_of_day: u16,
    /// Whole days between the service day and the day it leaves this station.
    pub day_offset: u16,
    pub train: TrainIdx,
    /// Position of the stop within the train's stop list.
    pub stop: u16,
}

/// A change between two different stations in the same city.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Transfer {
    pub to: StationIdx,
    pub minutes: u16,
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BuildError {
    UnknownStation(String),
    DuplicateStation(String),
    BadTrain { number: String, reason: &'static str },
    BadTransfer(String),
}

impl fmt::Display for BuildError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            BuildError::UnknownStation(code) => write!(f, "unknown station {code}"),
            BuildError::DuplicateStation(code) => write!(f, "station {code} added twice"),
            BuildError::BadTrain { number, reason } => write!(f, "train {number}: {reason}"),
            BuildError::BadTransfer(reason) => write!(f, "bad transfer: {reason}"),
        }
    }
}

impl std::error::Error for BuildError {}

/// Collects stations, trains and transfers, then builds a [`Timetable`].
#[derive(Debug, Default)]
pub struct TimetableBuilder {
    version: String,
    stations: Vec<Station>,
    by_code: HashMap<String, StationIdx>,
    trains: Vec<Train>,
    stops: Vec<StopTime>,
    transfers: Vec<(StationIdx, StationIdx, u16)>,
}

impl TimetableBuilder {
    pub fn new(version: impl Into<String>) -> Self {
        Self { version: version.into(), ..Self::default() }
    }

    pub fn add_station(
        &mut self,
        code: &str,
        name: &str,
        coords: Option<(f64, f64)>,
    ) -> Result<StationIdx, BuildError> {
        if self.by_code.contains_key(code) {
            return Err(BuildError::DuplicateStation(code.to_owned()));
        }
        let idx = self.stations.len() as StationIdx;
        self.stations.push(Station { code: code.to_owned(), name: name.to_owned(), coords });
        self.by_code.insert(code.to_owned(), idx);
        Ok(idx)
    }

    /// Adds a train. `stops` holds (station code, arrival, departure) in running
    /// order, in minutes after midnight of the service day.
    pub fn add_train(
        &mut self,
        number: &str,
        name: &str,
        category: &str,
        service: Service,
        stops: &[(&str, i32, i32)],
    ) -> Result<TrainIdx, BuildError> {
        let resolved = stops
            .iter()
            .map(|&(code, arrival, departure)| {
                let station = self.station_idx(code)?;
                Ok(StopTime { station, arrival, departure })
            })
            .collect::<Result<Vec<_>, BuildError>>()?;
        self.add_train_resolved(number, name, category, service, resolved)
    }

    /// Same as [`Self::add_train`] with station indices instead of codes.
    pub fn add_train_resolved(
        &mut self,
        number: &str,
        name: &str,
        category: &str,
        service: Service,
        stops: Vec<StopTime>,
    ) -> Result<TrainIdx, BuildError> {
        let bad = |reason| BuildError::BadTrain { number: number.to_owned(), reason };
        if stops.len() < 2 {
            return Err(bad("needs at least two stops"));
        }
        if stops.len() > u16::MAX as usize {
            return Err(bad("too many stops"));
        }
        if service.weekdays & 0x7f == 0 || service.first_day > service.last_day {
            return Err(bad("runs on no day"));
        }
        let mut previous = i32::MIN;
        for stop in &stops {
            if stop.station as usize >= self.stations.len() {
                return Err(bad("unknown station index"));
            }
            if stop.arrival < previous || stop.departure < stop.arrival || stop.arrival < 0 {
                return Err(bad("stop times go backwards"));
            }
            previous = stop.departure;
        }
        let idx = self.trains.len() as TrainIdx;
        self.trains.push(Train {
            number: number.to_owned(),
            name: name.to_owned(),
            category: category.to_owned(),
            service,
            first_stop: self.stops.len() as u32,
            stop_count: stops.len() as u32,
        });
        self.stops.extend(stops);
        Ok(idx)
    }

    /// Allows changing from `from` to `to` (one direction) in `minutes`.
    pub fn add_transfer(&mut self, from: &str, to: &str, minutes: u16) -> Result<(), BuildError> {
        let (a, b) = (self.station_idx(from)?, self.station_idx(to)?);
        if a == b {
            return Err(BuildError::BadTransfer(format!("{from} to itself")));
        }
        self.transfers.push((a, b, minutes));
        Ok(())
    }

    fn station_idx(&self, code: &str) -> Result<StationIdx, BuildError> {
        self.by_code.get(code).copied().ok_or_else(|| BuildError::UnknownStation(code.to_owned()))
    }

    pub fn build(self) -> Timetable {
        let mut departures: Vec<Vec<DepartureEvent>> = vec![Vec::new(); self.stations.len()];
        for (t, train) in self.trains.iter().enumerate() {
            let stops = &self.stops[train.first_stop as usize..][..train.stop_count as usize];
            // The last stop has no departure anyone can board.
            for (pos, stop) in stops.iter().enumerate().take(stops.len() - 1) {
                departures[stop.station as usize].push(DepartureEvent {
                    time_of_day: stop.departure.rem_euclid(MINUTES_PER_DAY) as u16,
                    day_offset: stop.departure.div_euclid(MINUTES_PER_DAY) as u16,
                    train: t as TrainIdx,
                    stop: pos as u16,
                });
            }
        }
        for list in &mut departures {
            list.sort_unstable_by_key(|e| (e.time_of_day, e.train, e.stop));
        }

        let mut transfers: Vec<Vec<Transfer>> = vec![Vec::new(); self.stations.len()];
        for (from, to, minutes) in self.transfers {
            let list = &mut transfers[from as usize];
            match list.iter_mut().find(|t| t.to == to) {
                Some(existing) => existing.minutes = existing.minutes.min(minutes),
                None => list.push(Transfer { to, minutes }),
            }
        }

        Timetable {
            version: self.version,
            stations: self.stations,
            by_code: self.by_code,
            trains: self.trains,
            stops: self.stops,
            departures,
            transfers,
        }
    }
}

/// Stations, trains and per-station departure lists, ready to search.
#[derive(Debug)]
pub struct Timetable {
    version: String,
    stations: Vec<Station>,
    by_code: HashMap<String, StationIdx>,
    trains: Vec<Train>,
    stops: Vec<StopTime>,
    departures: Vec<Vec<DepartureEvent>>,
    transfers: Vec<Vec<Transfer>>,
}

impl Timetable {
    pub fn version(&self) -> &str {
        &self.version
    }

    pub fn stations(&self) -> &[Station] {
        &self.stations
    }

    pub fn station(&self, idx: StationIdx) -> &Station {
        &self.stations[idx as usize]
    }

    pub fn station_by_code(&self, code: &str) -> Option<StationIdx> {
        self.by_code.get(code).copied()
    }

    pub fn trains(&self) -> &[Train] {
        &self.trains
    }

    pub fn train(&self, idx: TrainIdx) -> &Train {
        &self.trains[idx as usize]
    }

    pub fn stops(&self, train: TrainIdx) -> &[StopTime] {
        let t = &self.trains[train as usize];
        &self.stops[t.first_stop as usize..][..t.stop_count as usize]
    }

    pub fn transfers_from(&self, station: StationIdx) -> &[Transfer] {
        &self.transfers[station as usize]
    }

    /// Minutes needed to change from `from` to `to`: 0 at the same station.
    pub fn transfer_minutes(&self, from: StationIdx, to: StationIdx) -> Option<u16> {
        if from == to {
            return Some(0);
        }
        self.transfers[from as usize].iter().find(|t| t.to == to).map(|t| t.minutes)
    }

    pub(crate) fn departures_at(&self, station: StationIdx) -> &[DepartureEvent] {
        &self.departures[station as usize]
    }

    /// Calls `visit(train, stop position, service day, departure)` for every
    /// train that leaves `station` between `earliest` and `latest` (inclusive).
    /// Times are minutes after midnight of `base_day`.
    pub(crate) fn for_each_departure(
        &self,
        station: StationIdx,
        base_day: i32,
        earliest: i32,
        latest: i32,
        mut visit: impl FnMut(TrainIdx, u16, i32, i32),
    ) {
        if latest < earliest {
            return;
        }
        let events = self.departures_at(station);
        if events.is_empty() {
            return;
        }
        let first_day = earliest.div_euclid(MINUTES_PER_DAY);
        let last_day = latest.div_euclid(MINUTES_PER_DAY);
        for day in first_day..=last_day {
            let day_start = day * MINUTES_PER_DAY;
            let lo = (earliest - day_start).max(0) as u16;
            let hi = (latest - day_start).min(MINUTES_PER_DAY - 1) as u16;
            let start = events.partition_point(|e| e.time_of_day < lo);
            for event in events[start..].iter().take_while(|e| e.time_of_day <= hi) {
                let service_day = base_day + day - i32::from(event.day_offset);
                if self.trains[event.train as usize].service.runs_on(service_day) {
                    let departure = day_start + i32::from(event.time_of_day);
                    visit(event.train, event.stop, service_day, departure);
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const DAILY: u8 = 0x7f;

    #[test]
    fn weekday_of_known_dates() {
        assert_eq!(weekday(0), 3); // 1970-01-01, Thursday
        assert_eq!(weekday(20_819), 4); // 2027-01-01, Friday
        assert_eq!(weekday(-1), 2); // 1969-12-31, Wednesday
    }

    #[test]
    fn departures_cross_midnight_and_days() {
        let mut b = TimetableBuilder::new("t");
        b.add_station("A", "A", None).unwrap();
        b.add_station("B", "B", None).unwrap();
        b.add_station("C", "C", None).unwrap();
        let service = Service { first_day: 100, last_day: 200, weekdays: DAILY };
        // Leaves A 23:00, B next day 02:00, reaches C two days later.
        b.add_train(
            "1",
            "One",
            "x",
            service,
            &[("A", 1380, 1380), ("B", 1550, 1560), ("C", 2900, 2900)],
        )
        .unwrap();
        let tt = b.build();
        let b_idx = tt.station_by_code("B").unwrap();
        let mut seen = Vec::new();
        // On day 150, B is passed at 02:00 by the run that started on day 149.
        tt.for_each_departure(b_idx, 150, 0, 1439, |t, s, day, dep| seen.push((t, s, day, dep)));
        assert_eq!(seen, vec![(0, 1, 149, 120)]);
        // Outside the service range there is nothing.
        seen.clear();
        tt.for_each_departure(b_idx, 100, 0, 1439, |t, s, day, dep| seen.push((t, s, day, dep)));
        assert!(seen.is_empty());
    }
}
