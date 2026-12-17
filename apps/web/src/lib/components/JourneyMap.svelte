<script lang="ts">
	/* Route map, loaded only when it scrolls into view so Leaflet stays out
	 * of the first load. Lines are straight between stations: the timetable
	 * facts we keep have no track shapes (DECISIONS.md R2-Q2). */
	import { onMount } from 'svelte';
	import { t } from '../i18n.svelte';
	import { stations } from '../stations.svelte';
	import type { Journey } from '../types';

	let { journey }: { journey: Journey } = $props();
	let box: HTMLDivElement;
	let state = $state<'waiting' | 'loading' | 'ready' | 'offline'>('waiting');

	onMount(() => {
		let map: import('leaflet').Map | undefined;
		let stopped = false;
		const observer = new IntersectionObserver(
			(entries) => {
				if (entries.some((e) => e.isIntersecting)) {
					observer.disconnect();
					void draw();
				}
			},
			{ rootMargin: '200px' }
		);
		observer.observe(box);

		async function draw() {
			if (!navigator.onLine) {
				state = 'offline';
				return;
			}
			state = 'loading';
			const [{ default: L }] = await Promise.all([
				import('leaflet'),
				import('leaflet/dist/leaflet.css')
			]);
			if (stopped) return;
			const at = (code: string) => stations.index?.coords.get(code);
			map = L.map(box, { scrollWheelZoom: false, attributionControl: true });
			L.tileLayer(__MAP_TILES__, { attribution: __MAP_ATTRIBUTION__, maxZoom: 12 }).addTo(map);
			const points: [number, number][] = [];
			const css = getComputedStyle(document.documentElement);
			const coach = css.getPropertyValue('--coach').trim() || '#1f4e8c';
			const signal = css.getPropertyValue('--signal').trim() || '#b3261e';
			const ink = css.getPropertyValue('--ink').trim() || '#1b2333';
			const board = css.getPropertyValue('--board').trim() || '#ffd23f';
			for (const leg of journey.legs) {
				const a = at(leg.board.code);
				const b = at(leg.alight.code);
				if (!a || !b) continue;
				L.polyline([a, b], { color: coach, weight: 5, opacity: 0.9 })
					.bindTooltip(`${leg.train} ${leg.train_name}`)
					.addTo(map);
				points.push(a, b);
			}
			for (const c of journey.change_points) {
				const a = at(c.recommended.alight_at.code);
				const b = at(c.recommended.board_at.code);
				if (a && b && c.recommended.cross_station) {
					L.polyline([a, b], { color: signal, weight: 3, dashArray: '4 6' }).addTo(map);
				}
			}
			const codes = [journey.legs[0].board.code, ...journey.legs.map((l) => l.alight.code)];
			codes.forEach((code, i) => {
				const p = at(code);
				if (!p) return;
				const end = i === 0 || i === codes.length - 1;
				L.circleMarker(p, {
					radius: end ? 7 : 6,
					color: ink,
					weight: 3,
					fillColor: end ? ink : board,
					fillOpacity: 1
				})
					.bindTooltip(stations.index?.names.get(code) ?? code)
					.addTo(map!);
			});
			if (points.length) map.fitBounds(L.latLngBounds(points), { padding: [24, 24] });
			else map.setView([22.5, 79], 4);
			state = 'ready';
		}

		return () => {
			stopped = true;
			observer.disconnect();
			map?.remove();
		};
	});
</script>

<section class="map-section" aria-labelledby="map-title">
	<h2 id="map-title">{t('map')}</h2>
	<p class="note">{t('mapNote')}</p>
	<div class="map" bind:this={box}>
		{#if state === 'loading'}<p class="msg">{t('mapLoading')}</p>{/if}
		{#if state === 'offline'}<p class="msg">{t('mapOffline')}</p>{/if}
	</div>
</section>

<style>
	.map-section {
		margin-top: 1.5rem;
	}
	h2 {
		font-size: var(--step-1);
	}
	.note {
		color: var(--ink-2);
		font-size: var(--step--1);
	}
	.map {
		position: relative;
		height: 18rem;
		margin-top: 0.5rem;
		border: 1.5px solid var(--line);
		border-radius: var(--radius);
		background: var(--coach-wash);
		overflow: hidden;
		z-index: 0;
	}
	.msg {
		position: absolute;
		inset: 0;
		display: grid;
		place-items: center;
		color: var(--ink-2);
	}
</style>
