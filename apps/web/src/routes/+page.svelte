<script lang="ts">
	import { goto } from '$app/navigation';
	import { resolve } from '$app/paths';
	import { onMount } from 'svelte';
	import { APP_NAME } from '#lib/app-info.js';
	import StationField from '#lib/components/StationField.svelte';
	import { addDays, todayInIndia } from '#lib/format.js';
	import { changesLabel, changesLimit, duration, longDate, t } from '#lib/i18n.svelte.js';
	import { placeFor } from '#lib/places.js';
	import { prefs, setSeatClass } from '#lib/prefs.svelte.js';
	import {
		DEFAULT_MAX_CHANGES,
		DEFAULT_MAX_WAIT,
		MAX_CHANGES,
		queryFromParams,
		queryToParams,
		WAIT_CHOICES
	} from '#lib/query.js';
	import { clearRecent, loadRecent, type SavedSearch } from '#lib/recent.js';
	import { loadStations, stations } from '#lib/stations.svelte.js';
	import { nowInIndia, seaFor, setSea } from '#lib/sea.svelte.js';
	import { SEAT_CLASSES, type SearchQuery, type SeatClass } from '#lib/types.js';

	const today = todayInIndia();
	let from = $state('');
	let to = $state('');
	let date = $state(today);
	let departAfter = $state('');
	let maxChanges = $state(DEFAULT_MAX_CHANGES);
	let maxWait = $state(DEFAULT_MAX_WAIT);
	let reservedOnly = $state(false);
	let seatClass = $state<SeatClass>(prefs.seatClass);
	let problem = $state<'' | 'from' | 'to' | 'both' | 'same'>('');
	let recent = $state<SavedSearch[]>([]);

	onMount(() => {
		recent = loadRecent(localStorage);
		// "Change search" brings the query along; otherwise start from the last one.
		const fromLink = queryFromParams(new URLSearchParams(location.search));
		const last = fromLink ?? recent[0]?.query;
		if (fromLink) {
			date = fromLink.date < today ? today : fromLink.date;
			departAfter = fromLink.departAfter;
		}
		if (last) {
			from = last.from;
			to = last.to;
			maxChanges = last.maxChanges;
			maxWait = last.maxWaitMinutes;
			reservedOnly = last.reservedOnly;
		}
		void loadStations();
	});

	let spinning = $state(false);
	// The sea follows the time you plan to leave (now, if not set).
	$effect(() => {
		setSea(seaFor(departAfter || nowInIndia()));
	});

	function swap() {
		[from, to] = [to, from];
		spinning = true;
	}

	function placeName(v: string): string {
		const o = placeFor(stations.index, v);
		return o ? o.label : v;
	}

	function submit(e: SubmitEvent) {
		e.preventDefault();
		problem = !from && !to ? 'both' : !from ? 'from' : !to ? 'to' : '';
		if (!problem && from.toLowerCase() === to.toLowerCase()) problem = 'same';
		if (problem) {
			document.getElementById(problem === 'to' ? 'to' : 'from')?.focus();
			return;
		}
		setSeatClass(seatClass);
		const q: SearchQuery = {
			from,
			to,
			date,
			departAfter,
			maxChanges,
			maxWaitMinutes: maxWait,
			reservedOnly,
			sort: 'best'
		};
		void goto(resolve(`/results?${queryToParams(q)}`));
	}

	function openSaved(s: SavedSearch) {
		void goto(resolve(`/results?${queryToParams(s.query)}`));
	}

	const problemText = $derived(
		problem === 'both'
			? t('pickBoth')
			: problem === 'from'
				? t('pickFrom')
				: problem === 'to'
					? t('pickTo')
					: problem === 'same'
						? t('samePlace')
						: ''
	);
	const optionsSummary = $derived(
		[
			changesLimit(maxChanges),
			t('waitShort', { t: duration(maxWait) }),
			departAfter ? t('afterTime', { t: departAfter }) : '',
			reservedOnly ? t('reservedOnly') : ''
		]
			.filter(Boolean)
			.join(', ')
	);
	const changeChoices = Array.from({ length: MAX_CHANGES + 1 }, (_, i) => i);
</script>

<svelte:head>
	<title>{APP_NAME}</title>
	<meta name="description" content={t('appTagline')} />
