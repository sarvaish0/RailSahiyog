<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { onMount } from 'svelte';
	import { APP_NAME } from '#lib/app-info.js';
	import JourneyMap from '#lib/components/JourneyMap.svelte';
	import JourneyStrip from '#lib/components/JourneyStrip.svelte';
	import SeatLine from '#lib/components/SeatLine.svelte';
	import { clock, dayOffset } from '#lib/format.js';
	import { changesLabel, duration, longDate, t } from '#lib/i18n.svelte.js';
	import SeaIcon from '#lib/components/SeaIcon.svelte';
	import { categoryName, changeMarker, seaState } from '#lib/journey.js';
	import { seaFor, setSea } from '#lib/sea.svelte.js';
	import { placeFor } from '#lib/places.js';
	import { prefs } from '#lib/prefs.svelte.js';
	import { journeyId, queryFromParams, queryToParams } from '#lib/query.js';
	import { session } from '#lib/session.svelte.js';
	import { loadStations, stations } from '#lib/stations.svelte.js';
	import type { Change } from '#lib/types.js';

	const query = $derived(queryFromParams(page.url.searchParams));
	const id = $derived(page.url.searchParams.get('j') ?? '');

	$effect(() => {
		if (query) session.open(query, prefs.seatClass);
	});
	onMount(() => {
		void loadStations();
	});

	const journey = $derived(session.response?.journeys.find((j) => journeyId(j.legs) === id));
	// The sea follows this journey's departure time.
	$effect(() => {
		if (journey) setSea(seaFor(clock(journey.departure)));
	});
	const name = (code: string) => placeFor(stations.index, code)?.label ?? code;
	const seatClass = $derived(session.response?.seats?.preferred_class ?? prefs.seatClass);
	const sample = $derived(session.response?.seats?.sample_data ?? false);
	const checking = $derived(journey?.legs.some((l) => session.checking[l.seat_key]) ?? false);
	const unchecked = $derived(
		journey?.legs.some(
			(l) => l.booking === 'open' && session.seats[l.seat_key]?.status !== 'checked'
		) ?? false
	);
	const anyChecked = $derived(
		journey?.legs.some((l) => session.seats[l.seat_key]?.status === 'checked') ?? false
	);

	function plusDays(iso: string): string {
		const n = query ? dayOffset(iso, query.date) : 0;
		return n > 0 ? t('nextDay', { n }) : '';
	}
	const days = (iso: string) => (query ? dayOffset(iso, query.date) : 0);

	function changeTitle(c: Change): string {
		return c.cross_station
			? `${name(c.alight_at.code)} → ${name(c.board_at.code)}`
			: name(c.alight_at.code);
	}
</script>

<svelte:head>
	<title>{t('journeyTitle')} · {APP_NAME}</title>
</svelte:head>

<p class="back panel">
	<a href={query ? resolve(`/results?${queryToParams(query)}`) : resolve('/')}>{t('back')}</a>
</p>

