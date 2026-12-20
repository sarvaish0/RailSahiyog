<script lang="ts">
	import '@fontsource/mukta/latin-400.css';
	import '@fontsource/mukta/latin-700.css';
	import '@fontsource/mukta/devanagari-400.css';
	import '@fontsource/mukta/devanagari-700.css';
	import '@fontsource/mukta/latin-800.css';
	import '@fontsource/mukta/devanagari-800.css';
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
	<a class="brand slab" href={resolve('/')}>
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
		class="sound slab"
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
	<div class="lang slab" role="group" aria-label={t('language')}>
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
	<p>{t('attribution')}</p>
</footer>

<style>
	.skip {
		position: absolute;
		left: 0.5rem;
		top: -3rem;
		padding: 0.5rem 0.8rem;
		background: var(--board);
		color: var(--board-ink);
		font-weight: 700;
		z-index: 10;
	}
	.skip:focus {
		top: 0.5rem;
	}
	.top {
		display: flex;
		align-items: center;
		gap: 0.6rem;
		padding: 0.75rem var(--gutter);
		color: var(--on-sky);
	}
	.brand {
		display: inline-flex;
		align-items: center;
		gap: 0.5rem;
		font-weight: 800;
		font-size: var(--step-1);
		color: var(--on-slab);
		text-decoration: none;
		letter-spacing: -0.015em;
		margin-right: auto;
		min-height: 44px;
		padding: 0 1rem 0 0.75rem;
		border-radius: 10px;
		background: var(--slab);
		border: 1px solid var(--slab-edge);
	}
	.brand svg {
		color: var(--board);
	}
	.sound,
	.lang {
		background: var(--slab);
		border: 1px solid var(--slab-edge);
		color: var(--on-slab);
	}
	.sound {
		display: grid;
		place-items: center;
		width: 44px;
		height: 44px;
		border-radius: 10px;
		cursor: pointer;
		transition: transform 140ms var(--ease-out);
	}
	.sound:active {
		transform: scale(0.95);
	}
	.sound[aria-pressed='true'] {
		background: var(--board);
		color: var(--board-ink);
	}
	.lang {
		display: inline-flex;
		border-radius: 10px;
		padding: 3px;
	}
	.lang button {
		min-height: 38px;
		min-width: 44px;
		padding: 0 0.8rem;
		border: 0;
		border-radius: 7px;
		background: none;
		cursor: pointer;
		font-size: var(--step--1);
	}
	.lang button[aria-pressed='true'] {
		background: var(--board);
		color: var(--board-ink);
		font-weight: 700;
	}
	main {
		padding: 0 var(--gutter) 3rem;
		width: 100%;
		flex: 1;
	}
	main:focus {
		outline: none;
	}
	.seabed {
		flex: none;
		padding: 2.2rem var(--gutter) 1.6rem;
		color: var(--on-slab-2);
		font-size: var(--step--1);
		background: linear-gradient(180deg, transparent, rgb(0 0 0 / 0.45));
	}
	.seabed p {
		max-width: 46rem;
	}
</style>
