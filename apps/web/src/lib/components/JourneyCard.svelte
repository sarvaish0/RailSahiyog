<script lang="ts">
	import { clock, dayOffset } from '../format';
	import { changesLabel, duration, t } from '../i18n.svelte';
	import { placeFor } from '../places';
	import { stations } from '../stations.svelte';
	import { resolve } from '$app/paths';
	import { journeyId, queryToParams } from '../query';
	import type { Journey, SearchQuery, SeatResult } from '../types';
	import { goto } from '$app/navigation';
	import { ripple } from '../actions';
	import { journeySea } from '../journey';
	import { plink, sea } from '../sea.svelte';
	import JourneyStrip from './JourneyStrip.svelte';
	import SeaIcon from './SeaIcon.svelte';
	import SeatLine from './SeatLine.svelte';

	let {
		journey,
		query,
		seats,
		checking,
		seatClass,
		sampleData,
		canCheck = true,
		index = 0,
		oncheck
	}: {
		journey: Journey;
		query: SearchQuery;
		seats: Record<string, SeatResult>;
		checking: Record<string, boolean>;
		seatClass: string;
		sampleData: boolean;
		canCheck?: boolean;
		index?: number;
		oncheck: () => void;
	} = $props();

	const travelDate = $derived(query.date);
	const params = $derived(
		`${queryToParams(query)}&j=${encodeURIComponent(journeyId(journey.legs))}`
	);
	const name = (code: string) => placeFor(stations.index, code)?.label ?? code;
	const first = $derived(journey.legs[0]);
	const last = $derived(journey.legs[journey.legs.length - 1]);
	const arriveOffset = $derived(dayOffset(journey.arrival, travelDate));
	const departOffset = $derived(dayOffset(journey.departure, travelDate));
	const cross = $derived(journey.change_points.some((c) => c.recommended.cross_station));
	const anyChecking = $derived(journey.legs.some((l) => checking[l.seat_key]));
	const anyChecked = $derived(journey.legs.some((l) => seats[l.seat_key]?.status === 'checked'));
	const unchecked = $derived(
		journey.legs.some((l) => l.booking === 'open' && seats[l.seat_key]?.status !== 'checked')
	);
	const waits = $derived(journey.change_points.map((c) => c.recommended));
	const mood = $derived(journeySea(journey));
	const enter = $derived(index < 6 && sea.motion !== 'none');
	const depth = $derived(Math.min(journey.changes, 4));
	let pressed = $state(false);

	/* Opening details: the card bobs and (if sound is on) plinks first. */
	function open(e: MouseEvent) {
		const a = (e.target as Element).closest('a');
		if (!a || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
		plink();
		if (sea.motion === 'none') return;
		e.preventDefault();
		pressed = true;
		setTimeout(() => void goto(resolve(`/journey?${params}`)), 120);
	}
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<article
	class="card d{depth}"
	class:tight={journey.tight_connections > 0}
	class:enter
	class:pressed
	class:slab={depth >= 2}
	style:--i={index}
	use:ripple
	onclick={open}
>
	<span class="ripple-host" aria-hidden="true"></span>
	<div class="trip">
		<h2>
			<a href={resolve(`/journey?${params}`)} class="times">
				<span class="time">{clock(journey.departure)}</span>{#if departOffset > 0}<sup>
						{t('nextDay', { n: departOffset })}
					</sup>{/if}
				<span class="arrow" aria-hidden="true"></span>
				<span class="visually-hidden">–</span>
				<span class="time">{clock(journey.arrival)}</span>{#if arriveOffset > 0}<sup>
						{t('nextDay', { n: arriveOffset })}
					</sup>{/if}
				<span class="visually-hidden">, {t('viewJourney')}</span>
			</a>
		</h2>
		<p class="places">
			<span>{name(first.board.code)}</span>
			<span>{name(last.alight.code)}</span>
		</p>

		<JourneyStrip {journey} />

		<p class="facts">
			<span><b>{duration(journey.duration_minutes)}</b></span>
			<span>{changesLabel(journey.changes)}</span>
			{#each waits as w, i (i)}
				<span>
					{t('waitAt', {
						t: duration(w.wait_minutes),
						station: w.cross_station
							? `${name(w.alight_at.code)} → ${name(w.board_at.code)}`
							: name(w.board_at.code)
					})}
				</span>
			{/each}
		</p>

		{#if mood || cross || journey.legs.some((l) => l.unreserved)}
			<p class="badges">
				{#if mood === 'stormy'}
					<span class="badge tight" title={t('tightHint')}>
						<SeaIcon name="storm" size={20} />{t('seaStormy')}
					</span>
				{:else if mood === 'choppy'}
					<span class="badge choppy" title={t('seaChoppyHint')}>
						<SeaIcon name="choppy" size={20} />{t('seaChoppy')}
					</span>
				{:else if mood === 'calm'}
					<span class="badge calm" title={t('seaCalmHint')}>
						<SeaIcon name="calm" size={20} />{t('seaCalm')}
					</span>
				{/if}
				{#if cross}<span class="badge cross">
						<SeaIcon name="ferry" size={20} />{t('crossStation')}
					</span>{/if}
				{#if journey.legs.some((l) => l.unreserved)}<span class="badge plain">
						{t('unreserved')}
					</span>{/if}
			</p>
		{/if}
	</div>
	<div class="side">
		<div class="seats">
			<div class="seat-lines">
				{#each journey.legs as leg (leg.seat_key)}
					<SeatLine
						{leg}
						seat={seats[leg.seat_key]}
						checking={checking[leg.seat_key]}
						{seatClass}
					/>
				{/each}
			</div>
			{#if sampleData && anyChecked}
				<p class="sample">{t('seatsSample')}</p>
			{/if}
		</div>

		<div class="actions">
			{#if canCheck && unchecked && !anyChecking && journey.seat_check !== 'none'}
				<button type="button" class="btn" onclick={oncheck}>{t('checkSeats')}</button>
			{/if}
			<a class="more" href={resolve(`/journey?${params}`)}>{t('viewJourney')}</a>
		</div>
	</div>
</article>

<style>
	/* Surface cards (direct, 1 change) are light; deeper ones go dark. The
	 * .slab class on deep cards flips the text tokens, as on every panel. */
	.card {
		position: relative;
		display: grid;
		gap: 0.9rem 1.6rem;
		padding: 1.05rem 1.15rem 0.95rem;
		border-radius: var(--radius);
		border: 1.5px solid rgb(255 255 255 / 0.25);
		box-shadow: 0 18px 36px -22px rgb(0 0 0 / 0.75);
		color: var(--ink);
		transition: transform 160ms var(--ease-out);
	}
	.card:not(.slab) {
		--ink: #0b2239;
		--ink-2: #2f4a5f;
		--line: rgb(11 34 57 / 0.28);
		--surface: rgb(255 255 255 / 0.6);
		--paper: rgb(11 34 57 / 0.07);
		--coach: #07506f;
		--coach-wash: rgb(11 110 153 / 0.14);
		--coach-deep: #07506f;
		color-scheme: light;
	}
	.d0 {
		background: var(--d0);
	}
	.d1 {
		background: var(--d1);
	}
	.d2 {
		background: var(--d2);
	}
	.d3 {
		background: var(--d3);
	}
	.d4 {
		background: var(--d4);
	}
	.card.slab {
		--ink-2: #cfe9f0;
	}
	.card.tight {
		border: 2px solid var(--signal);
	}
	@media (min-width: 48rem) {
		.card {
			grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
			align-items: start;
		}
		.side {
			padding-left: 1.6rem;
			border-left: 1.5px dashed var(--line);
		}
	}
	.card.enter {
		animation: rise 280ms var(--ease-out) both;
		animation-delay: calc(var(--i) * 45ms);
	}
	@keyframes rise {
		from {
			opacity: 0;
			translate: 0 10px;
		}
	}
	.card.pressed {
		transform: scale(0.99);
	}
	.ripple-host {
		position: absolute;
		inset: 0;
		overflow: hidden;
		border-radius: inherit;
		pointer-events: none;
	}
	h2 {
		font-size: clamp(1.9rem, 3.2vw, 3rem);
		font-weight: 800;
		line-height: 1;
		letter-spacing: -0.02em;
	}
	.times {
		display: flex;
		align-items: center;
		gap: 0.25rem;
		color: var(--ink);
		text-decoration: none;
	}
	@media (hover: hover) and (pointer: fine) {
		.times:hover .time {
			text-decoration: underline;
			text-decoration-thickness: 3px;
		}
	}
	sup {
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--ink-2);
		vertical-align: super;
	}
	.arrow {
		flex: 1;
		height: 3px;
		margin: 0 0.6rem;
		border-radius: 2px;
		background: var(--ink);
		opacity: 0.5;
	}
	.places {
		display: flex;
		justify-content: space-between;
		gap: 1rem;
		margin-top: 0.3rem;
		color: var(--ink-2);
		font-size: var(--step--1);
		font-weight: 600;
	}
	.places span:last-child {
		text-align: right;
	}
	.facts {
		display: flex;
		flex-wrap: wrap;
		gap: 0 0.9rem;
	}
	.badges {
		display: flex;
		flex-wrap: wrap;
		gap: 0.35rem;
		margin-top: 0.4rem;
	}
	.seats {
		min-width: 0;
	}
	.seat-lines {
		display: grid;
		gap: 0.2rem;
	}
	.sample {
		margin-top: 0.3rem;
		font-size: var(--step--1);
		font-weight: 600;
		color: var(--amber);
	}
	.card:not(.slab) .sample {
		color: #6b4600;
	}
	.actions {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		margin-top: 0.6rem;
	}
	.more {
		margin-left: auto;
		min-height: 44px;
		display: inline-flex;
		align-items: center;
		font-weight: 700;
		color: var(--ink);
	}
</style>
