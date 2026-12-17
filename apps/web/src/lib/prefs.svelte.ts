import { browser } from '$app/env';
import { SEAT_CLASSES, type SeatClass } from './types';

const KEY = 'rs.class';

function initialClass(): SeatClass {
	const saved = browser ? localStorage.getItem(KEY) : null;
	return (SEAT_CLASSES as readonly string[]).includes(saved ?? '') ? (saved as SeatClass) : '3A';
}

/** Preferred class for seat checks, remembered on the phone (R1-Q8). */
export const prefs = $state<{ seatClass: SeatClass; online: boolean }>({
	seatClass: initialClass(),
	online: browser ? navigator.onLine : true
});

export function setSeatClass(c: SeatClass): void {
	prefs.seatClass = c;
	if (browser) localStorage.setItem(KEY, c);
}

if (browser) {
	addEventListener('online', () => (prefs.online = true));
	addEventListener('offline', () => (prefs.online = false));
}
