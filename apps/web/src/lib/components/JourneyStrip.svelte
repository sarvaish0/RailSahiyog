<script lang="ts">
	/* The journey as a current, drawn to scale: each train is a boat on a
	 * flowing wave line, each change a marker (buoy, harbour for a long wait,
	 * ferry to another station, storm crest for a tight change). Purely
	 * visual: the card says the same in words. */
	import { changeMarker, stripParts, stripWeight, visibleLabels } from '../journey';
	import type { Journey } from '../types';
	import SeaIcon from './SeaIcon.svelte';

	let { journey }: { journey: Journey } = $props();
	const parts = $derived(stripParts(journey));
	const labels = $derived(visibleLabels(parts));
	const total = $derived(parts.reduce((n, p) => n + stripWeight(p), 0));
	const markers = $derived(journey.change_points.map((c) => changeMarker(c.recommended)));
	const markerAt = (i: number) => markers[(i - 1) / 2];
	// One wave tile; drawn wide and slid along for the flow.
	const tile = 'M0 8 Q 10 2 20 8 T 40 8 T 60 8 T 80 8 T 100 8 T 120 8 T 140 8 T 160 8';
</script>

<div class="current" aria-hidden="true">
	<div class="lane">
		<span class="pier"></span>
		{#each parts as p, i (i)}
			<span class="part {p.kind}" style:flex-grow={stripWeight(p)}>
				{#if p.kind === 'leg'}
					<svg class="flow" viewBox="0 0 80 16" preserveAspectRatio="none">
						<path d={tile} />
					</svg>
					<span class="boat" style:animation-delay="{-i * 0.7}s">
						<SeaIcon name="boat" size={20} />
						{#if stripWeight(p) / total >= 0.2}<span class="num">{p.train}</span>{/if}
					</span>
				{:else}
					<span class="calm-water"></span>
					<span class="marker {markerAt(i)}"><SeaIcon name={markerAt(i)} size={26} /></span>
				{/if}
			</span>
		{/each}
		<span class="pier"></span>
	</div>
	<div class="codes">
		<span>{journey.legs[0].board.code}</span>
		{#each parts as p, i (i)}
			<span class="slot" style:flex-grow={stripWeight(p)}>
				{#if labels[i]}<b class:tight={p.tight}>{p.code}</b>{/if}
			</span>
		{/each}
		<span>{journey.legs[journey.legs.length - 1].alight.code}</span>
	</div>
</div>

<style>
	.current {
		margin: 0.55rem 0 0.3rem;
	}
	.lane,
	.codes {
		display: flex;
		align-items: center;
	}
	.lane {
		height: 34px;
	}
	.part {
		position: relative;
		flex-basis: 0;
		min-width: 0;
		height: 100%;
		display: flex;
		align-items: center;
		justify-content: center;
	}
	/* A leg: the current flows left to right under its boat. */
	.flow {
		position: absolute;
		left: 0;
		top: 50%;
		width: 200%;
		height: 12px;
		translate: 0 -10%;
		overflow: visible;
	}
	.flow path {
		fill: none;
		stroke: var(--coach);
		stroke-width: 3.2;
		stroke-linecap: round;
		vector-effect: non-scaling-stroke;
	}
	.leg {
		overflow: hidden;
		border-radius: 6px;
		background: linear-gradient(180deg, transparent 55%, rgb(11 110 153 / 0.12) 55%);
	}
	:global(html[data-motion='full']) .flow,
	:global(html[data-motion='lite']) .flow {
		animation: flow 2.8s linear infinite;
	}
	@keyframes flow {
		from {
			translate: -50% -10%;
		}
		to {
			translate: 0 -10%;
		}
	}
	.boat {
		position: relative;
		display: inline-flex;
		align-items: center;
		gap: 0.2rem;
		color: var(--ink);
		translate: 0 -7px;
	}
	:global(html[data-motion='full']) .boat {
		animation: bob 2.6s ease-in-out infinite;
	}
	@keyframes bob {
		50% {
			translate: 0 -10px;
			rotate: -4deg;
		}
	}
	.num {
		font-size: 0.72rem;
		font-weight: 700;
		letter-spacing: 0.03em;
		background: var(--surface);
		padding: 0 0.25rem;
		border-radius: 4px;
	}
	.calm-water {
		position: absolute;
		left: 0;
		right: 0;
		top: 60%;
		height: 2px;
		background: repeating-linear-gradient(90deg, var(--ink-2) 0 4px, transparent 4px 8px);
	}
	.marker {
		position: relative;
		display: grid;
		place-items: center;
		width: 30px;
		height: 30px;
		border-radius: 50%;
		background: var(--surface);
		box-shadow: 0 0 0 2px var(--line);
	}
	.marker.storm {
		box-shadow: 0 0 0 2px var(--signal);
	}
	:global(html[data-motion='full']) .marker.storm :global(svg) {
		animation: toss 1.4s ease-in-out infinite;
	}
	@keyframes toss {
		25% {
			rotate: -8deg;
		}
		75% {
			rotate: 8deg;
		}
	}
	.pier {
		flex: none;
		width: 6px;
		height: 20px;
		border-radius: 2px;
		background: #7a5426;
		margin: 0 3px;
	}
	.codes {
		margin-top: 0.1rem;
		font-size: 0.75rem;
		font-weight: 700;
		color: var(--ink-2);
		letter-spacing: 0.03em;
	}
	.slot {
		flex-basis: 0;
		min-width: 0;
		text-align: center;
		white-space: nowrap;
	}
	.slot b.tight {
		color: var(--signal);
	}
</style>
