import { describe, expect, it } from 'vitest';
import { APP_NAME, APP_TAGLINE } from './app-info';

describe('app info', () => {
	it('names the app', () => {
		expect(APP_NAME).toBe('RailSahiyog');
		expect(APP_TAGLINE.length).toBeGreaterThan(0);
	});
});
