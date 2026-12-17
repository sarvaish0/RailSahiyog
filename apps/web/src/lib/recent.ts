/** The last 10 searches, with their results, kept on the phone so they open
 * offline (DECISIONS.md R3-Q7). Nothing leaves the device (R2-Q5). */
import { searchKey } from './query';
import type { SearchQuery, SearchResponse, SeatResult } from './types';

export const RECENT_LIMIT = 10;
const KEY = 'rs.recent.v1';

export interface SavedSearch {
	key: string;
	query: SearchQuery;
	savedAt: string;
	/** Results per sort order, as last shown. */
	results: Partial<Record<SearchQuery['sort'], SearchResponse>>;
	seats: Record<string, SeatResult>;
}

type Store = Pick<Storage, 'getItem' | 'setItem' | 'removeItem'>;

export function loadRecent(store: Store): SavedSearch[] {
	try {
		const raw = store.getItem(KEY);
		const list: unknown = raw ? JSON.parse(raw) : [];
		return Array.isArray(list) ? (list as SavedSearch[]).slice(0, RECENT_LIMIT) : [];
	} catch {
		return [];
	}
}

function write(store: Store, list: SavedSearch[]): void {
	let items = list.slice(0, RECENT_LIMIT);
	// If the phone is out of space, drop the oldest results until it fits.
	while (items.length) {
		try {
			store.setItem(KEY, JSON.stringify(items));
			return;
		} catch {
			items = items.slice(0, -1);
		}
	}
	store.removeItem(KEY);
}

/** Saves results for a query, moving it to the top of the list. */
export function saveResults(
	store: Store,
	query: SearchQuery,
	response: SearchResponse,
	seats: Record<string, SeatResult>,
	now: Date = new Date()
): SavedSearch[] {
	const key = searchKey(query);
	const list = loadRecent(store);
	const old = list.find((s) => s.key === key);
	const entry: SavedSearch = {
		key,
		query: { ...query, sort: 'best' },
		savedAt: now.toISOString(),
		results: { ...old?.results, [query.sort]: response },
		seats: { ...old?.seats, ...seats }
	};
	const next = [entry, ...list.filter((s) => s.key !== key)];
	write(store, next);
	return next.slice(0, RECENT_LIMIT);
}

export function findSaved(store: Store, query: SearchQuery): SavedSearch | undefined {
	const key = searchKey(query);
	return loadRecent(store).find((s) => s.key === key);
}

export function clearRecent(store: Store): void {
	store.removeItem(KEY);
}
