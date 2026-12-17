import { fetchStations } from './api';
import { buildIndex, type PlaceIndex } from './places';

/** The station list, loaded once after the first screen is drawn. The
 * service worker keeps a copy for offline use. */
export const stations = $state<{
	index: PlaceIndex | null;
	status: 'idle' | 'loading' | 'ready' | 'failed';
	attribution: string;
}>({ index: null, status: 'idle', attribution: '' });

let pending: Promise<void> | null = null;

export function loadStations(): Promise<void> {
	if (stations.status === 'ready') return Promise.resolve();
	pending ??= (async () => {
		stations.status = 'loading';
		try {
			const list = await fetchStations();
			stations.index = buildIndex(list);
			stations.attribution = list.attribution;
			stations.status = 'ready';
		} catch {
			stations.status = 'failed';
			pending = null;
		}
	})();
	return pending;
}
