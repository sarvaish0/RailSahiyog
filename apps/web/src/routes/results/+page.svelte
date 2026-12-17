<script lang="ts">
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import { onMount } from 'svelte';
	import { APP_NAME } from '#lib/app-info.js';
	import JourneyCard from '#lib/components/JourneyCard.svelte';
	import SeaIcon from '#lib/components/SeaIcon.svelte';
	import TideLoader from '#lib/components/TideLoader.svelte';
	import { addDays } from '#lib/format.js';
	import { seaFor, setSea } from '#lib/sea.svelte.js';
	import { changesLimit, duration, i18n, longDate, t } from '#lib/i18n.svelte.js';
	import { journeyHasSeats } from '#lib/journey.js';
	import { placeFor } from '#lib/places.js';
	import { prefs } from '#lib/prefs.svelte.js';
	import { journeyId, queryFromParams, queryToParams, SORTS } from '#lib/query.js';
	import { session } from '#lib/session.svelte.js';
	import { loadStations, stations } from '#lib/stations.svelte.js';
	import type { MessageKey } from '#lib/messages.js';
	import type { SortOrder } from '#lib/types.js';

	const query = $derived(queryFromParams(page.url.searchParams));
	let onlyWithSeats = $state(false);

	$effect(() => {
		if (query) session.open(query, prefs.seatClass);
	});
	// The sea follows the first journey's departure, or the leave-after time.
	$effect(() => {
		const first = session.response?.journeys[0]?.departure;
		if (first) setSea(seaFor(first));
		else if (query?.departAfter) setSea(seaFor(query.departAfter));
	});

	onMount(() => {
		void loadStations();
		return () => session.stop();
	});

	const SORT_LABEL: Record<SortOrder, MessageKey> = {
		best: 'sortBest',
		fastest: 'sortFastest',
		fewest_changes: 'sortFewest',
		shortest_wait: 'sortWait'
	};

	const name = (v: string) => placeFor(stations.index, v)?.label ?? v;
	const response = $derived(session.response);
	const journeys = $derived(
		(response?.journeys ?? []).filter(
			(j) => !onlyWithSeats || journeyHasSeats(j, session.seats) === true
		)
	);
	const anyChecked = $derived(Object.values(session.seats).some((s) => s.status === 'checked'));
	const count = $derived(
		response
			? response.total === 1
				? t('resultsOne')
				: t('resultsCount', { n: response.total })
			: ''
	);
	const savedWhen = $derived(
		session.savedAt
			? new Intl.DateTimeFormat(i18n.locale === 'hi' ? 'hi-IN' : 'en-IN', {
					dateStyle: 'medium',
					timeStyle: 'short'
				}).format(new Date(session.savedAt))
			: ''
	);
</script>

<svelte:head>
	<title
		>{query
			? `${name(query.from)} – ${name(query.to)}, ${longDate(query.date)} · `
			: ''}{APP_NAME}</title
	>
</svelte:head>

