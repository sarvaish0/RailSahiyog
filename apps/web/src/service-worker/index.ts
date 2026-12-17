/** Offline support (DECISIONS.md R3-Q7): the app shell and the station list
 * are cached here; the last 10 searches live in localStorage (src/lib/recent.ts). */
import { assets, immutable, prerendered } from '$app/manifest';
import { version } from '$app/env';
import { self } from '$app/service-worker';

const SHELL = `rs-shell-${version}`;
const STATIONS = 'rs-stations-v1';
// Manifest paths are relative to the app's base; the worker's scope is that base.
const url = (path: string) => new URL(path, self.registration.scope).href;
const SHELL_FILES = [...immutable, ...assets, ...prerendered].map((f) => url(f.path));
const SHELL_SET = new Set(SHELL_FILES);
const PAGES = new Set(prerendered.map((p) => url(p.path)));
const HOME = url('');

self.addEventListener('install', (event) => {
	event.waitUntil(
		caches
			.open(SHELL)
			.then((cache) => cache.addAll(SHELL_FILES))
			.then(() => self.skipWaiting())
	);
});

self.addEventListener('activate', (event) => {
	event.waitUntil(
		caches
			.keys()
			.then((keys) =>
				Promise.all(keys.filter((k) => k !== SHELL && k !== STATIONS).map((k) => caches.delete(k)))
			)
			.then(() => self.clients.claim())
	);
});

/** The station list: answer from the cache at once and refresh it in the
 * background, so the picker works offline and stays current online. */
async function stations(request: Request): Promise<Response> {
	const cache = await caches.open(STATIONS);
	const cached = await cache.match(request, { ignoreSearch: true, ignoreVary: true });
	const fresh = fetch(request)
		.then(async (response) => {
			if (response.ok) await cache.put(request, response.clone());
			return response;
		})
		.catch(() => undefined);
	if (cached) return cached;
	return (await fresh) ?? Response.error();
}

/** Pages: network first, then the cached shell of that page. Results and
 * journey pages render from saved searches in the browser. */
async function page(request: Request): Promise<Response> {
	try {
		return await fetch(request);
	} catch {
		const { origin, pathname } = new URL(request.url);
		const page = origin + pathname.replace(/\.html$/, '');
		const cache = await caches.open(SHELL);
		const shell = PAGES.has(page) ? await cache.match(page, { ignoreVary: true }) : undefined;
		return shell ?? (await cache.match(HOME, { ignoreVary: true })) ?? Response.error();
	}
}

self.addEventListener('fetch', (event) => {
	const { request } = event;
	if (request.method !== 'GET') return;
	const target = new URL(request.url);
	const api = new URL(__API_BASE__);
	const stationsPath = `${api.pathname.replace(/\/$/, '')}/stations`;

	if (target.origin === api.origin && target.pathname === stationsPath) {
		event.respondWith(stations(request));
		return;
	}
	if (target.origin !== self.location.origin) return;
	if (request.mode === 'navigate') {
		event.respondWith(page(request));
		return;
	}
	if (SHELL_SET.has(target.origin + target.pathname)) {
		event.respondWith(
			caches.match(request, { ignoreVary: true }).then((hit) => hit ?? fetch(request))
		);
	}
});
