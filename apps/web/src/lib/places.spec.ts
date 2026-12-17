import { describe, expect, it } from 'vitest';
import { buildIndex, findPlaces, placeFor, titleCase } from './places';
import type { StationList } from './types';

const list: StationList = {
	timetable_version: 'test',
	attribution: 'test',
	stations: [
		['NDLS', 'NEW DELHI', 28.64, 77.22, 400],
		['NZM', 'HAZRAT NIZAMUDDIN JN', 28.59, 77.25, 300],
		['DLI', 'DELHI JN', 28.66, 77.23, 250],
		['DEE', 'DELHI SARAI ROHILLA', 28.66, 77.19, 90],
		['MMCT', 'MUMBAI CENTRAL', 18.97, 72.82, 150],
		['KOTA', 'KOTA JN', 25.18, 75.84, 280]
	],
	cities: [
		{ name: 'Delhi', aliases: ['New Delhi', 'Dilli'], stations: ['NDLS', 'NZM', 'DLI', 'DEE'] },
		{ name: 'Mumbai', aliases: ['Bombay'], stations: ['MMCT'] }
	]
};
const index = buildIndex(list);

describe('station picker search', () => {
	it('offers the whole city first', () => {
		const hits = findPlaces(index, 'delhi');
		expect(hits[0]).toMatchObject({ kind: 'city', value: 'Delhi' });
		expect(hits.map((h) => h.value)).toContain('DLI');
	});

	it('ranks a busy station above quiet ones whose names start with the query', () => {
		const withHalt = buildIndex({
			...list,
			stations: [...list.stations, ['DAZ', 'DELHI AZADPUR', 28.7, 77.17, 4]]
		});
		const codes = findPlaces(withHalt, 'delhi').map((h) => h.value);
		expect(codes.indexOf('NDLS')).toBeLessThan(codes.indexOf('DAZ'));
	});

	it('finds a city by its old name', () => {
		expect(findPlaces(index, 'bomb')[0].value).toBe('Mumbai');
	});

	it('puts an exact station code first', () => {
		expect(findPlaces(index, 'nzm')[0].value).toBe('NZM');
		expect(findPlaces(index, 'KOTA')[0].value).toBe('KOTA');
	});

	it('matches a word inside a station name', () => {
		expect(findPlaces(index, 'nizam')[0].value).toBe('NZM');
		expect(findPlaces(index, 'rohilla')[0].value).toBe('DEE');
	});

	it('resolves saved values', () => {
		expect(placeFor(index, 'ndls')?.label).toBe('New Delhi');
		expect(placeFor(index, 'Delhi')?.kind).toBe('city');
		expect(placeFor(null, 'Delhi')).toBeUndefined();
	});

	it('title-cases timetable names', () => {
		expect(titleCase('HAZRAT  NIZAMUDDIN JN')).toBe('Hazrat Nizamuddin Jn');
	});
});
