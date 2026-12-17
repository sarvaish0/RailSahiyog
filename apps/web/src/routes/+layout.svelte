<script lang="ts">
	import '@fontsource/mukta/latin-400.css';
	import '@fontsource/mukta/latin-700.css';
	import '@fontsource/mukta/devanagari-400.css';
	import '@fontsource/mukta/devanagari-700.css';
	import '../app.css';
	import favicon from '#lib/assets/favicon.svg';
	import { resolve } from '$app/paths';
	import { APP_NAME } from '#lib/app-info.js';
	import Ocean from '#lib/components/Ocean.svelte';
	import { i18n, setLocale, t } from '#lib/i18n.svelte.js';
	import { prefs } from '#lib/prefs.svelte.js';
	import { sea, setSound } from '#lib/sea.svelte.js';
	import type { LayoutProps } from './$types';

	let { children }: LayoutProps = $props();

	$effect(() => {
		const html = document.documentElement;
		html.lang = i18n.locale;
		html.dataset.sea = sea.time;
		html.dataset.motion = sea.motion;
		html.dataset.hidden = String(sea.hidden);
	});
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<Ocean />

<a class="skip" href="#main">{t('skipToContent')}</a>

<header class="top">
	<a class="brand" href={resolve('/')}>
		<svg aria-hidden="true" viewBox="0 0 32 32" width="28" height="28">
			<path
				d="M4 20c3 0 3-2 6-2s3 2 6 2 3-2 6-2 3 2 6 2"
				fill="none"
				stroke="currentColor"
				stroke-width="2.4"
				stroke-linecap="round"
			/>
			<path d="M9 15h14l-2.5 3h-9z" fill="currentColor" />
			<path d="M16 5v9M16 6l6 6h-6" fill="none" stroke="currentColor" stroke-width="2" />
		</svg>
		{APP_NAME}
	</a>
	{#if !prefs.online}
		<span class="badge cross" role="status">{t('offlineBanner')}</span>
	{/if}
	<button
		type="button"
		class="sound"
		aria-pressed={sea.sound}
		onclick={() => setSound(!sea.sound)}
		title={t('sound')}
	>
		<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
			<path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor" />
			{#if sea.sound}
				<path
					d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12"
					fill="none"
					stroke="currentColor"
					stroke-width="2"
					stroke-linecap="round"
				/>
			{:else}
				<path d="m16 9 5 6m0-6-5 6" stroke="currentColor" stroke-width="2" stroke-linecap="round" />
			{/if}
		</svg>
		<span class="visually-hidden">{t('sound')}</span>
	</button>
	<div class="lang" role="group" aria-label={t('language')}>
		<button
			type="button"
			lang="en"
			aria-pressed={i18n.locale === 'en'}
			onclick={() => setLocale('en')}
		>
			English
		</button>
		<button
			type="button"
			lang="hi"
			aria-pressed={i18n.locale === 'hi'}
			onclick={() => setLocale('hi')}
		>
			हिन्दी
		</button>
	</div>
</header>

<main id="main" tabindex="-1">
	{@render children()}
</main>

<footer class="seabed">
	<svg class="dunes" viewBox="0 0 1440 140" preserveAspectRatio="none" aria-hidden="true">
		<path
			d="M0 70 C 180 20 330 110 520 70 S 860 20 1040 64 S 1320 110 1440 60 L1440 140 L0 140Z"
			fill="var(--sand-2)"
		/>
		<path
			d="M0 96 C 220 60 420 130 640 96 S 1040 60 1240 98 S 1400 120 1440 100 L1440 140 L0 140Z"
			fill="var(--sand-1)"
		/>
	</svg>
	<div class="weeds" aria-hidden="true">
		{#each [6, 19, 74, 90] as x, i (x)}
			<svg class="weed" style:left="{x}%" style:animation-delay="{-i * 1.3}s" viewBox="0 0 40 80">
				<path d="M20 80 C 8 62 30 52 18 34 S 26 12 20 2" />
				<path d="M20 80 C 30 66 12 56 26 40 S 18 22 28 12" />
				<path d="M20 80 C 14 70 4 64 10 50" />
			</svg>
		{/each}
	</div>
	<p>{t('attribution')}</p>
</footer>

<style>
	.skip {
		position: absolute;
		left: 0.5rem;
		top: -3rem;
		padding: 0.5rem 0.8rem;
		background: #fff;
		z-index: 10;
	}
	.skip:focus {
		top: 0.5rem;
	}
	.top {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		max-width: 42rem;
		margin: 0 auto;
		padding: 0.6rem var(--space);
		color: var(--on-sky);
	}
	.brand {
		display: inline-flex;
		align-items: center;
		gap: 0.45rem;
		font-weight: 700;
		font-size: var(--step-1);
		color: var(--ink);
		text-decoration: none;
		letter-spacing: -0.01em;
		margin-right: auto;
		/* On a pill, like the other header controls, so it reads on any sky. */
		min-height: 44px;
		padding: 0 0.9rem 0 0.7rem;
		border-radius: 999px;
		background: var(--panel);
		box-shadow: 0 6px 18px -8px rgb(2 26 44 / 0.45);
	}
	.sound,
	.lang {
		background: var(--panel);
		border: 1px solid var(--panel-edge);
		color: var(--ink);
		box-shadow: 0 6px 16px -8px rgb(2 26 44 / 0.5);
	}
	.sound {
		display: grid;
		place-items: center;
		width: 44px;
		height: 44px;
		border-radius: 50%;
		cursor: pointer;
	}
	.sound[aria-pressed='true'] {
		background: var(--ink);
		color: #fff;
	}
	.lang {
		display: inline-flex;
		border-radius: 999px;
		padding: 3px;
	}
	.lang button {
		min-height: 38px;
		min-width: 44px;
		padding: 0 0.7rem;
		border: 0;
		border-radius: 999px;
		background: none;
		cursor: pointer;
		font-size: var(--step--1);
	}
	.lang button[aria-pressed='true'] {
		background: var(--ink);
		color: #fff;
		font-weight: 700;
	}
	main {
		max-width: 42rem;
		margin: 0 auto;
		padding: 0 var(--space) 3rem;
		width: 100%;
		flex: 1;
	}
	main:focus {
		outline: none;
	}
	/* The seabed: sand dunes and swaying weed; the credit line sits on sand. */
	.seabed {
		position: relative;
		margin-top: 2rem;
		padding: 4.5rem var(--space) 2.5rem;
		flex: none;
		background: linear-gradient(180deg, transparent 0 4.4rem, var(--sand-1) 4.4rem);
		color: var(--wood-ink);
		font-size: var(--step--1);
		overflow: hidden;
	}
	.dunes {
		position: absolute;
		left: 0;
		top: 0;
		width: 100%;
		height: 4.6rem;
	}
	.seabed p {
		position: relative;
		max-width: 40rem;
		margin: 0 auto;
	}
	.weeds {
		position: absolute;
		inset: 0 0 auto;
		height: 4.6rem;
	}
	.weed {
		position: absolute;
		bottom: 1.4rem;
		width: 2.6rem;
		height: 4.6rem;
		transform-origin: bottom center;
		animation: sway 5s ease-in-out infinite alternate;
	}
	.weed path {
		fill: none;
		stroke: #2f7d52;
		stroke-width: 4;
		stroke-linecap: round;
	}
	.weed path:nth-child(2) {
		stroke: #22603e;
	}
	@keyframes sway {
		from {
			rotate: -7deg;
		}
		to {
			rotate: 7deg;
		}
	}
	:global(html[data-motion='none']) .weed {
		animation: none;
	}
</style>