{#if !query}
	<p class="notice">{t('pickBoth')}</p>
	<p><a class="btn" href={resolve('/')}>{t('editSearch')}</a></p>
{:else}
	<header class="board panel">
		<h1>
			<span>{name(query.from)}</span>
			<span class="to" aria-hidden="true"></span>
			<span class="visually-hidden">{t('to')}</span>
			<span>{name(query.to)}</span>
		</h1>
		<p class="sub">
			{longDate(query.date)}{query.departAfter
				? `, ${t('afterTime', { t: query.departAfter })}`
				: ''},
			{changesLimit(query.maxChanges)},
			{t('waitShort', { t: duration(query.maxWaitMinutes) })}{query.reservedOnly
				? `, ${t('reservedOnly')}`
				: ''}
		</p>
		<a class="edit" href={resolve(`/?${queryToParams(query)}`)}>{t('editSearch')}</a>
	</header>

	<nav class="sorts" aria-label={t('sortBy')}>
		{#each SORTS as s (s)}
			<a
				href={resolve(`/results?${queryToParams({ ...query, sort: s })}`)}
				aria-current={query.sort === s ? 'true' : undefined}
				data-sveltekit-replacestate
				data-sveltekit-noscroll
			>
				{t(SORT_LABEL[s])}
			</a>
		{/each}
	</nav>

	<div class="status-row panel">
		<p role="status" aria-live="polite" class="count">
			{#if session.status === 'loading'}{t('searching')}{:else if response}{count}{/if}
		</p>
		{#if anyChecked}
			<label class="filter">
				<input type="checkbox" bind:checked={onlyWithSeats} />
				{t('onlyWithSeats', { cls: response?.seats?.preferred_class ?? prefs.seatClass })}
			</label>
		{/if}
	</div>

	{#if response?.seats?.sample_data && anyChecked}
		<p class="driftwood sample">{t('seatsSampleLong')}</p>
	{/if}

	{#if session.status === 'offline-saved'}
		<p class="notice">{t('offlineSaved', { when: savedWhen })}</p>
	{:else if session.status === 'offline-none'}
		<p class="notice">{t('offlineNone')}</p>
	{:else if session.status === 'error'}
		<div class="notice error" role="alert">
			<p>{t('errorGeneric', { msg: session.error })}</p>
			<button type="button" class="btn" onclick={() => session.open(query, prefs.seatClass)}>
				{t('retry')}
			</button>
		</div>
	{/if}

	{#if session.status === 'loading'}
		<TideLoader />
		<ol class="list" aria-hidden="true">
			{#each [0, 1, 2] as i (i)}<li class="ghost"></li>{/each}
		</ol>
	{:else if response && response.total === 0}
		<div class="empty">
			<div class="bottle" aria-hidden="true"><SeaIcon name="bottle" size={88} /></div>
			<div class="message panel">
				<h2>{t('noRoutes')}</h2>
				<p>{t('noJourneysHint')}</p>
			</div>
			<div class="floats">
				<a
					class="btn float"
					href={resolve(`/results?${queryToParams({ ...query, date: addDays(query.date, -1) })}`)}
				>
					{t('tryDayBefore')}
				</a>
				<a
					class="btn float"
					href={resolve(`/results?${queryToParams({ ...query, date: addDays(query.date, 1) })}`)}
				>
					{t('tryDayAfter')}
				</a>
				<a class="btn float" href={resolve(`/?${queryToParams(query)}`)}>{t('editSearch')}</a>
			</div>
		</div>
	{:else if response}
		<ol class="list">
			{#each journeys as j, index (journeyId(j.legs))}
				<li>
					<JourneyCard
						{index}
						journey={j}
						{query}
						seats={session.seats}
						checking={session.checking}
						seatClass={response.seats?.preferred_class ?? prefs.seatClass}
						sampleData={response.seats?.sample_data ?? false}
						canCheck={prefs.online && session.status === 'ready'}
						oncheck={() => session.checkSeats(j)}
					/>
				</li>
			{/each}
		</ol>
		{#if response.journeys.length < response.total && session.status === 'ready' && prefs.online}
			<button
				type="button"
				class="btn more"
				disabled={session.loadingMore}
				onclick={() => void session.loadMore()}
			>
				{t('showMore')}
			</button>
		{/if}
	{/if}
	{#if response && response.journeys.length && journeys.length === 0}
		<p class="notice panel">{t('noSeatsMatch')}</p>
	{/if}
{/if}

<style>
	.board {
		position: relative;
		margin-top: 0.4rem;
		padding: 0.8rem 1rem 0.85rem;
	}
	h1 {
		display: flex;
		flex-wrap: wrap;
		align-items: center;
		gap: 0.1rem 0.6rem;
		font-size: var(--step-2);
		line-height: 1.1;
		padding-right: 5rem;
	}
	.to {
		width: 1.6rem;
		height: 10px;
		background: no-repeat center / 100% 100%
			url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 10'%3E%3Cpath d='M1 5q4-4 8 0t8 0 8 0M25 1l5 4-5 4' fill='none' stroke='%230b2239' stroke-width='2' stroke-linecap='round'/%3E%3C/svg%3E");
	}
	.sub {
		margin-top: 0.25rem;
		font-size: var(--step--1);
		color: var(--ink-2);
	}
	.edit {
		position: absolute;
		top: 0.5rem;
		right: 0.7rem;
		min-height: 44px;
		display: inline-flex;
		align-items: center;
		font-weight: 700;
		font-size: var(--step--1);
	}
	/* Sort chips as a tide gauge: the chosen one fills with water. */
	.sorts {
		display: flex;
		gap: 0.45rem;
		overflow-x: auto;
		margin: 1.1rem -1rem 0;
		padding: 0.2rem 1rem 0.4rem;
		scrollbar-width: none;
	}
	.sorts a {
		position: relative;
		overflow: hidden;
		isolation: isolate;
		flex: none;
		display: inline-flex;
		align-items: center;
		min-height: 44px;
		padding: 0 1rem;
		border-radius: 999px;
		border: 1px solid var(--panel-edge);
		background: var(--panel);
		color: var(--ink);
		text-decoration: none;
		font-weight: 600;
		box-shadow: 0 6px 14px -8px rgb(2 26 44 / 0.6);
		transition: color 0.35s;
	}
	.sorts a::before {
		content: '';
		position: absolute;
		inset: auto -20% 0;
		height: 0;
		z-index: -1;
		background:
			url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 8'%3E%3Cpath d='M0 4q5-4 10 0t10 0 10 0 10 0V8H0z' fill='%230b6e99'/%3E%3C/svg%3E")
				repeat-x 0 0 / 40px 8px,
			linear-gradient(var(--coach), var(--coach-deep)) no-repeat 0 7px / 100% 100%;
		transition: height 0.5s cubic-bezier(0.3, 0.7, 0.3, 1);
	}
	.sorts a[aria-current='true'] {
		color: #fff;
	}
	.sorts a[aria-current='true']::before {
		height: 130%;
		animation: lap 2.5s linear infinite;
	}
	@keyframes lap {
		to {
			background-position:
				40px 0,
				0 7px;
		}
	}
	:global(html[data-motion='none']) .sorts a::before {
		transition: none;
		animation: none;
	}
	.status-row {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		align-items: center;
		gap: 0.2rem 1rem;
		margin: 0.6rem 0 0.75rem;
		padding: 0.2rem 0.9rem;
		border-radius: 999px;
	}
	.count {
		font-weight: 700;
		min-height: 44px;
		display: flex;
		align-items: center;
	}
	.filter {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		min-height: 44px;
		font-size: var(--step--1);
	}
	.filter input {
		width: 20px;
		height: 20px;
		accent-color: var(--coach);
	}
	.notice,
	.driftwood {
		margin: 0.5rem 0 0.9rem;
	}
	.notice.error {
		border-left-color: var(--signal);
		background: var(--signal-wash);
		display: grid;
		gap: 0.5rem;
		justify-items: start;
	}
	.list {
		list-style: none;
		margin: 0;
		padding: 0;
		display: grid;
		gap: 0.9rem;
	}
	.ghost {
		height: 11rem;
		border-radius: var(--radius);
		background: rgb(255 255 255 / 0.25);
	}
	/* A message in a bottle on a calm, empty sea. */
	.empty {
		display: grid;
		justify-items: center;
		gap: 0.9rem;
		margin-top: 1.5rem;
		text-align: center;
	}
	.bottle {
		filter: drop-shadow(0 8px 6px rgb(2 26 44 / 0.35));
	}
	:global(html[data-motion='full']) .bottle,
	:global(html[data-motion='lite']) .bottle {
		animation: drift-bottle 4s ease-in-out infinite;
	}
	@keyframes drift-bottle {
		50% {
			translate: 0 -8px;
			rotate: 6deg;
		}
	}
	.message {
		padding: 0.9rem 1.1rem;
	}
	.empty h2 {
		font-size: var(--step-1);
	}
	.floats {
		display: flex;
		flex-wrap: wrap;
		justify-content: center;
		gap: 0.6rem;
	}
	.float {
		border-radius: 999px;
		background: var(--panel);
		border-color: var(--panel-edge);
		color: var(--coach-deep);
		box-shadow: 0 10px 18px -10px rgb(2 26 44 / 0.8);
	}
	:global(html[data-motion='full']) .float {
		animation: float 3.2s ease-in-out infinite;
	}
	.float:nth-child(2) {
		animation-delay: -1.1s;
	}
	.float:nth-child(3) {
		animation-delay: -2.2s;
	}
	@keyframes float {
		50% {
			translate: 0 -5px;
		}
	}
	.more {
		width: 100%;
		margin-top: 1rem;
		border-radius: 999px;
		background: var(--panel);
	}
</style>
