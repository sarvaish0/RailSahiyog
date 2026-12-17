import { describe, expect, it } from 'vitest';
import { clearRecent, findSaved, loadRecent, RECENT_LIMIT, saveResults } from './recent';
import type { SearchQuery, SearchResponse } from './types';

class MemoryStore {
	data = new Map<string, string>();
	quota = Infinity;
	getItem(k: string) {
		return this.data.get(k) ?? null;
	}
	setItem(k: string, v: string) {
		if (v.length > this.quota) throw new Error('QuotaExceededError');
		this.data.set(k, v);
	}
	removeItem(k: string) {
		this.data.delete(k);
	}
}

const query = (to: string): SearchQuery => ({
	from: 'Mumbai',
	to,
	date: '2027-01-20',
	departAfter: '',
	maxChanges: 1,
	maxWaitMinutes: 360,
	reservedOnly: false,
	sort: 'best'
});
const response = { total: 0, journeys: [] } as unknown as SearchResponse;

describe('recent searches', () => {
	it('keeps the last 10, newest first, without duplicates', () => {
		const store = new MemoryStore();
		for (let i = 0; i < 12; i++) saveResults(store, query(`S${i}`), response, {});
		saveResults(store, query('S5'), response, {});
		const list = loadRecent(store);
		expect(list).toHaveLength(RECENT_LIMIT);
		expect(list[0].query.to).toBe('S5');
		expect(list.filter((s) => s.query.to === 'S5')).toHaveLength(1);
		expect(list.map((s) => s.query.to)).not.toContain('S0');
	});

	it('keeps results per sort order and merges seat results', () => {
		const store = new MemoryStore();
		const seat = { leg: 'k1' } as never;
		saveResults(store, query('X'), response, { k1: seat });
		saveResults(store, { ...query('X'), sort: 'fastest' }, response, {});
		const saved = findSaved(store, { ...query('X'), sort: 'shortest_wait' })!;
		expect(Object.keys(saved.results).sort()).toEqual(['best', 'fastest']);
		expect(saved.seats.k1).toEqual(seat);
	});

	it('drops the oldest searches when storage is full, and survives bad data', () => {
		const store = new MemoryStore();
		saveResults(store, query('A'), response, {});
		store.quota = 450;
		saveResults(store, query('B'), response, {});
		expect(loadRecent(store).map((s) => s.query.to)).toEqual(['B']);
		store.setItem('rs.recent.v1', '{not json');
		expect(loadRecent(store)).toEqual([]);
		clearRecent(store);
		expect(loadRecent(store)).toEqual([]);
	});
});
