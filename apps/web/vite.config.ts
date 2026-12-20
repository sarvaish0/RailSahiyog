import { defineConfig } from 'vitest/config';
import { loadEnv } from 'vite';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';

// OpenStreetMap's own tile server is for development only; production sets
// PUBLIC_MAP_TILE_URL to a hosted provider, Geoapify (docs/launch/MAP-TILES.md).
const DEV_TILES = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const DEV_ATTRIBUTION = '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';

export default defineConfig(({ mode }) => {
	const env = { ...loadEnv(mode, process.cwd(), 'PUBLIC_'), ...process.env };
	// The release build (RELEASE_BUILD=1, set on the static host) must not fall
	// back to OSM's own tile server, whose usage policy forbids app traffic.
	if (env.RELEASE_BUILD === '1' && !(env.PUBLIC_MAP_TILE_URL && env.PUBLIC_MAP_ATTRIBUTION)) {
		throw new Error(
			'RELEASE_BUILD=1 needs PUBLIC_MAP_TILE_URL and PUBLIC_MAP_ATTRIBUTION (see apps/web/README.md)'
		);
	}
	return {
		define: {
			__API_BASE__: JSON.stringify(env.PUBLIC_API_BASE_URL ?? 'http://localhost:8000'),
			__MAP_TILES__: JSON.stringify(env.PUBLIC_MAP_TILE_URL ?? DEV_TILES),
			__MAP_ATTRIBUTION__: JSON.stringify(env.PUBLIC_MAP_ATTRIBUTION ?? DEV_ATTRIBUTION)
		},
		plugins: [
			sveltekit({
				compilerOptions: {
					// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
					runes: ({ filename }) =>
						filename.split(/[/\\]/).includes('node_modules') ? undefined : true
				},
				adapter: adapter()
			})
		],
		test: {
			expect: { requireAssertions: true },
			projects: [
				{
					extends: './vite.config.ts',
					test: {
						name: 'server',
						environment: 'node',
						include: ['src/**/*.{test,spec}.{js,ts}'],
						exclude: ['src/**/*.svelte.{test,spec}.{js,ts}']
					}
				}
			]
		}
	};
});