{#if !journey}
	{#if session.status === 'loading'}
		<p role="status">{t('searching')}</p>
	{:else}
		<p class="notice panel">{t('notFound')}</p>
	{/if}
{:else if query}
	<div class="journey">
		<aside class="rail">
			<header class="head panel">
				<h1>
					<span class="end">
						<span class="time">{clock(journey.departure)}</span>
						<span class="nm">{name(journey.legs[0].board.code)}</span>
					</span>
					<span class="visually-hidden">{t('to')}</span>
					<span class="dash" aria-hidden="true"></span>
					<span class="end">
						<span class="time">{clock(journey.arrival)}</span><sup>{plusDays(journey.arrival)}</sup>
						<span class="nm">{name(journey.legs[journey.legs.length - 1].alight.code)}</span>
					</span>
				</h1>
				<p class="facts">
					{longDate(query.date)}, {duration(journey.duration_minutes)}, {changesLabel(
						journey.changes
					)}{journey.changes ? `, ${t('totalWait')} ${duration(journey.total_wait_minutes)}` : ''}
				</p>
				<JourneyStrip {journey} />
			</header>

			<div class="mapbox panel">
				<JourneyMap {journey} />
			</div>
		</aside>
		<div class="stream">
			{#if sample && anyChecked}
				<p class="driftwood sample">{t('seatsSampleLong')}</p>
			{/if}

			<ol class="timeline panel">
				{#each journey.legs as leg, i (leg.seat_key)}
					<li class="stop" class:first={i === 0}>
						<span class="clock time">
							{clock(leg.departure)}{#if days(leg.departure) > 0}<sup aria-hidden="true">
									+{days(leg.departure)}
								</sup><span class="visually-hidden">{plusDays(leg.departure)}</span>{/if}
						</span>
						<span class="station">
							<b>{name(leg.board.code)}</b> <span class="code">{leg.board.code}</span>
						</span>
					</li>
					<li class="ride">
						<span class="boat"><SeaIcon name="boat" size={24} /></span>
						<div class="ride-body">
							<h2>
								<span class="num">{leg.train}</span>
								{leg.train_name}
							</h2>
							<p class="meta">
								{categoryName(leg.category)}, {duration(leg.duration_minutes)}
							</p>
							<div class="seat">
								<span class="seat-label">{t('seats')}</span>
								<SeatLine
									{leg}
									seat={session.seats[leg.seat_key]}
									checking={session.checking[leg.seat_key]}
									{seatClass}
									showTrain={false}
									allClasses
								/>
							</div>
						</div>
					</li>
					<li class="stop" class:last={i === journey.legs.length - 1}>
						<span class="clock time">
							{clock(leg.arrival)}{#if days(leg.arrival) > 0}<sup aria-hidden="true">
									+{days(leg.arrival)}
								</sup><span class="visually-hidden">{plusDays(leg.arrival)}</span>{/if}
						</span>
						<span class="station">
							<b>{name(leg.alight.code)}</b> <span class="code">{leg.alight.code}</span>
						</span>
					</li>
					{#if journey.change_points[i]}
						{@const cp = journey.change_points[i]}
						{@const c = cp.recommended}
						{@const mood = seaState(c)}
						{@const marker = changeMarker(c)}
						<li class="change {mood}">
							<span class="marker {marker}"><SeaIcon name={marker} size={26} /></span>
							<div class="change-body">
								<p class="wait">
									<b>{t('waitShort', { t: duration(c.wait_minutes) })}</b>
									{t('changeAt', { station: changeTitle(c) })}
								</p>
								<p class="sea-line">
									{#if mood === 'stormy'}
										<span class="badge tight">
											<SeaIcon name="storm" size={20} />{t('seaStormy')}
										</span>
										{t('tightHint')}
									{:else if mood === 'choppy'}
										<span class="badge choppy">
											<SeaIcon name="choppy" size={20} />{t('seaChoppy')}
										</span>
										{t('seaChoppyHint')}
									{:else}
										<span class="badge calm"><SeaIcon name="calm" size={20} />{t('seaCalm')}</span>
										{t('seaCalmHint')}
									{/if}
								</p>
								{#if marker === 'harbour'}
									<p>
										<span class="badge plain">
											<SeaIcon name="harbour" size={20} />{t('harbour')}
										</span>
									</p>
								{/if}
								{#if c.cross_station}
									<p>
										<span class="badge cross">
											<SeaIcon name="ferry" size={20} />{t('crossStation')}
										</span>
										{t('crossStationHint', {
											a: name(c.alight_at.code),
											b: name(c.board_at.code),
											t: duration(c.transfer_minutes)
										})}
									</p>
									{#if !c.transfer_checked}<p class="muted">{t('transferUnchecked')}</p>{/if}
								{/if}
								{#if cp.alternatives.length}
									<details class="alts">
										<summary>{t('alsoChangeAt')} ({cp.alternatives.length})</summary>
										<ul>
											{#each cp.alternatives as a, k (k)}
												<li>
													<b>{changeTitle(a)}</b>:
													<span class="time">{clock(a.arrival)}–{clock(a.departure)}</span>,
													{t('waitShort', { t: duration(a.wait_minutes) })}
													{#if a.tight}<span class="badge tight">{t('tight')}</span>{/if}
												</li>
											{/each}
										</ul>
									</details>
								{/if}
							</div>
						</li>
					{/if}
				{/each}
			</ol>

			{#if prefs.online && session.status === 'ready' && unchecked && !checking && journey.seat_check !== 'none'}
				<button type="button" class="btn primary check" onclick={() => session.checkSeats(journey)}>
					{t('checkSeats')}
				</button>
			{/if}
		</div>
	</div>
{/if}

<style>
	.journey {
		display: grid;
		gap: 1rem;
	}
	@media (min-width: 64rem) {
		.journey {
			grid-template-columns: minmax(20rem, 30vw) 1fr;
			gap: var(--gutter);
			align-items: start;
		}
		.rail {
			position: sticky;
			top: 0.75rem;
		}
	}
	.rail {
		display: grid;
		gap: 1rem;
	}
	.back {
		display: inline-flex;
		padding: 0 0.9rem;
		border-radius: 10px;
		margin: 0.4rem 0 0;
	}
	.back a {
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		font-weight: 600;
	}
	.head {
		padding: 1.1rem 1.2rem 1.2rem;
	}
	h1 {
		font-size: var(--step-2);
		font-weight: 800;
		line-height: 1.15;
		letter-spacing: -0.015em;
	}
	h1 .time {
		font-size: clamp(2.4rem, 4vw, 3.6rem);
		line-height: 1;
	}
	.nm {
		display: block;
	}
	.dash {
		display: block;
		width: 2.4rem;
		height: 3px;
		margin: 0.7rem 0;
		border-radius: 2px;
		background: var(--board);
	}
	sup {
		font-size: 0.7rem;
		color: var(--ink-2);
		margin-left: 0.1rem;
	}
	.facts {
		margin: 0.25rem 0 0.6rem;
		color: var(--ink-2);
	}
	.notice {
		margin-top: 0.75rem;
		padding: 0.8rem 1rem;
	}
	.sample {
		margin-top: 1rem;
	}
	/* The voyage: a current flows down the left; stations are piers on it,
	 * each ride carries a boat, each change is a buoy, harbour or storm. */
	.timeline {
		list-style: none;
		margin: 1rem 0 0;
		padding: 0.9rem 0.85rem 0.9rem 0.4rem;

		--line-x: calc(6.3rem - 4px);
	}
	.timeline > li {
		position: relative;
		display: grid;
		grid-template-columns: 5.2rem 1fr;
		white-space: normal;
		column-gap: 2.2rem;
	}
	.timeline > li::before {
		content: '';
		position: absolute;
		left: var(--line-x);
		top: 0;
		bottom: 0;
		width: 8px;
		border-radius: 4px;
		background:
			repeating-linear-gradient(180deg, rgb(255 255 255 / 0.55) 0 3px, transparent 3px 14px),
			linear-gradient(90deg, #1b8fb3, #0e6f95);
		background-size:
			100% 28px,
			100% 100%;
	}
	:global(html[data-motion='full']) .ride::before,
	:global(html[data-motion='lite']) .ride::before {
		animation: current 1.6s linear infinite;
	}
	@keyframes current {
		to {
			background-position:
				0 28px,
				0 0;
		}
	}
	.boat {
		position: absolute;
		left: calc(var(--line-x) + 4px);
		top: 0.7rem;
		translate: -50% 0;
		display: grid;
		place-items: center;
		width: 30px;
		height: 30px;
		border-radius: 50%;
		background: var(--slab-2);
		color: var(--aqua);
		z-index: 1;
	}
	:global(html[data-motion='full']) .boat :global(svg) {
		animation: bob 2.6s ease-in-out infinite;
	}
	@keyframes bob {
		50% {
			translate: 0 -2px;
			rotate: -4deg;
		}
	}
	.stop {
		align-items: center;
		min-height: 2.6rem;
	}
	/* A pier post where the boat docks. */
	.stop::after {
		content: '';
		position: absolute;
		left: calc(var(--line-x) - 5px);
		width: 18px;
		height: 18px;
		border-radius: 5px;
		background: linear-gradient(180deg, #b07a3c, #7a5426);
		border: 2.5px solid var(--slab);
		box-shadow: 0 0 0 1.5px #5b3d17;
	}
	.stop.first::before {
		top: 50%;
	}
	.stop.last::before {
		bottom: 50%;
	}
	.change::before {
		background: repeating-linear-gradient(180deg, #6aa9c2 0 5px, transparent 5px 10px) !important;
		width: 3px !important;
		left: calc(var(--line-x) + 2.5px) !important;
	}
	.change.stormy::before {
		background: repeating-linear-gradient(
			180deg,
			var(--signal) 0 5px,
			transparent 5px 10px
		) !important;
	}
	.stop:has(+ .change)::before {
		bottom: 50%;
	}
	.change + .stop::before {
		top: 50%;
	}
	.marker {
		position: absolute;
		left: calc(var(--line-x) + 4px);
		top: 1.5rem;
		translate: -50% 0;
		display: grid;
		place-items: center;
		width: 34px;
		height: 34px;
		border-radius: 50%;
		background: var(--slab-2);
		z-index: 1;
	}
	.marker.storm {
		box-shadow:
			0 0 0 2.5px var(--signal),
			0 2px 6px rgb(2 26 44 / 0.25);
	}
	:global(html[data-motion='full']) .marker.storm :global(svg) {
		animation: toss 1.4s ease-in-out infinite;
	}
	:global(html[data-motion='full']) .marker.buoy :global(svg) {
		animation: bob 3s ease-in-out infinite;
	}
	@keyframes toss {
		25% {
			rotate: -10deg;
		}
		75% {
			rotate: 10deg;
		}
	}
	.clock {
		font-weight: 800;
		font-size: var(--step-2);
		text-align: right;
	}
	.station b {
		font-size: var(--step-0);
	}
	.code {
		color: var(--ink-2);
		font-size: var(--step--1);
		font-weight: 700;
		letter-spacing: 0.04em;
	}
	.ride-body,
	.change-body {
		grid-column: 2;
		padding: 0.6rem 0 0.9rem;
		display: grid;
		gap: 0.35rem;
	}
	.ride h2 {
		font-size: var(--step-0);
		font-weight: 700;
	}
	.num {
		display: inline-block;
		padding: 0 0.4rem;
		margin-right: 0.2rem;
		border-radius: 4px;
		background: var(--aqua);
		color: #04202f;
		font-weight: 800;
		letter-spacing: 0.03em;
	}
	.meta,
	.muted {
		color: var(--ink-2);
		font-size: var(--step--1);
	}
	.seat {
		display: flex;
		flex-wrap: wrap;
		gap: 0.2rem 0.6rem;
		align-items: baseline;
		padding: 0.45rem 0.6rem;
		border-radius: 10px;
		background: var(--paper);
	}
	.seat-label {
		font-weight: 600;
		font-size: var(--step--1);
	}
	.change-body {
		padding: 0.8rem 0.85rem 0.9rem;
		margin: 0.5rem 0;
		background: rgb(127 227 238 / 0.08);
		border: 1.5px solid rgb(127 227 238 / 0.3);
		border-radius: 14px;
	}
	.change.choppy .change-body {
		background: rgb(255 211 122 / 0.1);
		border-color: rgb(255 211 122 / 0.5);
	}
	.change.stormy .change-body {
		background: rgb(255 157 148 / 0.12);
		border-color: var(--signal);
	}
	.sea-line {
		display: grid;
		justify-items: start;
		gap: 0.2rem;
		font-size: var(--step--1);
		color: var(--ink-2);
	}
	.alts summary {
		min-height: 44px;
		display: flex;
		align-items: center;
		cursor: pointer;
		color: var(--coach);
		font-weight: 600;
	}
	.alts ul {
		margin: 0;
		padding-left: 1.1rem;
		display: grid;
		gap: 0.3rem;
	}
	.check {
		width: 100%;
		margin-top: 1rem;
	}
	.mapbox {
		margin-top: 1.25rem;
		padding: 0.2rem 0.9rem 0.95rem;
	}
	.mapbox :global(.map-section) {
		margin-top: 0.6rem;
	}
	@media (prefers-reduced-motion: reduce) {
		.ride::before,
		.boat :global(svg),
		.marker :global(svg) {
			animation: none !important;
		}
	}
</style>
