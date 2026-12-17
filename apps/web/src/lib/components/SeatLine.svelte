<script lang="ts">
	/* Seat status for one leg, in words; colour only repeats what the words say. */
	import { longDate, t } from '../i18n.svelte';
	import type { MessageKey } from '../messages';
	import type { Leg, SeatResult } from '../types';
	import SeaIcon from './SeaIcon.svelte';

	let {
		leg,
		seat,
		checking = false,
		seatClass,
		showTrain = true,
		allClasses = false
	}: {
		leg: Leg;
		seat: SeatResult | undefined;
		checking?: boolean;
		seatClass: string;
		showTrain?: boolean;
		allClasses?: boolean;
	} = $props();

	const preferred = $derived(
		seat?.classes.find((c) => c.class_code === (seat?.preferred_class ?? seatClass))
	);
	const others = $derived(
		seat?.classes.filter((c) => c.class_code !== (seat?.preferred_class ?? seatClass)) ?? []
	);
	const tone = $derived(
		preferred?.kind === 'available'
			? 'go'
			: preferred?.kind === 'rac' || preferred?.kind === 'waitlist'
				? 'wait'
				: preferred
					? 'no'
					: 'none'
	);
</script>

<div class="seat {tone}">
	{#if showTrain}<span class="train">{leg.train}</span>{/if}
	{#if leg.unreserved || leg.booking === 'unreserved'}
		<span class="muted">{t('unreserved')}</span>
	{:else if leg.booking === 'not_open_yet'}
		<span class="muted">
			{t('seatsNotOpen', { date: leg.booking_opens_on ? longDate(leg.booking_opens_on) : '' })}
		</span>
	{:else if leg.booking === 'departed'}
		<span class="muted">{t('seatsDeparted')}</span>
	{:else if checking}
		<span class="muted"><span class="dot" aria-hidden="true"></span>{t('checking')}</span>
	{:else if !seat || seat.status === 'not_checked'}
		<span class="muted">{t('seatsNotChecked')}</span>
	{:else if seat.status === 'checked'}
		<span class="cls">{seat.preferred_class}</span>
		{#if preferred}
			<span class="buoy">
				<SeaIcon
					name={tone === 'go' ? 'buoy-go' : tone === 'wait' ? 'buoy-wait' : 'buoy-sunk'}
					size={24}
				/>
			</span>
			<span class="status">
				{t(`kind_${preferred.kind}` as MessageKey)}{preferred.count !== null
					? ` ${preferred.count}`
					: ''}
			</span>
		{:else}
			<span class="muted">{t('kind_unknown')}</span>
		{/if}
		{#if allClasses && others.length}
			<span class="others">
				{#each others as c (c.class_code)}
					<span>
						{c.class_code}
						{t(`kind_${c.kind}` as MessageKey)}{c.count !== null ? ` ${c.count}` : ''}
					</span>
				{/each}
			</span>
		{/if}
		{#if !seat.authoritative}<span class="muted">({t('seatsForecast')})</span>{/if}
	{:else if seat.status === 'budget_exhausted'}
		<span class="muted">{t('seatsBudget')}</span>
	{:else if seat.status === 'not_open_yet'}
		<span class="muted">
			{t('seatsNotOpen', { date: seat.booking_opens_on ? longDate(seat.booking_opens_on) : '' })}
		</span>
	{:else if seat.status === 'departed'}
		<span class="muted">{t('seatsDeparted')}</span>
	{:else if seat.status === 'unreserved'}
		<span class="muted">{t('unreserved')}</span>
	{:else}
		<span class="err">{t('seatsError')}</span>
	{/if}
</div>

<style>
	.seat {
		display: flex;
		flex-wrap: wrap;
		align-items: baseline;
		gap: 0.15rem 0.5rem;
		font-size: var(--step--1);
	}
	.train {
		font-weight: 700;
		min-width: 3.2rem;
		letter-spacing: 0.02em;
	}
	.cls {
		font-weight: 700;
	}
	.buoy {
		display: inline-flex;
		align-self: center;
		margin: -6px -0.2rem -4px;
	}
	:global(html[data-motion='full']) .go .buoy {
		animation: buoy-bob 2.4s ease-in-out infinite;
	}
	@keyframes buoy-bob {
		50% {
			translate: 0 -2px;
		}
	}
	.status {
		font-weight: 700;
		padding: 0 0.4rem;
		border-radius: 4px;
	}
	.go .status {
		background: var(--go-wash);
		color: var(--go);
	}
	.wait .status {
		background: var(--amber-wash);
		color: var(--amber);
	}
	.no .status {
		background: var(--signal-wash);
		color: var(--signal);
	}
	.muted,
	.others {
		color: var(--ink-2);
	}
	.others {
		display: inline-flex;
		flex-wrap: wrap;
		gap: 0 0.6rem;
	}
	.err {
		color: var(--signal);
		font-weight: 600;
	}
	.dot {
		display: inline-block;
		width: 0.6rem;
		height: 0.6rem;
		margin-right: 0.35rem;
		border-radius: 50%;
		background: var(--coach);
		animation: pulse 1s ease-in-out infinite alternate;
	}
	@keyframes pulse {
		from {
			opacity: 0.25;
		}
	}
</style>
