// See https://svelte.dev/docs/kit/types#app.d.ts
// for information about these interfaces
declare global {
	namespace App {
		// interface Error {}
		// interface Locals {}
		// interface PageData {}
		// interface PageState {}
		// interface Platform {}
	}
	/** PUBLIC_API_BASE_URL, set at build time (vite.config.ts). */
	const __API_BASE__: string;
	/** PUBLIC_MAP_TILE_URL and its attribution, set at build time. */
	const __MAP_TILES__: string;
	const __MAP_ATTRIBUTION__: string;
}

export {};
