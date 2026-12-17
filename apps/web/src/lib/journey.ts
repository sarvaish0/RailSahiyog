/** Helpers for showing a journey: its shape on the time strip, category
 * names, seat summaries. */
import { minutesBetween } from './format';
import type { Change, Journey, Leg, SeatResult } from './types';

export interface StripPart {
	kind: 'leg' | 'wait';
	minutes: number;
	train?: string;
	tight?: boolean;
	cross?: boolean;
	/** Station code at the end of a leg, or where a wait happens. */
	code: string;
}

/** Flex weight of a part on the strip: short waits still get room for the
 * station marker. */
export function stripWeight(p: StripPart): number {
	return p.kind === 'wait' ? Math.max(p.minutes, 40) : Math.max(p.minutes, 30);
}

/** Which change labels fit under the strip without running into each other
 * or into the end labels (`minGap` is a share of the strip width). */
export function visibleLabels(parts: StripPart[], minGap = 0.16): boolean[] {
	const total = parts.reduce((n, p) => n + stripWeight(p), 0);
	let at = 0;
	let last = 0;
	return parts.map((p) => {
		const w = stripWeight(p);
		const centre = (at + w / 2) / total;
		at += w;
		if (p.kind !== 'wait') return false;
		const fits = centre - last >= minGap && 1 - centre >= minGap;
		if (fits) last = centre;
		return fits;
	});
}

/** Legs and waits in order, sized by minutes. */
export function stripParts(j: Journey): StripPart[] {
	const parts: StripPart[] = [];
	j.legs.forEach((leg, i) => {
		parts.push({
			kind: 'leg',
			minutes: leg.duration_minutes,
			train: leg.train,
			code: leg.alight.code
		});
		const change = j.change_points[i]?.recommended;
		if (change) {
			parts.push({
				kind: 'wait',
				minutes: minutesBetween(change.arrival, change.departure),
				tight: change.tight,
				cross: change.cross_station,
				code: change.cross_station
					? `${change.alight_at.code}/${change.board_at.code}`
					: change.alight_at.code
			});
		}
	});
	return parts;
}

const CATEGORY: Record<string, string> = {
	mail_express: 'Mail/Express',
	superfast: 'Superfast',
	rajdhani: 'Rajdhani',
	shatabdi: 'Shatabdi',
	jan_shatabdi: 'Jan Shatabdi',
	vande_bharat: 'Vande Bharat',
	duronto: 'Duronto',
	garib_rath: 'Garib Rath',
	antyodaya: 'Antyodaya',
	humsafar: 'Humsafar',
	amrit_bharat: 'Amrit Bharat',
	jan_sadharan: 'Jan Sadharan',
	special: 'Special',
	passenger: 'Passenger',
	memu: 'MEMU',
	demu: 'DEMU',
	emu: 'EMU'
};

export function categoryName(category: string): string {
	return (
		CATEGORY[category] ?? category.replace(/_/g, ' ').replace(/^\p{L}/u, (c) => c.toUpperCase())
	);
}

/** True, false or null (not all checked) for "every bookable leg has seats". */
export function journeyHasSeats(j: Journey, seats: Record<string, SeatResult>): boolean | null {
	const open = j.legs.filter((l) => !l.unreserved);
	if (!open.length) return null;
	let unknown = false;
	for (const leg of open) {
		const s = seats[leg.seat_key];
		if (!s || s.has_seats === null) unknown = true;
		else if (!s.has_seats) return false;
	}
	return unknown ? null : true;
}

export function trainLabel(leg: Leg): string {
	return `${leg.train} ${leg.train_name}`;
}

export type SeaState = 'calm' | 'choppy' | 'stormy';

/** Minutes to spare at a change: the wait, less the time to cross to another
 * station. */
export function spareMinutes(c: Change): number {
	return c.wait_minutes - (c.cross_station ? c.transfer_minutes : 0);
}

/** How risky a change is, as sea state: stormy is the tight-connection
 * warning (under 30 min spare, R1-Q9), choppy under 90, calm otherwise. */
export function seaState(c: Change): SeaState {
	if (c.tight) return 'stormy';
	return spareMinutes(c) < 90 ? 'choppy' : 'calm';
}

/** The roughest change of a journey; null for a direct train. */
export function journeySea(j: Journey): SeaState | null {
	const order: SeaState[] = ['calm', 'choppy', 'stormy'];
	let worst: SeaState | null = null;
	for (const cp of j.change_points) {
		const s = seaState(cp.recommended);
		if (worst === null || order.indexOf(s) > order.indexOf(worst)) worst = s;
	}
	return worst;
}

/** A change point's marker on the current: a buoy, a harbour for long waits
 * (3 h or more), a ferry for crossing to another station, a storm crest for a
 * tight change. */
export function changeMarker(c: Change): 'storm' | 'ferry' | 'harbour' | 'buoy' {
	if (c.tight) return 'storm';
	if (c.cross_station) return 'ferry';
	return c.wait_minutes >= 180 ? 'harbour' : 'buoy';
}
