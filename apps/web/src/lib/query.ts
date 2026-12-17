/** Search query <-> URL and API parameters, and the defaults from
 * DECISIONS.md ("Agreed before grilling"). */
import type { SearchQuery, SortOrder } from './types';

export const DEFAULT_MAX_CHANGES = 1;
export const MAX_CHANGES = 4;
export const DEFAULT_MAX_WAIT = 360;
export const MAX_WAIT = 24 * 60;
export const WAIT_CHOICES = [60, 120, 180, 360, 540, 720, 1080, 1440];
export const SORTS: SortOrder[] = ['best', 'fastest', 'fewest_changes', 'shortest_wait'];

const TIME = /^([01]\d|2[0-3]):[0-5]\d$/;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

function int(value: string | null, fallback: number, min: number, max: number): number {
	const n = value === null ? NaN : Number(value);
	return Number.isInteger(n) && n >= min && n <= max ? n : fallback;
}

/** Reads a query from the app's own URL; null when from, to or date is missing. */
export function queryFromParams(p: Pick<URLSearchParams, 'get'>): SearchQuery | null {
	const from = p.get('from')?.trim();
	const to = p.get('to')?.trim();
	const date = p.get('date') ?? '';
	if (!from || !to || !DATE.test(date)) return null;
	const sort = p.get('sort') as SortOrder | null;
	const after = p.get('after') ?? '';
	return {
		from,
		to,
		date,
		departAfter: TIME.test(after) ? after : '',
		maxChanges: int(p.get('changes'), DEFAULT_MAX_CHANGES, 0, MAX_CHANGES),
		maxWaitMinutes: int(p.get('wait'), DEFAULT_MAX_WAIT, 0, MAX_WAIT),
		reservedOnly: p.get('reserved') === '1',
		sort: sort && SORTS.includes(sort) ? sort : 'best'
	};
}

/** The app's URL parameters for a query (short names, defaults left out). */
export function queryToParams(q: SearchQuery): URLSearchParams {
	const p = new URLSearchParams({ from: q.from, to: q.to, date: q.date });
	if (q.departAfter) p.set('after', q.departAfter);
	if (q.maxChanges !== DEFAULT_MAX_CHANGES) p.set('changes', String(q.maxChanges));
	if (q.maxWaitMinutes !== DEFAULT_MAX_WAIT) p.set('wait', String(q.maxWaitMinutes));
	if (q.reservedOnly) p.set('reserved', '1');
	if (q.sort !== 'best') p.set('sort', q.sort);
	return p;
}

/** Parameters for the API's /search and /search/stream. */
export function apiParams(
	q: SearchQuery,
	seatClass: string,
	offset = 0,
	limit = 10
): URLSearchParams {
	const p = new URLSearchParams({
		from: q.from,
		to: q.to,
		date: q.date,
		max_changes: String(q.maxChanges),
		max_wait_minutes: String(q.maxWaitMinutes),
		sort: q.sort,
		limit: String(limit),
		offset: String(offset),
		class: seatClass
	});
	if (q.departAfter) p.set('depart_after', q.departAfter);
	if (q.reservedOnly) p.set('reserved_only', 'true');
	return p;
}

/** Identity of a search, ignoring sort: saved searches are keyed by this. */
export function searchKey(q: SearchQuery): string {
	return [q.from, q.to, q.date, q.departAfter, q.maxChanges, q.maxWaitMinutes, q.reservedOnly]
		.join('|')
		.toLowerCase();
}

/** A journey's id in links: its legs' seat keys. */
export function journeyId(legs: { seat_key: string }[]): string {
	return legs.map((l) => l.seat_key).join('~');
}