</svelte:head>

<div class="home">
	<div class="pane panel">
		<h1 class="tagline">{t('appTagline')}</h1>

		<form class="search" onsubmit={submit} novalidate>
			<div class="board">
				<StationField
					id="from"
					label={t('from')}
					bind:value={from}
					invalid={problem === 'from' || problem === 'both' || problem === 'same'}
					describedby={problem ? 'form-problem' : undefined}
				/>
				<div class="rule" aria-hidden="true"></div>
				<StationField
					id="to"
					label={t('to')}
					bind:value={to}
					invalid={problem === 'to' || problem === 'both' || problem === 'same'}
					describedby={problem ? 'form-problem' : undefined}
				/>
				<button
					type="button"
					class="swap"
					class:spin={spinning}
					onclick={swap}
					onanimationend={() => (spinning = false)}
					aria-label={t('swap')}
				>
					<svg viewBox="0 0 32 32" width="28" height="28" aria-hidden="true">
						<path
							d="M17.2 16.0 L17.3 16.2 L17.4 16.3 L17.4 16.5 L17.5 16.8 L17.5 17.0 L17.4 17.2 L17.3 17.5 L17.2 17.7 L17.0 18.0 L16.8 18.2 L16.6 18.4 L16.3 18.5 L16.0 18.7 L15.7 18.8 L15.3 18.8 L15.0 18.8 L14.6 18.8 L14.2 18.7 L13.8 18.6 L13.4 18.4 L13.1 18.1 L12.7 17.8 L12.5 17.4 L12.2 17.0 L12.0 16.6 L11.8 16.1 L11.7 15.6 L11.7 15.0 L11.7 14.5 L11.9 14.0 L12.0 13.4 L12.3 12.9 L12.6 12.4 L13.0 11.9 L13.5 11.5 L14.0 11.1 L14.5 10.8 L15.2 10.5 L15.8 10.4 L16.5 10.3 L17.2 10.3 L17.9 10.3 L18.6 10.5 L19.3 10.8 L20.0 11.1 L20.7 11.5 L21.2 12.1 L21.8 12.7 L22.2 13.3 L22.6 14.1 L22.9 14.9 L23.1 15.7 L23.2 16.6 L23.2 17.4 L23.1 18.3 L22.9 19.2 L22.5 20.1 L22.1 20.9 L21.5 21.7 L20.9 22.4 L20.2 23.0 L19.3 23.6 L18.4 24.0 L17.5 24.4 L16.5 24.6 L15.4 24.7 L14.4 24.7 L13.3 24.5 L12.3 24.3 L11.2 23.8 L10.3 23.3 L9.3 22.6 L8.5 21.9 L7.8 21.0 L7.1 20.0 L6.6 19.0 L6.2 17.8 L5.9 16.7 L5.8 15.4 L5.8 14.2 L6.0 13.0 L6.3 11.7 L6.8 10.6 L7.5 9.4 L8.2 8.4 L9.1 7.4 L10.1 6.6 L11.3 5.8 L12.5 5.2 L13.8 4.8 L15.1 4.5 L16.5 4.3 L17.9 4.4 L19.3 4.6 L20.7 4.9 L22.1 5.5 L23.4 6.2 L24.6 7.1 L25.7 8.1 L26.6 9.2 L27.5 10.5 L28.2 11.9 L28.7 13.3 L29.0 14.9"
							fill="none"
							stroke="currentColor"
							stroke-width="2.2"
							stroke-linecap="round"
						/>
					</svg>
				</button>
			</div>

			{#if problemText}
				<p id="form-problem" class="problem" role="alert">{problemText}</p>
			{/if}

			<fieldset class="when">
				<legend class="visually-hidden">{t('date')}</legend>
				<div class="chips">
					<button
						type="button"
						class="chip"
						aria-pressed={date === today}
						onclick={() => (date = today)}
					>
						{t('today')}
					</button>
					<button
						type="button"
						class="chip"
						aria-pressed={date === addDays(today, 1)}
						onclick={() => (date = addDays(today, 1))}
					>
						{t('tomorrow')}
					</button>
				</div>
				<label class="date">
					<span class="visually-hidden">{t('date')}</span>
					<input type="date" bind:value={date} min={today} required />
					<span class="date-text" aria-hidden="true">{longDate(date)}</span>
				</label>
			</fieldset>

			<details class="options">
				<summary>
					<span>{t('moreOptions')}</span>
					<span class="summary-values">
						{optionsSummary}
					</span>
				</summary>

				<fieldset class="row">
					<legend>{t('changes')}</legend>
					<p class="hint" id="changes-hint">{t('changesHint')}</p>
					<div class="segmented">
						{#each changeChoices as n (n)}
							<label>
								<input
									type="radio"
									name="changes"
									value={n}
									bind:group={maxChanges}
									aria-describedby="changes-hint"
								/>
								<span>{n === 0 ? t('direct') : n}</span>
							</label>
						{/each}
					</div>
				</fieldset>

				<div class="row two">
					<label class="stack">
						<span class="label">{t('maxWait')}</span>
						<select bind:value={maxWait}>
							{#each WAIT_CHOICES as w (w)}
								<option value={w}>{duration(w)}</option>
							{/each}
						</select>
					</label>
					<label class="stack">
						<span class="label">{t('leaveAfter')}</span>
						<input type="time" bind:value={departAfter} step="900" />
					</label>
				</div>

				<label class="switch">
					<input type="checkbox" role="switch" bind:checked={reservedOnly} />
					<span class="switch-text">
						<span class="label">{t('reservedOnly')}</span>
						<span class="hint">{t('reservedOnlyHint')}</span>
					</span>
				</label>

				<label class="stack">
					<span class="label">{t('seatClass')}</span>
					<select bind:value={seatClass}>
						{#each SEAT_CLASSES as c (c)}
							<option value={c}>{c}</option>
						{/each}
					</select>
				</label>
			</details>

			<button class="btn primary go" type="submit">{t('findJourneys')}</button>
		</form>
	</div>

	<div class="side">
		{#if recent.length}
			<section class="recent panel" aria-labelledby="recent-title">
				<div class="recent-head">
					<h2 id="recent-title">{t('recent')}</h2>
					<button
						type="button"
						class="link"
						onclick={() => {
							clearRecent(localStorage);
							recent = [];
						}}
					>
						{t('clearRecent')}
					</button>
				</div>
				<p class="hint">{t('recentSaved')}</p>
				<ul>
					{#each recent as s (s.key)}
						<li>
							<button type="button" onclick={() => openSaved(s)}>
								<span class="pair">{placeName(s.query.from)} – {placeName(s.query.to)}</span>
								<span class="hint">{longDate(s.query.date)}</span>
							</button>
						</li>
					{/each}
				</ul>
			</section>
		{/if}
		<ol class="depths" aria-hidden="true">
			{#each [0, 1, 2, 3, 4] as d (d)}
				<li class={`d${d}`}>
					<span class="n">{d}</span>
					<span class="w">{d === 0 ? t('direct') : changesLabel(d)}</span>
				</li>
			{/each}
		</ol>
	</div>
</div>

<style>
	/* Wide screens: the search is a tall slab pinned to the left edge, the
	 * open water stays visible on the right with the recent trips resting low. */
	.home {
		display: grid;
		gap: 1.25rem;
		padding-top: 0.5rem;
	}
	.pane {
		padding: clamp(1.1rem, 2.4vw, 2rem);
	}
	@media (min-width: 64rem) {
		.home {
			grid-template-columns: minmax(28rem, 36vw) 1fr;
			gap: var(--gutter);
			min-height: calc(100dvh - 8rem);
			align-items: start;
		}
		.pane {
			position: sticky;
			top: 0.75rem;
		}
		.recent {
			justify-self: end;
			width: min(34rem, 100%);
		}
	}

	.tagline {
		font-size: var(--step-4);
		font-weight: 800;
		line-height: 0.98;
		letter-spacing: -0.035em;
		margin: 0.2rem 0 1.5rem;
		max-width: 12ch;
		text-wrap: balance;
		color: var(--on-slab);
	}
	:global(html[lang='hi']) .tagline {
		line-height: 1.25;
		letter-spacing: 0;
		font-size: clamp(2.1rem, 4.6vw, 4rem);
	}

	.search {
		display: grid;
		gap: 0.9rem;
	}
	/* The nameboard: two rows, a dashed rule between, the swap on the right. */
	.board {
		position: relative;
		padding: 0.35rem 3.8rem 0.35rem 0.9rem;
		border: 1.5px solid var(--slab-edge);
		border-radius: var(--radius);
		background: rgb(0 0 0 / 0.18);
	}
	.rule {
		height: 2px;
		margin-left: 3.6rem;
		background: repeating-linear-gradient(90deg, var(--line) 0 8px, transparent 8px 12px);
	}
	.swap {
		position: absolute;
		right: 0.55rem;
		top: 50%;
		translate: 0 -50%;
		width: 46px;
		height: 46px;
		display: grid;
		place-items: center;
		border-radius: 50%;
		border: 1.5px solid var(--aqua);
		color: var(--aqua);
		background: var(--slab-2);
		cursor: pointer;
		transition: transform 140ms var(--ease-out);
	}
	.swap:active {
		transform: scale(0.94);
	}
	.swap.spin svg {
		animation: whirl 0.5s var(--ease-out);
	}
	@keyframes whirl {
		from {
			rotate: 0deg;
			scale: 0.8;
		}
		to {
			rotate: -360deg;
			scale: 1;
		}
	}
	:global(html[data-motion='none']) .swap.spin svg {
		animation: none;
	}
	.problem {
		color: var(--signal);
		font-weight: 700;
		padding: 0.1rem 0.2rem;
	}
	.when {
		border: 0;
		padding: 0;
		margin: 0;
		display: flex;
		flex-wrap: wrap;
		gap: 0.5rem;
		align-items: center;
	}
	.chips {
		display: flex;
		gap: 0.5rem;
	}
	.chip {
		min-height: 44px;
		padding: 0 1rem;
		border-radius: 10px;
		border: 1.5px solid var(--slab-edge);
		background: var(--surface);
		cursor: pointer;
		font-weight: 600;
		transition: transform 140ms var(--ease-out);
	}
	.chip:active {
		transform: scale(0.97);
	}
	.chip[aria-pressed='true'] {
		border-color: var(--aqua);
		background: var(--aqua);
		color: #04202f;
		font-weight: 800;
	}
	.date {
		position: relative;
		flex: 1 1 10rem;
	}
	.date input {
		width: 100%;
		min-height: 44px;
		padding: 0 0.8rem;
		border: 1.5px solid var(--slab-edge);
		border-radius: 10px;
		background: var(--surface);
		color: transparent;
	}
	.date input::-webkit-datetime-edit {
		color: transparent;
	}
	.date-text {
		position: absolute;
		left: 0.9rem;
		top: 50%;
		translate: 0 -50%;
		pointer-events: none;
		font-weight: 700;
	}
	.date:focus-within input {
		color: var(--ink);
	}
	.date:focus-within input::-webkit-datetime-edit {
		color: var(--ink);
	}
	.date:focus-within .date-text {
		display: none;
	}
	.options {
		border: 1.5px solid var(--slab-edge);
		border-radius: var(--radius);
		padding: 0 0.9rem;
	}
	.options[open] {
		padding-bottom: 0.9rem;
	}
	summary {
		display: flex;
		flex-wrap: wrap;
		justify-content: space-between;
		gap: 0.2rem 0.75rem;
		min-height: 48px;
		align-items: center;
		cursor: pointer;
		font-weight: 700;
	}
	.summary-values {
		font-weight: 400;
		color: var(--ink-2);
		font-size: var(--step--1);
	}
	.row {
		border: 0;
		margin: 0.6rem 0 0;
		padding: 0;
	}
	legend,
	.label {
		font-weight: 600;
	}
	.hint {
		color: var(--ink-2);
		font-size: var(--step--1);
	}
	.segmented {
		display: grid;
		grid-template-columns: 1.6fr repeat(4, 1fr);
		margin-top: 0.4rem;
		border: 1.5px solid var(--slab-edge);
		border-radius: 10px;
		overflow: hidden;
	}
	.segmented label {
		position: relative;
	}
	.segmented input {
		position: absolute;
		opacity: 0;
		inset: 0;
		margin: 0;
	}
	.segmented span {
		display: grid;
		place-items: center;
		min-height: 44px;
		border-left: 1.5px solid var(--line);
		cursor: pointer;
		font-weight: 600;
	}
	.segmented label:first-child span {
		border-left: 0;
	}
	.segmented input:checked + span {
		background: var(--aqua);
		color: #04202f;
		font-weight: 800;
	}
	.segmented input:focus-visible + span {
		outline: 3px solid var(--focus);
		outline-offset: -3px;
	}
	.two {
		display: grid;
		grid-template-columns: 1fr 1fr;
		gap: 0.75rem;
	}
	.stack {
		display: grid;
		gap: 0.25rem;
		margin-top: 0.6rem;
	}
	select,
	input[type='time'] {
		min-height: 44px;
		padding: 0 0.6rem;
		border: 1.5px solid var(--slab-edge);
		border-radius: 8px;
		background: var(--slab-2);
	}
	.switch {
		display: flex;
		gap: 0.75rem;
		align-items: flex-start;
		margin-top: 0.9rem;
		cursor: pointer;
	}
	.switch input {
		appearance: none;
		flex: none;
		width: 46px;
		height: 28px;
		margin: 0;
		border-radius: 999px;
		background: #51677a;
		position: relative;
		cursor: pointer;
	}
	.switch input::after {
		content: '';
		position: absolute;
		top: 3px;
		left: 3px;
		width: 22px;
		height: 22px;
		border-radius: 50%;
		background: #fff;
		transition: translate 150ms var(--ease-out);
	}
	.switch input:checked {
		background: var(--aqua);
	}
	.switch input:checked::after {
		translate: 18px 0;
		background: #04202f;
	}
	.switch-text {
		display: grid;
	}
	.go {
		width: 100%;
		min-height: 58px;
		font-size: var(--step-1);
		font-weight: 800;
		border-radius: 12px;
	}

	.side {
		display: grid;
		gap: 1.25rem;
		align-content: end;
	}
	/* The depth key, as the results page will use it: fewer changes stay near
	 * the surface; each change goes one layer down. Wide screens only. */
	.depths {
		display: none;
		list-style: none;
		margin: 0;
		padding: 0;
	}
	.depths li {
		display: flex;
		align-items: baseline;
		gap: 1rem;
		padding: 0.35rem 1.2rem;
		color: var(--ink);
	}
	.depths .d0 {
		background: var(--d0);
		--ink: #0b2239;
	}
	.depths .d1 {
		background: var(--d1);
		--ink: #0b2239;
	}
	.depths .d2 {
		background: var(--d2);
		--ink: #fff;
	}
	.depths .d3 {
		background: var(--d3);
		--ink: #fff;
	}
	.depths .d4 {
		background: var(--d4);
		--ink: #fff;
	}
	.depths .n {
		font-size: 3.4rem;
		font-weight: 800;
		line-height: 1;
		width: 2.2rem;
	}
	.depths .w {
		font-weight: 700;
	}
	@media (min-width: 64rem) {
		.depths {
			display: block;
			justify-self: end;
			width: min(34rem, 100%);
			border-radius: var(--radius);
			overflow: hidden;
		}
	}
	.recent {
		padding: 1rem 1.1rem 0.4rem;
	}
	.recent-head {
		display: flex;
		justify-content: space-between;
		align-items: baseline;
	}
	.recent h2 {
		font-size: var(--step-1);
		font-weight: 800;
	}
	.link {
		border: 0;
		background: none;
		color: var(--coach);
		text-decoration: underline;
		min-height: 44px;
		cursor: pointer;
	}
	.recent ul {
		list-style: none;
		margin: 0.5rem 0 0;
		padding: 0;
		border-top: 1.5px solid var(--line);
	}
	.recent li button {
		width: 100%;
		display: flex;
		justify-content: space-between;
		gap: 1rem;
		align-items: center;
		min-height: 56px;
		padding: 0.4rem 0.2rem;
		border: 0;
		border-bottom: 1.5px solid var(--line);
		background: none;
		text-align: left;
		cursor: pointer;
		transition: transform 140ms var(--ease-out);
	}
	.recent li button:active {
		transform: scale(0.99);
	}
	.pair {
		font-weight: 700;
		font-size: var(--step-1);
	}
</style>
