/** Shapes of the RailSahiyog API (services/api/src/railsahiyog_api/models.py
 * and seats/types.py). Times are ISO strings in IST (+05:30). */

export type SortOrder = 'best' | 'fastest' | 'fewest_changes' | 'shortest_wait';
export type Booking = 'open' | 'not_open_yet' | 'departed' | 'unreserved';
export type SeatCheck = 'auto' | 'button' | 'none';

export interface StationRef {
	code: string;
	name: string;
}

export interface Place {
	kind: 'station' | 'city';
	name: string;
	stations: StationRef[];
}

export interface Leg {
	train: string;
	train_name: string;
	category: string;
	unreserved: boolean;
	train_start_date: string;
	board: StationRef;
	alight: StationRef;
	departure: string;
	arrival: string;
	duration_minutes: number;
	seat_key: string;
	booking: Booking;
	booking_opens_on: string | null;
}

export interface Change {
	alight_at: StationRef;
	board_at: StationRef;
	cross_station: boolean;
	transfer_minutes: number;
	transfer_checked: boolean;
	arrival: string;
	departure: string;
	wait_minutes: number;
	tight: boolean;
}

export interface ChangePoint {
	recommended: Change;
	alternatives: Change[];
}

export interface Journey {
	departure: string;
	arrival: string;
	duration_minutes: number;
	changes: number;
	total_wait_minutes: number;
	tight_connections: number;
	legs: Leg[];
	change_points: ChangePoint[];
	seat_check: SeatCheck;
}

export interface SeatsInfo {
	provider: string;
	sample_data: boolean;
	preferred_class: string;
	auto_checks: boolean;
}

export interface SearchResponse {
	timetable_version: string;
	attribution: string;
	origin: Place;
	destination: Place;
	date: string;
	depart_after: string;
	depart_before: string;
	max_changes: number;
	max_wait_minutes: number;
	sort: SortOrder;
	total: number;
	offset: number;
	journeys: Journey[];
	seats: SeatsInfo | null;
}

export type SeatKind = 'available' | 'rac' | 'waitlist' | 'regret' | 'not_available' | 'unknown';
export type LegStatus =
	| 'checked'
	| 'unreserved'
	| 'not_open_yet'
	| 'departed'
	| 'not_checked'
	| 'budget_exhausted'
	| 'error';

export interface ClassAvailability {
	class_code: string;
	status: string;
	kind: SeatKind;
	count: number | null;
}

export interface SeatResult {
	leg: string;
	status: LegStatus;
	preferred_class: string;
	classes: ClassAvailability[];
	has_seats: boolean | null;
	provider: string | null;
	authoritative: boolean;
	cached: boolean;
	checked_at: string | null;
	booking_opens_on: string | null;
	message: string | null;
}

/** GET /stations: [code, name, latitude, longitude, trains calling there]. */
export type StationRow = [string, string, number, number, number];

export interface CityEntry {
	name: string;
	aliases: string[];
	stations: string[];
}

export interface StationList {
	timetable_version: string;
	attribution: string;
	stations: StationRow[];
	cities: CityEntry[];
}

/** What the person asked for; also the key of a saved search. */
export interface SearchQuery {
	from: string;
	to: string;
	date: string;
	departAfter: string;
	maxChanges: number;
	maxWaitMinutes: number;
	reservedOnly: boolean;
	sort: SortOrder;
}

export const SEAT_CLASSES = ['1A', '2A', '3A', '3E', 'SL', 'CC', 'EC', '2S'] as const;
export type SeatClass = (typeof SEAT_CLASSES)[number];
