/** Calls to the RailSahiyog API. Base URL from PUBLIC_API_BASE_URL at build time. */
import { apiParams } from './query';
import type { SearchQuery, SearchResponse, SeatResult, StationList } from './types';

export const API_BASE: string = __API_BASE__;

export class ApiError extends Error {
	constructor(
		message: string,
		readonly status: number
	) {
		super(message);
	}
}

async function readError(response: Response): Promise<ApiError> {
	let message = response.statusText || `HTTP ${response.status}`;
	try {
		const body = (await response.json()) as { detail?: unknown };
		if (typeof body.detail === 'string') message = body.detail;
		else if (Array.isArray(body.detail)) message = 'Some search options are not valid';
	} catch {
		// Not JSON: keep the status text.
	}
	return new ApiError(message, response.status);
}

export async function getJson<T>(path: string, signal?: AbortSignal): Promise<T> {
	const response = await fetch(`${API_BASE}${path}`, { signal });
	if (!response.ok) throw await readError(response);
	return (await response.json()) as T;
}

export function fetchStations(signal?: AbortSignal): Promise<StationList> {
	return getJson<StationList>('/stations', signal);
}

export function fetchSearch(
	q: SearchQuery,
	seatClass: string,
	offset: number,
	signal?: AbortSignal
): Promise<SearchResponse> {
	return getJson<SearchResponse>(`/search?${apiParams(q, seatClass, offset)}`, signal);
}

export interface StreamHandlers {
	journeys?: (r: SearchResponse) => void;
	seat: (s: SeatResult) => void;
	done: () => void;
	error: (e: Error) => void;
}

/** Opens a Server-Sent Events stream and closes it after `done`, so the
 * browser does not reconnect and run the search again. Returns a closer. */
function stream(path: string, h: StreamHandlers, onFailure: () => Promise<Error>): () => void {
	const source = new EventSource(`${API_BASE}${path}`);
	let finished = false;
	const close = () => {
		finished = true;
		source.close();
	};
	source.addEventListener('journeys', (e) =>
		h.journeys?.(JSON.parse(e.data as string) as SearchResponse)
	);
	source.addEventListener('seat', (e) => h.seat(JSON.parse(e.data as string) as SeatResult));
	source.addEventListener('done', () => {
		close();
		h.done();
	});
	source.onerror = () => {
		if (finished) return;
		close();
		void onFailure().then(h.error);
	};
	return close;
}

/** Journeys at once, then seat status for the top cards (R4-Q2). */
export function streamSearch(q: SearchQuery, seatClass: string, h: StreamHandlers): () => void {
	const params = apiParams(q, seatClass);
	let gotJourneys = false;
	const handlers = {
		...h,
		journeys: (r: SearchResponse) => {
			gotJourneys = true;
			h.journeys?.(r);
		}
	};
	// EventSource hides the HTTP status, so on failure ask /search why.
	return stream(`/search/stream?${params}`, handlers, async () => {
		if (gotJourneys) return new Error('Seat updates stopped');
		try {
			await fetchSearch(q, seatClass, 0);
			return new Error('The connection was interrupted');
		} catch (e) {
			return e instanceof Error ? e : new Error(String(e));
		}
	});
}

/** The "Check seats" button: one `seat` event per leg. */
export function streamSeats(legs: string[], seatClass: string, h: StreamHandlers): () => void {
	const params = new URLSearchParams({ class: seatClass });
	for (const leg of legs) params.append('leg', leg);
	return stream(`/seats/stream?${params}`, h, () =>
		Promise.resolve(new Error('Seat check failed'))
	);
}
