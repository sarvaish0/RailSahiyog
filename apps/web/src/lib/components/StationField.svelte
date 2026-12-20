<script lang="ts">
	/* Combobox with list autocomplete (WAI-ARIA APG pattern). The value is what
	 * the API takes: a station code or a city name. Free text is kept too, so
	 * the field works before the station list has loaded. */
	import { findPlaces, placeFor, type PlaceIndex, type PlaceOption } from '../places';
	import { stations } from '../stations.svelte';
	import { t } from '../i18n.svelte';
	import { sea } from '../sea.svelte';
	import { fly } from 'svelte/transition';

	let {
		id,
		label,
		value = $bindable(''),
		invalid = false,
		describedby = undefined
	}: {
		id: string;
		label: string;
		value: string;
		invalid?: boolean;
		describedby?: string;
	} = $props();

	function display(v: string): string {
		const o = placeFor(stations.index, v);
		if (!o) return v;
		return o.kind === 'station' ? `${o.label} (${o.value})` : o.label;
	}

	const emptyIndex: PlaceIndex = {
		options: [],
		byValue: new Map(),
		keys: [],
		coords: new Map(),
		names: new Map()
	};

	let text = $state('');
	let open = $state(false);
	let active = $state(-1);
	let typed = $state(false);

	// Show the chosen place's name when the value changes from outside
	// (swap, recent search) or once the station list arrives.
	$effect(() => {
		const v = value;
		void stations.index;
		if (!typed) text = display(v);
	});

	const options = $derived(open && typed ? findPlaces(stations.index ?? emptyIndex, text) : []);
	const listId = $derived(`${id}-list`);

	function choose(o: PlaceOption) {
		value = o.value;
		typed = false;
		text = display(o.value);
		open = false;
		active = -1;
	}

	function oninput() {
		typed = true;
		open = true;
		active = -1;
		value = text.trim();
	}

	function onkeydown(e: KeyboardEvent) {
		if (e.key === 'ArrowDown') {
			e.preventDefault();
			open = true;
			active = options.length ? (active + 1) % options.length : -1;
		} else if (e.key === 'ArrowUp') {
			e.preventDefault();
			active = options.length ? (active - 1 + options.length) % options.length : -1;
		} else if (e.key === 'Enter' && open && active >= 0 && options[active]) {
			e.preventDefault();
			choose(options[active]);
		} else if (e.key === 'Escape') {
			if (open) {
				e.preventDefault();
				open = false;
				active = -1;
			} else {
				text = '';
				value = '';
			}
		}
	}

	function onblur() {
		// Let a click on an option land first.
		setTimeout(() => {
			open = false;
			if (typed && options[0] && text.trim().length >= 2) {
				const exact = placeFor(stations.index, text.trim());
				if (exact) choose(exact);
			}
			typed = false;
		}, 120);
	}

	const status = $derived(
		stations.status === 'loading'
			? t('stationsLoading')
			: stations.status === 'failed'
				? t('stationsOffline')
				: ''
	);
</script>

<div class="field">
	<label for={id}>{label}</label>
	<input
		{id}
		type="text"
		role="combobox"
		autocomplete="off"
		autocapitalize="words"
		spellcheck="false"
		placeholder={t('stationPlaceholder')}
		aria-autocomplete="list"
		aria-expanded={options.length > 0}
		aria-controls={listId}
		aria-activedescendant={active >= 0 ? `${listId}-${active}` : undefined}
		aria-invalid={invalid || undefined}
		aria-describedby={describedby}
		bind:value={text}
		{oninput}
		{onkeydown}
		{onblur}
		onfocus={(e) => e.currentTarget.select()}
	/>
	<ul id={listId} role="listbox" aria-label={label} hidden={options.length === 0}>
		{#each options as o, i (o.kind + o.value)}
			<li
				id={`${listId}-${i}`}
				role="option"
				aria-selected={i === active}
				in:fly={{ y: 16, duration: sea.motion === 'none' ? 0 : 280, delay: Math.min(i, 6) * 35 }}
				onpointerdown={(e) => {
					e.preventDefault();
					choose(o);
				}}
			>
				{#if o.kind === 'city'}
					<span class="name">{t('allStationsIn', { city: o.label })}</span>
					<span class="meta">{t('cityStations', { n: o.codes.length })}</span>
				{:else}
					<span class="name">{o.label}</span>
					<span class="code">{o.value}</span>
				{/if}
			</li>
		{/each}
	</ul>
	{#if typed && open && text.trim().length >= 2 && options.length === 0 && stations.status === 'ready'}
		<p class="hint" role="status">{t('noStationMatch', { q: text.trim() })}</p>
	{:else if typed && status}
		<p class="hint" role="status">{status}</p>
	{/if}
</div>

<style>
	.field {
		position: relative;
		display: grid;
		grid-template-columns: 3.6rem 1fr;
		align-items: center;
	}
	label {
		font-size: var(--step--1);
		font-weight: 700;
	}
	input {
		width: 100%;
		min-height: 48px;
		padding: 0.25rem 0.1rem;
		border: 0;
		border-bottom: 2px solid transparent;
		background: transparent;
		font-size: clamp(1.05rem, 4.4vw, var(--step-2));
		font-weight: 800;
		letter-spacing: 0;
		text-overflow: ellipsis;
	}
	input::placeholder {
		color: var(--ink-2);
		font-weight: 400;
	}
	input:focus-visible {
		outline: none;
		border-bottom-color: var(--board);
	}
	input[aria-invalid='true'] {
		border-bottom-color: var(--signal);
	}
	ul {
		position: absolute;
		z-index: 5;
		top: 100%;
		left: -0.9rem;
		right: -0.9rem;
		margin: 0.35rem 0 0;
		padding: 0.3rem 0;
		list-style: none;
		background: var(--slab-2);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
		box-shadow: 0 18px 30px rgb(0 0 0 / 0.5);
		max-height: 18rem;
		overflow-y: auto;
		background-image:
			radial-gradient(circle at 92% 110%, rgb(63 194 207 / 0.25) 0 5px, transparent 6px),
			radial-gradient(circle at 84% 120%, rgb(63 194 207 / 0.2) 0 3px, transparent 4px),
			radial-gradient(circle at 96% 130%, rgb(63 194 207 / 0.2) 0 4px, transparent 5px);
		background-repeat: no-repeat;
	}
	:global(html[data-motion='full']) ul {
		animation: bubbles 2.4s ease-out;
	}
	@keyframes bubbles {
		from {
			background-position: 0 0;
		}
		to {
			background-position: 0 -26rem;
		}
	}
	li {
		display: flex;
		justify-content: space-between;
		gap: 0.75rem;
		min-height: 44px;
		align-items: center;
		padding: 0.35rem 0.9rem;
		cursor: pointer;
	}
	li[aria-selected='true'],
	li:hover {
		background: rgb(127 227 238 / 0.18);
	}
	.name {
		font-weight: 600;
	}
	.code,
	.meta {
		color: var(--ink-2);
		font-size: var(--step--1);
	}
	.code {
		font-weight: 700;
		letter-spacing: 0.04em;
	}
	.hint {
		position: absolute;
		z-index: 5;
		top: 100%;
		left: -0.9rem;
		right: -0.9rem;
		margin-top: 0.35rem;
		padding: 0.7rem 0.9rem;
		background: var(--slab-2);
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
		box-shadow: 0 10px 24px rgb(27 35 51 / 0.18);
		font-size: var(--step--1);
	}
</style>
