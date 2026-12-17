//! `railsahiyog_search`: the search core as a Python module (PyO3).
//!
//! The API builds a [`Timetable`] once at startup from the timetable build
//! file, then calls [`Timetable::search`] per request. The search releases the
//! GIL, so several requests can search at the same time.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList};

use search_core::search::{Change, Journey, Leg};
use search_core::{
    Query, SearchLimits, SearchOptions, Service, SortBy, StopTime, TimetableBuilder,
};

type StationRow = (String, String, Option<f64>, Option<f64>);
type TrainRow = (String, String, String, i32, i32, u8, Vec<(u32, i32, i32)>);

/// A timetable loaded into the search core.
#[pyclass(frozen)]
struct Timetable {
    inner: search_core::Timetable,
}

#[pymethods]
impl Timetable {
    /// `stations`: (code, name, lat, lon). `trains`: (number, name, category,
    /// first service day, last service day, weekday bits Monday = 1, stops),
    /// with stops as (station index, arrival, departure) in minutes after
    /// midnight of the service day. `transfers`: (from index, to index, minutes).
    #[new]
    fn new(
        version: &str,
        stations: Vec<StationRow>,
        trains: Vec<TrainRow>,
        transfers: Vec<(u32, u32, u16)>,
    ) -> PyResult<Self> {
        let err = |e: search_core::BuildError| PyValueError::new_err(e.to_string());
        let mut b = TimetableBuilder::new(version);
        for (code, name, lat, lon) in &stations {
            let coords = lat.zip(*lon);
            b.add_station(code, name, coords).map_err(err)?;
        }
        for (number, name, category, first_day, last_day, weekdays, stops) in trains {
            let service = Service { first_day, last_day, weekdays };
            let stops = stops
                .into_iter()
                .map(|(station, arrival, departure)| StopTime { station, arrival, departure })
                .collect();
            b.add_train_resolved(&number, &name, &category, service, stops).map_err(err)?;
        }
        for (from, to, minutes) in transfers {
            let code = |i: u32| {
                stations
                    .get(i as usize)
                    .map(|s| s.0.as_str())
                    .ok_or_else(|| PyValueError::new_err(format!("bad station index {i}")))
            };
            b.add_transfer(code(from)?, code(to)?, minutes).map_err(err)?;
        }
        Ok(Self { inner: b.build() })
    }

    #[getter]
    fn version(&self) -> &str {
        self.inner.version()
    }

    #[getter]
    fn station_count(&self) -> usize {
        self.inner.stations().len()
    }

    #[getter]
    fn train_count(&self) -> usize {
        self.inner.trains().len()
    }

    fn station_index(&self, code: &str) -> Option<u32> {
        self.inner.station_by_code(code)
    }

    /// Searches journeys. Times in the result are minutes after midnight of
    /// `date` (days since 1970-01-01). `sort` is best, fastest,
    /// fewest_changes or shortest_wait. `options` overrides any
    /// [`SearchOptions`] field by name.
    #[pyo3(signature = (
        sources, targets, date, depart_after=0, depart_before=1439,
        max_changes=1, max_wait_minutes=360, sort="best", options=None
    ))]
    #[allow(clippy::too_many_arguments)]
    fn search<'py>(
        &self,
        py: Python<'py>,
        sources: Vec<u32>,
        targets: Vec<u32>,
        date: i32,
        depart_after: i32,
        depart_before: i32,
        max_changes: u8,
        max_wait_minutes: u16,
        sort: &str,
        options: Option<&Bound<'py, PyDict>>,
    ) -> PyResult<Bound<'py, PyDict>> {
        let limits = SearchLimits::new(max_changes, max_wait_minutes)
            .ok_or_else(|| PyValueError::new_err("max_changes or max_wait_minutes out of range"))?;
        let sort = match sort {
            "best" => SortBy::Best,
            "fastest" => SortBy::Fastest,
            "fewest_changes" => SortBy::FewestChanges,
            "shortest_wait" => SortBy::ShortestWait,
            other => return Err(PyValueError::new_err(format!("unknown sort {other:?}"))),
        };
        let count = self.inner.stations().len() as u32;
        if sources.iter().chain(&targets).any(|&s| s >= count) {
            return Err(PyValueError::new_err("station index out of range"));
        }
        if !(0..1440).contains(&depart_after) || !(0..1440).contains(&depart_before) {
            return Err(PyValueError::new_err("departure window must be within the day"));
        }
        let opts = read_options(options)?;
        let query = Query { sources, targets, date, depart_after, depart_before, limits };
        let inner = &self.inner;
        let result = py.detach(|| search_core::search(inner, &query, &opts, sort));

        let journeys = PyList::empty(py);
        for journey in &result.journeys {
            journeys.append(self.journey_dict(py, journey)?)?;
        }
        let out = PyDict::new(py);
        out.set_item("journeys", journeys)?;
        out.set_item("states_explored", result.states_explored)?;
        Ok(out)
    }
}

