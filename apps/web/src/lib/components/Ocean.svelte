<script lang="ts">
	/* The sea behind every page: sky, a waterline of three wave layers that
	 * drift at different speeds and part as you scroll (parallax), water that
	 * darkens with depth, WebGL caustics on capable phones, and the moon at
	 * night. Decorative only: hidden from assistive tech, never under text
	 * without a panel. */
	import { onMount } from 'svelte';
	import { sea } from '../sea.svelte';
	import type { Caustics } from '../caustics';

	let scroll = $state(0);
	let depth = $state(0);
	let canvas = $state<HTMLCanvasElement>();
	let caustics: Caustics | null = null;

	const TINT: Record<string, [number, number, number]> = {
		dawn: [1, 0.86, 0.9],
		noon: [0.85, 1, 1],
		dusk: [1, 0.85, 0.6],
		night: [0.55, 0.7, 1]
	};

	onMount(() => {
		let ticking = false;
		const onScroll = () => {
			if (ticking) return;
			ticking = true;
			requestAnimationFrame(() => {
				ticking = false;
				scroll = scrollY;
				const room = document.documentElement.scrollHeight - innerHeight;
				depth = room > 0 ? Math.min(1, scrollY / room) : 0;
			});
		};
		addEventListener('scroll', onScroll, { passive: true });
		addEventListener('resize', onScroll, { passive: true });
		onScroll();

		let stopped = false;
		if (sea.motion === 'full' && canvas) {
			const target = canvas;
			const load = () =>
				import('../caustics').then(({ startCaustics }) => {
					if (stopped) return;
					caustics = startCaustics(target);
					caustics?.setTint(TINT[sea.time], sea.time === 'night' ? 0.35 : 0.55);
				});
			// After the page is up and idle: never part of the first load.
			if ('requestIdleCallback' in window) requestIdleCallback(() => void load());
			else setTimeout(() => void load(), 1200);
		}
		return () => {
			stopped = true;
			removeEventListener('scroll', onScroll);
			removeEventListener('resize', onScroll);
			caustics?.destroy();
		};
	});

	$effect(() => {
		caustics?.setTint(TINT[sea.time], sea.time === 'night' ? 0.35 : 0.55);
	});
	$effect(() => {
		caustics?.pause(sea.hidden || sea.motion !== 'full');
	});

	const parallax = $derived(sea.motion === 'full');
	const shift = (k: number) => (parallax ? `translate3d(0, ${-scroll * k}px, 0)` : 'none');
	const wave = (amp: number, seed: number) => {
		// One 1440-wide tile of a smooth wave; drawn twice for a seamless loop.
		let d = `M0 ${40 + amp * Math.sin(seed)}`;
		for (let x = 0; x <= 1440; x += 60) {
			const y = 40 + amp * Math.sin((x / 1440) * Math.PI * 4 + seed);
			d += ` L${x} ${y.toFixed(1)}`;
		}
		return `${d} L1440 120 L0 120 Z`;
	};
	const layers = [
		{ k: 0.12, amp: 12, seed: 0.4, cls: 'back' },
		{ k: 0.24, amp: 15, seed: 2.1, cls: 'mid' },
		{ k: 0.38, amp: 10, seed: 4.2, cls: 'front' }
	];
</script>

