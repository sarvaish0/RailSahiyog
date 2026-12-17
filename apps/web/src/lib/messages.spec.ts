import { describe, expect, it } from 'vitest';
import { format, MESSAGES } from './messages';

describe('messages', () => {
	it('has every English message in Hindi, with the same placeholders', () => {
		const placeholders = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort();
		for (const [key, text] of Object.entries(MESSAGES.en)) {
			const hi = MESSAGES.hi[key as keyof typeof MESSAGES.en];
			expect(hi, key).toBeTruthy();
			expect(placeholders(hi), key).toEqual(placeholders(text));
		}
	});

	it('fills placeholders', () => {
		expect(format('{n} changes', { n: 3 })).toBe('3 changes');
	});
});