impl Timetable {
    fn code(&self, station: u32) -> &str {
        &self.inner.station(station).code
    }

    fn journey_dict<'py>(&self, py: Python<'py>, j: &Journey) -> PyResult<Bound<'py, PyDict>> {
        let d = PyDict::new(py);
        let legs = PyList::empty(py);
        for leg in &j.legs {
            legs.append(self.leg_dict(py, leg)?)?;
        }
        let changes = PyList::empty(py);
        for c in &j.changes {
            changes.append(self.change_dict(py, c)?)?;
        }
        let alternatives = PyList::empty(py);
        for options in &j.alternatives {
            let list = PyList::empty(py);
            for c in options {
                list.append(self.change_dict(py, c)?)?;
            }
            alternatives.append(list)?;
        }
        d.set_item("legs", legs)?;
        d.set_item("changes", changes)?;
        d.set_item("alternatives", alternatives)?;
        d.set_item("departure", j.departure)?;
        d.set_item("arrival", j.arrival)?;
        d.set_item("duration", j.duration())?;
        d.set_item("total_wait", j.total_wait)?;
        d.set_item("tight_connections", j.tight_connections)?;
        d.set_item("cost", j.cost)?;
        Ok(d)
    }

    fn leg_dict<'py>(&self, py: Python<'py>, leg: &Leg) -> PyResult<Bound<'py, PyDict>> {
        let train = self.inner.train(leg.train);
        let d = PyDict::new(py);
        d.set_item("train", &train.number)?;
        d.set_item("train_name", &train.name)?;
        d.set_item("category", &train.category)?;
        d.set_item("service_day", leg.service_day)?;
        d.set_item("from", self.code(leg.from))?;
        d.set_item("to", self.code(leg.to))?;
        d.set_item("board_stop", leg.board_stop)?;
        d.set_item("alight_stop", leg.alight_stop)?;
        d.set_item("departure", leg.departure)?;
        d.set_item("arrival", leg.arrival)?;
        Ok(d)
    }

    fn change_dict<'py>(&self, py: Python<'py>, c: &Change) -> PyResult<Bound<'py, PyDict>> {
        let d = PyDict::new(py);
        d.set_item("alight_at", self.code(c.alight_at))?;
        d.set_item("board_at", self.code(c.board_at))?;
        d.set_item("arrival", c.arrival)?;
        d.set_item("departure", c.departure)?;
        d.set_item("wait", c.wait)?;
        d.set_item("transfer_minutes", c.transfer_minutes)?;
        d.set_item("tight", c.tight)?;
        Ok(d)
    }
}

fn read_options(options: Option<&Bound<'_, PyDict>>) -> PyResult<SearchOptions> {
    let mut o = SearchOptions::default();
    let Some(dict) = options else {
        return Ok(o);
    };
    for (key, value) in dict.iter() {
        let key: String = key.extract()?;
        match key.as_str() {
            "detour_alpha" => o.detour_alpha = value.extract()?,
            "short_trip_alpha" => o.short_trip_alpha = value.extract()?,
            "short_trip_km" => o.short_trip_km = value.extract()?,
            "long_trip_km" => o.long_trip_km = value.extract()?,
            "detour_slack_km" => o.detour_slack_km = value.extract()?,
            "duration_factor" => o.duration_factor = value.extract()?,
            "max_duration_minutes" => o.max_duration_minutes = value.extract()?,
            "tight_connection_minutes" => o.tight_connection_minutes = value.extract()?,
            "change_penalty_minutes" => o.change_penalty_minutes = value.extract()?,
            "tight_penalty_minutes" => o.tight_penalty_minutes = value.extract()?,
            "comfortable_wait_minutes" => o.comfortable_wait_minutes = value.extract()?,
            other => return Err(PyValueError::new_err(format!("unknown search option {other:?}"))),
        }
    }
    Ok(o)
}

#[pymodule]
fn railsahiyog_search(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Timetable>()?;
    m.add("MAX_CHANGES", SearchLimits::MAX_CHANGES)?;
    m.add("MAX_WAIT_MINUTES", SearchLimits::MAX_WAIT_MINUTES)?;
    Ok(())
}
