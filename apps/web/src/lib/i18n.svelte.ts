import { browser } from '$app/env';
import { format, LOCALES, MESSAGES, type Locale, type MessageKey } from './messages';
import { hoursMinutes } from './format';

const KEY = 'rs.locale';

function initial(): Locale {
	if (!browser) return 'en';
	const saved = localStorage.getItem(KEY);
	if (saved && (LOCALES as readonly string[]).includes(saved)) return saved as Locale;
	return navigator.language.toLowerCase().startsWith('hi') ? 'hi' : 'en';
}

export const i18n = $state({ locale: initial() });

export function setLocale(locale: Locale): void {
	i18n.locale = locale;
	if (browser) {
		localStorage.setItem(KEY, locale);
		document.documentElement.lang = locale;
	}
}

export function t(key: MessageKey, params?: Record<string, string | number>): string {
	return format(MESSAGES[i18n.locale][key], params);
}

/** "2 h 15 min", "45 min", "3 h". */
export function duration(minutes: number): string {
	const { h, m } = hoursMinutes(minutes);
	if (h === 0) return t('min', { m });
	if (m === 0) return t('hours', { h });
	return t('hm', { h, m });
}

export function changesLabel(n: number): string {
	if (n === 0) return t('noChange');
	if (n === 1) return t('oneChange');
	return t('nChanges', { n });
}

/** "Wed 20 Jan" in the current language. */
export function longDate(date: string): string {
	// Plain value, not state: formatted at once.
	// eslint-disable-next-line svelte/prefer-svelte-reactivity
	const d = new Date(`${date}T00:00:00Z`);
	return new Intl.DateTimeFormat(i18n.locale === 'hi' ? 'hi-IN' : 'en-IN', {
		weekday: 'short',
		day: 'numeric',
		month: 'short',
		timeZone: 'UTC'
	}).format(d);
}

/** "Direct", "Up to 1 change", "Up to 3 changes". */
export function changesLimit(n: number): string {
	if (n === 0) return t('direct');
	return n === 1 ? t('upToOneChange') : t('upToChanges', { n });
}
