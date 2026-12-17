import { describe, expect, it } from 'vitest';
import { motionLevel, nowInIndia, seaFor } from './sea.svelte';

describe('ocean theme', () => {
	it('picks the sea from the departure time', () => {
		expect(seaFor('05:30')).toBe('dawn');
		expect(seaFor('2027-01-20T12:10:00+05:30')).toBe('noon');
		expect(seaFor('17:45')).toBe('dusk');
		expect(seaFor('23:10')).toBe('night');
		expect(seaFor('00:48')).toBe('night');
	});

	it('uses the clock in India', () => {
		expect(nowInIndia(new Date('2026-12-17T20:08:00Z'))).toBe('01:38');
	});

	it('cuts motion for reduced-motion settings and low-end phones', () => {
		expect(motionLevel({ reduced: true })).toBe('none');
		expect(motionLevel({ reduced: false, memoryGb: 2, cores: 8 })).toBe('lite');
		expect(motionLevel({ reduced: false, saveData: true })).toBe('lite');
		expect(motionLevel({ reduced: false, memoryGb: 8, cores: 8 })).toBe('full');
	});
});
