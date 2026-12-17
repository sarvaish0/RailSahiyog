/** Station and city lookup for the station picker, run on the phone against
 * the cached station list (DECISIONS.md R3-Q1). */
import type { StationList } from './types';

export interface PlaceOption {
	kind: 'station' | 'city';
	/** What the API is sent: a station code, or a city name. */
	value: string;
	/** Display name, title case. */
	label: string;
	/** Station code, or the city's station codes. */
	codes: string[];
	/** Trains calling there (summed for a city): busier places rank first. */
	calls: number;
}

export interface PlaceIndex {
	options: PlaceOption[];
	byValue: Map<string, PlaceOption>;
	/** Search keys per option, lower case: code, name, aliases. */
	keys: string[][];
	coords: Map<string, [number, number]>;
	names: Map<string, string>;
}

/** "HAZRAT NIZAMUDDIN JN" -> "Hazrat Nizamuddin Jn". */
export function titleCase(name: string): string {
	return name
		.toLowerCase()
		.replace(/\s+/g, ' ')
		.trim()
		.replace(/(^|[\s(/-])(\p{L})/gu, (_, sep: string, c: string) => sep + c.toUpperCase());
}

export function buildIndex(list: StationList): PlaceIndex {
	const options: PlaceOption[] = [];
	const keys: string[][] = [];
	const coords = new Map<string, [number, number]>();
	const names = new Map<string, string>();
	const callsAt = new Map(list.stations.map((s) => [s[0], s[4]]));
	for (const city of list.cities) {
		const calls = city.stations.reduce((n, c) => n + (callsAt.get(c) ?? 0), 0);
		options.push({ kind: 'city', value: city.name, label: city.name, codes: city.stations, calls });
		keys.push([city.name, ...city.aliases].map((k) => k.toLowerCase()));
	}
	for (const [code, name, lat, lon, calls] of list.stations) {
		const label = titleCase(name);
		options.push({ kind: 'station', value: code, label, codes: [code], calls });
		keys.push([code.toLowerCase(), name.toLowerCase().replace(/\s+/g, ' ')]);
		coords.set(code, [lat, lon]);
		names.set(code, label);
	}
	const byValue = new Map(options.map((o) => [o.value, o]));
	return { options, byValue, keys, coords, names };
}

function score(query: string, option: PlaceOption, keys: string[]): number {
	const [first, ...rest] = keys;
	if (option.kind === 'station') {
		const [code, name] = [first, rest[0]];
		if (code === query) return 100;
		if (name === query) return 90;
		// Up to 10 points for a busy station, so "delhi" offers New Delhi
		// before a halt whose name starts with Delhi.
		const busy = Math.min(option.calls, 200) / 20;
		if (name.startsWith(query)) return 70 + busy;
		if (name.split(/[\s(/-]/).some((w) => w.startsWith(query))) return 64 + busy;
		if (code.startsWith(query)) return 50 + busy;
		if (query.length >= 3 && name.includes(query)) return 20;
		return 0;
	}
	// Cities rank just above their best station, so "Delhi" offers every
	// Delhi station first.
	if (keys.some((k) => k === query)) return 95;
	if (keys.some((k) => k.startsWith(query))) return 85;
	return 0;
}

export function findPlaces(index: PlaceIndex, text: string, limit = 8): PlaceOption[] {
	const query = text.toLowerCase().replace(/\s+/g, ' ').trim();
	if (!query) return [];
	const hits: { option: PlaceOption; score: number }[] = [];
	index.options.forEach((option, i) => {
		const s = score(query, option, index.keys[i]);
		if (s > 0) hits.push({ option, score: s });
	});
	hits.sort(
		(a, b) =>
			b.score - a.score ||
			b.option.calls - a.option.calls ||
			a.option.label.localeCompare(b.option.label)
	);
	return hits.slice(0, limit).map((h) => h.option);
}

/** The option a typed or saved value names, if any. */
export function placeFor(index: PlaceIndex | null, value: string): PlaceOption | undefined {
	if (!index) return undefined;
	return (
		index.byValue.get(value) ??
		index.byValue.get(value.toUpperCase()) ??
		findPlaces(index, value, 1).find((o) => o.label.toLowerCase() === value.toLowerCase())
	);
}