<div class="ocean" aria-hidden="true">
	<div class="sky">
		{#if sea.time === 'night'}
			<span class="moon"></span>
			<span class="stars"></span>
		{:else}
			<span class="sun"></span>
		{/if}
	</div>
	<div class="water" style:transform={shift(0.24)}>
		{#if sea.time === 'night'}<span class="moonpath"></span>{/if}
		<canvas bind:this={canvas} class="caustics"></canvas>
	</div>
	{#each layers as l (l.cls)}
		<div class="waves {l.cls}" style:transform={shift(l.k)}>
			<svg viewBox="0 0 1440 120" preserveAspectRatio="none">
				<path d={wave(l.amp, l.seed)} />
			</svg>
			<svg viewBox="0 0 1440 120" preserveAspectRatio="none">
				<path d={wave(l.amp, l.seed)} />
			</svg>
		</div>
	{/each}
	<div class="deep" style:opacity={0.15 + depth * 0.6}></div>
</div>

<style>
	.ocean {
		position: fixed;
		inset: 0;
		z-index: -1;
		overflow: hidden;
		pointer-events: none;
		background: var(--water-3);
	}
	.sky {
		position: absolute;
		inset: 0 0 auto;
		height: var(--waterline);
		background: linear-gradient(180deg, var(--sky-1), var(--sky-2));
	}
	.sun {
		position: absolute;
		right: 12%;
		top: 18%;
		width: 9rem;
		height: 9rem;
		border-radius: 50%;
		background: radial-gradient(circle, var(--sun) 0 22%, transparent 70%);
		opacity: 0.85;
	}
	.moon {
		position: absolute;
		right: 9%;
		top: 46%;
		width: 3.2rem;
		height: 3.2rem;
		border-radius: 50%;
		background: #f4f1de;
		box-shadow:
			0 0 30px 8px rgb(244 241 222 / 0.35),
			inset -10px -4px 0 rgb(200 200 190 / 0.5);
	}
	.stars {
		position: absolute;
		inset: 0;
		background:
			radial-gradient(1.5px 1.5px at 12% 22%, #fff 50%, transparent),
			radial-gradient(1px 1px at 30% 12%, #fff 50%, transparent),
			radial-gradient(1.5px 1.5px at 48% 30%, #fff 50%, transparent),
			radial-gradient(1px 1px at 64% 8%, #fff 50%, transparent),
			radial-gradient(1px 1px at 80% 40%, #fff 50%, transparent),
			radial-gradient(1.5px 1.5px at 92% 18%, #fff 50%, transparent),
			radial-gradient(1px 1px at 6% 44%, #fff 50%, transparent);
		opacity: 0.8;
	}
	.water {
		position: absolute;
		inset: calc(var(--waterline) - 2rem) 0 -40vh;
		background: linear-gradient(
			180deg,
			var(--water-1) 0,
			var(--water-2) 45vh,
			var(--water-3) 110vh
		);
		will-change: transform;
	}
	/* Moonlight on the water: broken glints that shimmer. */
	.moonpath {
		position: absolute;
		right: calc(9% - 1.2rem);
		top: 2.2rem;
		width: 5.6rem;
		height: 45vh;
		background:
			radial-gradient(ellipse 40% 3px at 50% 4%, rgb(244 241 222 / 0.7), transparent),
			radial-gradient(ellipse 30% 2px at 40% 11%, rgb(244 241 222 / 0.6), transparent),
			radial-gradient(ellipse 45% 2.5px at 58% 18%, rgb(244 241 222 / 0.55), transparent),
			radial-gradient(ellipse 25% 2px at 46% 26%, rgb(244 241 222 / 0.5), transparent),
			radial-gradient(ellipse 50% 2px at 54% 35%, rgb(244 241 222 / 0.4), transparent),
			radial-gradient(ellipse 30% 2px at 44% 46%, rgb(244 241 222 / 0.35), transparent),
			radial-gradient(ellipse 40% 2px at 56% 58%, rgb(244 241 222 / 0.25), transparent),
			radial-gradient(ellipse 22% 2px at 48% 72%, rgb(244 241 222 / 0.2), transparent);
		animation: glint 3.5s ease-in-out infinite alternate;
	}
	@keyframes glint {
		to {
			opacity: 0.55;
			translate: 4px 0;
		}
	}
	.caustics {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
		mix-blend-mode: screen;
		opacity: 0.6;
	}
	.waves {
		position: absolute;
		top: calc(var(--waterline) - 3.2rem);
		left: 0;
		width: 200%;
		height: 4.5rem;
		display: flex;
		will-change: transform;
	}
	.waves svg {
		width: 50%;
		height: 100%;
		flex: none;
	}
	.waves.back path {
		fill: var(--wave-1);
	}
	.waves.mid {
		top: calc(var(--waterline) - 2.6rem);
	}
	.waves.mid path {
		fill: var(--wave-2);
	}
	.waves.front {
		top: calc(var(--waterline) - 2rem);
	}
	.waves.front path {
		fill: var(--water-1);
		stroke: rgb(255 255 255 / 0.55);
		stroke-width: 2.5;
		vector-effect: non-scaling-stroke;
	}
	.waves > svg {
		animation: drift linear infinite;
	}
	.waves.back > svg {
		animation-duration: 38s;
	}
	.waves.mid > svg {
		animation-duration: 26s;
		animation-direction: reverse;
	}
	.waves.front > svg {
		animation-duration: 17s;
	}
	@keyframes drift {
		to {
			translate: -100% 0;
		}
	}
	.deep {
		position: absolute;
		inset: 0;
		background: linear-gradient(180deg, transparent 0, var(--abyss) 85%);
		transition: opacity 0.2s linear;
	}
	:global(html[data-motion='lite']) .waves.back > svg,
	:global(html[data-motion='lite']) .waves.mid > svg {
		animation: none;
	}
	:global(html[data-motion='none']) .waves > svg,
	:global(html[data-motion='none']) .moonpath {
		animation: none;
	}
</style>
