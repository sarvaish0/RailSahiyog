/** The search on screen: results per sort order, seat results per leg, and
 * the offline fallback to saved results. Shared by the results and journey
 * pages so that opening a journey needs no new request. */
import { fetchSearch, streamSearch, streamSeats } from './api';
import { searchKey } from './query';
import { findSaved, saveResults } from './recent';
import type { Journey, SearchQuery, SearchResponse, SeatResult } from './types';

type Status = 'idle' | 'loading' | 'ready' | 'error' | 'offline-saved' | 'offline-none';

class SearchSession {
	query = $state<SearchQuery | null>(null);
	status = $state<Status>('idle');
	error = $state('');
	response = $state<SearchResponse | null>(null);
	seats = $state<Record<string, SeatResult>>({});
	checking = $state<Record<string, boolean>>({});
	savedAt = $state('');
	loadingMore = $state(false);
	private seatClass = '3A';
	private closers: (() => void)[] = [];

	/** Runs a search unless the same one is already on screen. */
	open(query: SearchQuery, seatClass: string): void {
		const same =
			this.query &&
			searchKey(this.query) === searchKey(query) &&
			this.query.sort === query.sort &&
			this.seatClass === seatClass &&
			this.status !== 'error';
		if (same) return;
		this.stop();
		const keepSeats = this.query && searchKey(this.query) === searchKey(query);
		this.query = query;
		this.seatClass = seatClass;
		this.status = 'loading';
		this.error = '';
		this.response = null;
		this.savedAt = '';
		if (!keepSeats) this.seats = {};
		this.checking = {};

		if (typeof navigator !== 'undefined' && !navigator.onLine) {
			this.useSaved(query);
			return;
		}
		this.closers.push(
			streamSearch(query, seatClass, {
				journeys: (r) => {
					this.response = r;
					this.status = 'ready';
					for (const j of r.journeys) if (j.seat_check === 'auto') this.markChecking(j, true);
					this.save();
				},
				seat: (s) => this.gotSeat(s),
				done: () => {
					this.checking = {};
					this.save();
				},
				error: (e) => {
					this.checking = {};
					if (this.status === 'ready') return;
					if (e.message === 'Failed to fetch' || e.name === 'TypeError') this.useSaved(query);
					else {
						this.status = 'error';
						this.error = e.message;
					}
				}
			})
		);
	}

	private useSaved(query: SearchQuery): void {
		const saved = findSaved(localStorage, query);
		const response = saved?.results[query.sort] ?? saved?.results.best;
		if (saved && response) {
			this.response = response;
			this.seats = saved.seats;
			this.savedAt = saved.savedAt;
			this.status = 'offline-saved';
		} else {
			this.status = 'offline-none';
		}
	}

	private markChecking(j: Journey, on: boolean): void {
		const next = { ...this.checking };
		for (const leg of j.legs) if (leg.booking === 'open') next[leg.seat_key] = on;
		this.checking = next;
	}

	private gotSeat(s: SeatResult): void {
		this.seats = { ...this.seats, [s.leg]: s };
		const next = { ...this.checking };
		delete next[s.leg];
		this.checking = next;
	}

	private save(): void {
		if (this.query && this.response && typeof localStorage !== 'undefined') {
			saveResults(
				localStorage,
				this.query,
				$state.snapshot(this.response),
				$state.snapshot(this.seats)
			);
		}
	}

	/** The "Check seats" button for one journey's open legs. */
	checkSeats(j: Journey): void {
		const legs = j.legs.filter((l) => l.booking === 'open').map((l) => l.seat_key);
		if (!legs.length) return;
		this.markChecking(j, true);
		this.closers.push(
			streamSeats(legs, this.seatClass, {
				seat: (s) => this.gotSeat(s),
				done: () => {
					this.markChecking(j, false);
					this.save();
				},
				error: () => this.markChecking(j, false)
			})
		);
	}

	async loadMore(): Promise<void> {
		const r = this.response;
		if (!r || !this.query || this.loadingMore || r.journeys.length >= r.total) return;
		this.loadingMore = true;
		try {
			const page = await fetchSearch(this.query, this.seatClass, r.journeys.length);
			this.response = { ...r, journeys: [...r.journeys, ...page.journeys], total: page.total };
			this.save();
		} catch (e) {
			this.error = e instanceof Error ? e.message : String(e);
		} finally {
			this.loadingMore = false;
		}
	}

	stop(): void {
		for (const close of this.closers) close();
		this.closers = [];
	}
}

export const session = new SearchSession();
