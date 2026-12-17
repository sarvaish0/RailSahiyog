//! Trip-based connection search for RailSahiyog.
//!
//! Stage 1 adds the timetable model, weekday-aware trip transfers and the
//! search itself (RESEARCH.md section 9). For now this crate only holds the
//! agreed search limits so CI has something real to build and test.

/// Limits on a search, as agreed in DECISIONS.md ("Agreed before grilling").
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct SearchLimits {
    /// Number of train changes allowed (0 to 4).
    pub max_changes: u8,
    /// Longest wait at a change station, in minutes (up to 24 h).
    pub max_wait_minutes: u16,
}

impl SearchLimits {
    pub const MAX_CHANGES: u8 = 4;
    pub const MAX_WAIT_MINUTES: u16 = 24 * 60;

    /// Builds limits, rejecting values outside the agreed ranges.
    pub fn new(max_changes: u8, max_wait_minutes: u16) -> Option<Self> {
        if max_changes > Self::MAX_CHANGES || max_wait_minutes > Self::MAX_WAIT_MINUTES {
            return None;
        }
        Some(Self { max_changes, max_wait_minutes })
    }
}

impl Default for SearchLimits {
    /// 1 change and a 6 h maximum wait.
    fn default() -> Self {
        Self { max_changes: 1, max_wait_minutes: 6 * 60 }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn defaults_match_decisions() {
        let limits = SearchLimits::default();
        assert_eq!(limits.max_changes, 1);
        assert_eq!(limits.max_wait_minutes, 360);
    }

    #[test]
    fn rejects_out_of_range_limits() {
        assert!(SearchLimits::new(4, 1440).is_some());
        assert!(SearchLimits::new(5, 60).is_none());
        assert!(SearchLimits::new(1, 1441).is_none());
    }
}
