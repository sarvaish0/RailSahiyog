import { describe, expect, it } from 'vitest';
import { addDays, clock, dayOffset, hoursMinutes, minutesBetween, todayInIndia } from './format';

describe('time formatting', () => {
	it('reads IST clock times straight from the API string', () => {
		expect(clock('2027-01-20T00:48:00+05:30')).toBe('00:48');
	});

	it('counts days after the travel date', () => {
		expect(dayOffset('2027-01-21T05:10:00+05:30', '2027-01-20')).toBe(1);
		expect(dayOffset('2027-02-01T05:10:00+05:30', '2027-01-31')).toBe(1);
		expect(dayOffset('2027-01-20T23:59:00+05:30', '2027-01-20')).toBe(0);
	});

	it('measures minutes across midnight', () => {
		expect(minutesBetween('2027-01-20T23:50:00+05:30', '2027-01-21T00:20:00+05:30')).toBe(30);
		expect(hoursMinutes(1367)).toEqual({ h: 22, m: 47 });
	});

	it('uses the date in India, not UTC', () => {
		// 20:00 UTC on 17 Dec is 01:30 on 18 Dec in India.
		expect(todayInIndia(new Date('2026-12-17T20:00:00Z'))).toBe('2026-12-18');
		expect(addDays('2026-12-31', 1)).toBe('2027-01-01');
	});
});
