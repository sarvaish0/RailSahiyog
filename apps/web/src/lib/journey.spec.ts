import { describe, expect, it } from 'vitest';
import {
	categoryName,
	changeMarker,
	journeyHasSeats,
	journeySea,
	seaState,
	stripParts,
	visibleLabels
} from './journey';
import type { Journey, SeatResult } from './types';

const leg = (
	train: string,
	from: string,
	to: string,
	dep: string,
	arr: string,
	mins: number,
	unreserved = false
) => ({
	train,
	train_name: `${train} EXP`,
	category: 'mail_express',
	unreserved,
	train_start_date: '2027-01-20',
	board: { code: from, name: from },
	alight: { code: to, name: to },
	departure: dep,
	arrival: arr,
	duration_minutes: mins,
	seat_key: `${train}-${from}-${to}-20270120`,
	booking: 'open' as const,
	booking_opens_on: null
});

const journey: Journey = {
	departure: '2027-01-20T00:48:00+05:30',
	arrival: '2027-01-20T23:35:00+05:30',
	duration_minutes: 1367,
	changes: 1,
	total_wait_minutes: 5,
	tight_connections: 1,
	legs: [
		leg('19019', 'BVI', 'KOTA', '2027-01-20T00:48:00+05:30', '2027-01-20T17:45:00+05:30', 1017),
		leg('12401', 'KOTA', 'NZM', '2027-01-20T17:50:00+05:30', '2027-01-20T23:35:00+05:30', 345)
	],
	change_points: [
		{
			recommended: {
				alight_at: { code: 'KOTA', name: 'KOTA JN' },
				board_at: { code: 'KOTA', name: 'KOTA JN' },
				cross_station: false,
				transfer_minutes: 0,
				transfer_checked: true,
				arrival: '2027-01-20T17:45:00+05:30',
				departure: '2027-01-20T17:50:00+05:30',
				wait_minutes: 5,
				tight: true
			},
			alternatives: []
		}
	],
	seat_check: 'auto'
};

describe('journey display', () => {
	it('lays out legs and waits in order, sized by minutes', () => {
		const parts = stripParts(journey);
		expect(parts.map((p) => [p.kind, p.minutes, p.code])).toEqual([
			['leg', 1017, 'KOTA'],
			['wait', 5, 'KOTA'],
			['leg', 345, 'NZM']
		]);
		expect(parts[1].tight).toBe(true);
	});

	it('drops change labels that would collide', () => {
		const parts = stripParts(journey);
		expect(visibleLabels(parts)).toEqual([false, true, false]);
		const crowded = [
			{ kind: 'leg', minutes: 2000, code: 'A' },
			{ kind: 'wait', minutes: 60, code: 'B' },
			{ kind: 'leg', minutes: 60, code: 'C' },
			{ kind: 'wait', minutes: 60, code: 'C' },
			{ kind: 'leg', minutes: 60, code: 'D' }
		] as const;
		expect(visibleLabels([...crowded])).toEqual([false, false, false, false, false]);
	});

	it('reads each change as sea state, counting the walk between stations', () => {
		const c = journey.change_points[0].recommended;
		expect(seaState(c)).toBe('stormy');
		expect(journeySea(journey)).toBe('stormy');
		expect(seaState({ ...c, tight: false, wait_minutes: 60 })).toBe('choppy');
		expect(seaState({ ...c, tight: false, wait_minutes: 120 })).toBe('calm');
		// 150 min wait, 90 of them crossing the city: 60 spare.
		const cross = {
			...c,
			tight: false,
			cross_station: true,
			transfer_minutes: 90,
			wait_minutes: 150
		};
		expect(seaState(cross)).toBe('choppy');
		expect(changeMarker(cross)).toBe('ferry');
		expect(changeMarker({ ...c, tight: false, wait_minutes: 200 })).toBe('harbour');
		expect(changeMarker(c)).toBe('storm');
		expect(journeySea({ ...journey, change_points: [] })).toBeNull();
	});

	it('names categories', () => {
		expect(categoryName('mail_express')).toBe('Mail/Express');
		expect(categoryName('new_kind')).toBe('New kind');
	});

	it('says whether every reserved leg has seats', () => {
		const yes = { has_seats: true } as SeatResult;
		const no = { has_seats: false } as SeatResult;
		const [a, b] = journey.legs.map((l) => l.seat_key);
		expect(journeyHasSeats(journey, {})).toBeNull();
		expect(journeyHasSeats(journey, { [a]: yes })).toBeNull();
		expect(journeyHasSeats(journey, { [a]: yes, [b]: yes })).toBe(true);
		expect(journeyHasSeats(journey, { [a]: yes, [b]: no })).toBe(false);
	});
});
