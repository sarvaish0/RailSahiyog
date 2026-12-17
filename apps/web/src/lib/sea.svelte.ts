/** The ocean theme's shared state: which sea (time of day) is showing and how
 * much motion the device can take. Written to <html> as data attributes so
 * CSS does the rest. */
import { browser } from '$app/env';

export type SeaTime = 'dawn' | 'noon' | 'dusk' | 'night';
export type Motion = 'full' | 'lite' | 'none';

/** Sea for a clock time "HH:MM" (or an ISO time; the HH:MM is read from it). */
export function seaFor(time: string): SeaTime {
	const hhmm = time.length > 5 ? time.slice(11, 16) : time;
	const h = Number(hhmm.slice(0, 2));
	if (h >= 5 && h < 8) return 'dawn';
	if (h >= 8 && h < 16) return 'noon';
	if (h >= 16 && h < 19) return 'dusk';
	return 'night';
}

/** Time in India now, "HH:MM". */
// eslint-disable-next-line svelte/prefer-svelte-reactivity
export function nowInIndia(now: Date = new Date()): string {
	// eslint-disable-next-line svelte/prefer-svelte-reactivity
	return new Date(now.getTime() + 330 * 60_000).toISOString().slice(11, 16);
}

/** Full motion only where the phone can carry it: reduced-motion users get
 * none, low-memory or data-saving phones get a light version. */
export function motionLevel(opts: {
	reduced: boolean;
	memoryGb?: number;
	cores?: number;
	saveData?: boolean;
}): Motion {
	if (opts.reduced) return 'none';
	if (opts.saveData) return 'lite';
	if ((opts.memoryGb ?? 8) < 4 || (opts.cores ?? 8) < 4) return 'lite';
	return 'full';
}

interface NavigatorExtras {
	deviceMemory?: number;
	connection?: { saveData?: boolean };
}

function detectMotion(): Motion {
	if (!browser) return 'full';
	const nav = navigator as Navigator & NavigatorExtras;
	return motionLevel({
		reduced: matchMedia('(prefers-reduced-motion: reduce)').matches,
		memoryGb: nav.deviceMemory,
		cores: navigator.hardwareConcurrency,
		saveData: nav.connection?.saveData
	});
}

export const sea = $state<{ time: SeaTime; motion: Motion; hidden: boolean; sound: boolean }>({
	time: seaFor(nowInIndia()),
	motion: detectMotion(),
	hidden: false,
	sound: browser && localStorage.getItem('rs.sound') === 'on'
});

export function setSea(time: SeaTime): void {
	sea.time = time;
}

export function setSound(on: boolean): void {
	sea.sound = on;
	if (browser) localStorage.setItem('rs.sound', on ? 'on' : 'off');
}

if (browser) {
	matchMedia('(prefers-reduced-motion: reduce)').addEventListener('change', () => {
		sea.motion = detectMotion();
	});
	document.addEventListener('visibilitychange', () => {
		sea.hidden = document.hidden;
	});
}

let audio: AudioContext | undefined;

/** A soft water plink, made on the spot (no sound file). Only when the
 * person turned sound on. */
export function plink(): void {
	if (!browser || !sea.sound) return;
	audio ??= new AudioContext();
	const t = audio.currentTime;
	const gain = audio.createGain();
	gain.gain.setValueAtTime(0.0001, t);
	gain.gain.exponentialRampToValueAtTime(0.18, t + 0.01);
	gain.gain.exponentialRampToValueAtTime(0.0001, t + 0.35);
	gain.connect(audio.destination);
	for (const [from, to] of [
		[1400, 620],
		[2100, 900]
	]) {
		const osc = audio.createOscillator();
		osc.type = 'sine';
		osc.frequency.setValueAtTime(from, t);
		osc.frequency.exponentialRampToValueAtTime(to, t + 0.12);
		osc.connect(gain);
		osc.start(t);
		osc.stop(t + 0.36);
	}
}
