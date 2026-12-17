import { describe, expect, it } from 'vitest';
import { apiParams, queryFromParams, queryToParams, searchKey } from './query';

describe('search query', () => {
	it('round-trips through the URL with defaults left out', () => {
		const q = queryFromParams(new URLSearchParams('from=Mumbai&to=NDLS&date=2027-01-20'))!;
		expect(q).toMatchObject({ maxChanges: 1, maxWaitMinutes: 360, sort: 'best' });
		expect(queryToParams(q).toString()).toBe('from=Mumbai&to=NDLS&date=2027-01-20');
		const full = { ...q, departAfter: '07:00', maxChanges: 4, maxWaitMinutes: 1440 };
		expect(queryFromParams(queryToParams({ ...full, reservedOnly: true }))).toEqual({
			...full,
			reservedOnly: true
		});
	});

	it('ignores values out of range', () => {
		const q = queryFromParams(
			new URLSearchParams('from=A&to=B&date=2027-01-20&changes=9&wait=5000&after=25:00&sort=x')
		)!;
		expect(q).toMatchObject({ maxChanges: 1, maxWaitMinutes: 360, departAfter: '', sort: 'best' });
		expect(queryFromParams(new URLSearchParams('from=A&date=2027-01-20'))).toBeNull();
	});

	it('builds API parameters', () => {
		const q = queryFromParams(new URLSearchParams('from=A&to=B&date=2027-01-20&reserved=1'))!;
		const p = apiParams(q, 'SL', 10);
		expect(p.get('reserved_only')).toBe('true');
		expect(p.get('offset')).toBe('10');
		expect(p.get('class')).toBe('SL');
		expect(p.has('depart_after')).toBe(false);
	});

	it('keys saved searches without the sort order', () => {
		const q = queryFromParams(new URLSearchParams('from=A&to=B&date=2027-01-20'))!;
		expect(searchKey(q)).toBe(searchKey({ ...q, sort: 'fastest' }));
	});
});
