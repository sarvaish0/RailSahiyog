<script lang="ts">
	import { clock, dayOffset } from '../format';
	import { changesLabel, duration, t } from '../i18n.svelte';
	import { placeFor } from '../places';
	import { stations } from '../stations.svelte';
	import { resolve } from '$app/paths';
	import { journeyId, queryToParams } from '../query';
	import type { Journey, SearchQuery, SeatResult } from '../types';
	import { goto } from '$app/navigation';
	import { afloat, ripple } from '../actions';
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
	const wet = $derived(index < 4 && sea.motion === 'full');
	let bobbing = $state(false);

	/* Opening details: the card bobs and (if sound is on) plinks first. */
	function open(e: MouseEvent) {
		const a = (e.target as Element).closest('a');
		if (!a || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
		plink();
		if (sea.motion === 'none') return;
		e.preventDefault();
		bobbing = true;
		setTimeout(() => void goto(resolve(`/journey?${params}`)), 220);
	}
</script>

<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<article
	class="card"
	class:tight={journey.tight_connections > 0}
	class:wet
	class:bobbing
	style:--i={index}
	use:afloat
	use:ripple
	onclick={open}
>
	<span class="ripple-host" aria-hidden="true"></span>
	{#if wet}
		<span class="drips" aria-hidden="true"><i></i><i></i><i></i></span>
	{/if}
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

	<div class="seats">
		<div class="seat-lines">
			{#each journey.legs as leg (leg.seat_key)}
				<SeatLine {leg} seat={seats[leg.seat_key]} checking={checking[leg.seat_key]} {seatClass} />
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
</article>

<style>
	.card {
		position: relative;
		background: var(--panel);
		border: 1px solid var(--panel-edge);
		border-radius: var(--radius);
		padding: 0.95rem 1rem 0.85rem;
		box-shadow:
			0 1px 0 #fff inset,
			0 14px 30px -14px rgb(2 26 44 / 0.55);
		transform-origin: 50% 100%;
	}
	/* Glassy sheen and condensation beads along the top edge. */
	.card::before,
	.card::after {
		content: '';
		position: absolute;
		pointer-events: none;
		border-radius: inherit;
	}
	.card::before {
		inset: 0;
		background: linear-gradient(
			115deg,
			rgb(255 255 255 / 0.55) 0 12%,
			transparent 12% 70%,
			rgb(255 255 255 / 0.25) 70% 74%,
			transparent 74%
		);
		mix-blend-mode: soft-light;
	}
	.card::after {
		inset: -3px 8% auto;
		height: 10px;
		border-radius: 0;
		background:
			radial-gradient(
				circle at 4% 60%,
				rgb(255 255 255 / 0.95) 0 1.6px,
				rgb(11 110 153 / 0.35) 2.2px,
				transparent 3px
			),
			radial-gradient(
				circle at 17% 40%,
				rgb(255 255 255 / 0.95) 0 2.2px,
				rgb(11 110 153 / 0.35) 2.8px,
				transparent 3.6px
			),
			radial-gradient(
				circle at 31% 70%,
				rgb(255 255 255 / 0.95) 0 1.2px,
				rgb(11 110 153 / 0.3) 1.8px,
				transparent 2.4px
			),
			radial-gradient(
				circle at 52% 50%,
				rgb(255 255 255 / 0.95) 0 1.8px,
				rgb(11 110 153 / 0.35) 2.4px,
				transparent 3.2px
			),
			radial-gradient(
				circle at 68% 65%,
				rgb(255 255 255 / 0.95) 0 1.3px,
				rgb(11 110 153 / 0.3) 1.9px,
				transparent 2.5px
			),
			radial-gradient(
				circle at 83% 45%,
				rgb(255 255 255 / 0.95) 0 2px,
				rgb(11 110 153 / 0.35) 2.6px,
				transparent 3.4px
			),
			radial-gradient(
				circle at 97% 60%,
				rgb(255 255 255 / 0.95) 0 1.4px,
				rgb(11 110 153 / 0.3) 2px,
				transparent 2.6px
			);
	}
	.ripple-host {
		position: absolute;
		inset: 0;
		overflow: hidden;
		border-radius: inherit;
		pointer-events: none;
	}
	.card.tight {
		border-left: 5px solid var(--signal);
	}
	/* Rising from below the waterline, then dripping (first 4 cards only). */
	.card.wet {
		animation: surface 0.8s cubic-bezier(0.2, 0.9, 0.3, 1.25) both;
		animation-delay: calc(var(--i) * 90ms);
	}
	@keyframes surface {
		from {
			translate: 0 56px;
			opacity: 0;
			filter: blur(2px) saturate(0.6);
		}
		60% {
			opacity: 1;
			filter: none;
		}
		to {
			translate: 0 0;
		}
	}
	.drips {
		position: absolute;
		inset: auto 10% 0;
		height: 0;
		pointer-events: none;
	}
	.drips i {
		position: absolute;
		top: -2px;
		width: 6px;
		height: 8px;
		border-radius: 50% 50% 50% 50% / 60% 60% 40% 40%;
		background: radial-gradient(circle at 35% 35%, #fff, rgb(63 194 207 / 0.9));
		opacity: 0;
		animation: drip 1.1s ease-in both;
		animation-delay: calc(var(--i) * 90ms + 0.55s);
	}
	.drips i:nth-child(1) {
		left: 12%;
	}
	.drips i:nth-child(2) {
		left: 47%;
		animation-delay: calc(var(--i) * 90ms + 0.75s);
	}
	.drips i:nth-child(3) {
		left: 83%;
		animation-delay: calc(var(--i) * 90ms + 0.65s);
	}
	@keyframes drip {
		0% {
			opacity: 0;
			translate: 0 -4px;
			scale: 0.4 0.4;
		}
		25% {
			opacity: 1;
			scale: 1 1.2;
		}
		100% {
			opacity: 0;
			translate: 0 26px;
			scale: 0.7 1.4;
		}
	}
	/* Floating into view: a small, settling sway. */
	.card:global(.afloat) {
		animation: sway-in 2.2s ease-out;
	}
	.card.wet:global(.afloat) {
		animation:
			surface 0.8s cubic-bezier(0.2, 0.9, 0.3, 1.25) both calc(var(--i) * 90ms),
			sway-in 2.2s ease-out calc(var(--i) * 90ms + 0.8s);
	}
	@keyframes sway-in {
		20% {
			rotate: 1.6deg;
		}
		45% {
			rotate: -1.1deg;
		}
		70% {
			rotate: 0.5deg;
		}
		to {
			rotate: 0deg;
		}
	}
	.card.bobbing {
		animation: bob-open 0.22s ease-in-out !important;
	}
	@keyframes bob-open {
		50% {
			translate: 0 5px;
			scale: 0.985;
		}
	}
	h2 {
		font-size: var(--step-2);
		line-height: 1.1;
	}
	.times {
		display: flex;
		align-items: center;
		gap: 0.25rem;
		color: var(--ink);
		text-decoration: none;
		font-weight: 700;
		letter-spacing: -0.01em;
	}
	.times:hover .time {
		text-decoration: underline;
	}
	sup {
		font-size: 0.75rem;
		font-weight: 600;
		color: var(--ink-2);
		vertical-align: super;
	}
	.arrow {
		flex: 1;
		height: 2px;
		margin: 0 0.5rem;
		background: var(--line);
	}
	.places {
		display: flex;
		justify-content: space-between;
		gap: 1rem;
		color: var(--ink-2);
		font-size: var(--step--1);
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
		margin-top: 0.6rem;
		padding-top: 0.55rem;
		border-top: 1.5px dashed var(--line);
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
	.actions {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 0.75rem;
		margin-top: 0.6rem;
	}
	.actions .btn {
		position: relative;
		border-radius: 999px;
	}
	.more {
		margin-left: auto;
		min-height: 44px;
		display: inline-flex;
		align-items: center;
		font-weight: 600;
	}
</style>
