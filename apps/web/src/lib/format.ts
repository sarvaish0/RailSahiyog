/** Times from the API are ISO strings already in IST (+05:30), so the clock
 * time and date are read from the string: no time-zone maths in the browser. */

export function clock(iso: string): string {
	return iso.slice(11, 16);
}

export function isoDate(iso: string): string {
	return iso.slice(0, 10);
}

/** Whole days between two YYYY-MM-DD dates. */
export function daysBetween(from: string, to: string): number {
	const a = Date.UTC(+from.slice(0, 4), +from.slice(5, 7) - 1, +from.slice(8, 10));
	const b = Date.UTC(+to.slice(0, 4), +to.slice(5, 7) - 1, +to.slice(8, 10));
	return Math.round((b - a) / 86_400_000);
}

/** Days after the travel date that this time falls on (0 for the same day). */
export function dayOffset(iso: string, travelDate: string): number {
	return daysBetween(travelDate, isoDate(iso));
}

export function minutesBetween(a: string, b: string): number {
	return Math.round((Date.parse(b) - Date.parse(a)) / 60_000);
}

export function hoursMinutes(total: number): { h: number; m: number } {
	return { h: Math.floor(total / 60), m: total % 60 };
}

/** Today's date in India, YYYY-MM-DD. */
export function todayInIndia(now: Date = new Date()): string {
	const ist = new Date(now.getTime() + 330 * 60_000);
	return ist.toISOString().slice(0, 10);
}

export function addDays(date: string, days: number): string {
	const d = new Date(`${date}T00:00:00Z`);
	d.setUTCDate(d.getUTCDate() + days);
	return d.toISOString().slice(0, 10);
}
