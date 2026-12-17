//! Great-circle distances for the detour ellipse (DECISIONS.md R3-Q5).

use crate::timetable::{StationIdx, Timetable};

const EARTH_RADIUS_KM: f64 = 6371.0;

/// Haversine distance in kilometres between two (latitude, longitude) points.
pub fn distance_km(a: (f64, f64), b: (f64, f64)) -> f64 {
    let (lat1, lon1) = (a.0.to_radians(), a.1.to_radians());
    let (lat2, lon2) = (b.0.to_radians(), b.1.to_radians());
    let h = ((lat2 - lat1) / 2.0).sin().powi(2)
        + lat1.cos() * lat2.cos() * ((lon2 - lon1) / 2.0).sin().powi(2);
    2.0 * EARTH_RADIUS_KM * h.sqrt().asin()
}

/// Shortest distance from `at` to any of `stations` that has coordinates.
pub fn min_distance_km(tt: &Timetable, stations: &[StationIdx], at: (f64, f64)) -> Option<f64> {
    stations
        .iter()
        .filter_map(|&s| tt.station(s).coords)
        .map(|c| distance_km(c, at))
        .min_by(f64::total_cmp)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn new_delhi_to_mumbai_central_is_about_1160_km() {
        let d = distance_km((28.642464, 77.220154), (18.970727, 72.819443));
        assert!((1150.0..1180.0).contains(&d), "{d}");
    }
}
