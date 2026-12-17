<script lang="ts">
	import { APP_NAME, APP_TAGLINE } from '#lib/app-info.js';
</script>

<svelte:head>
	<title>{APP_NAME}</title>
	<meta name="description" content={APP_TAGLINE} />
</svelte:head>

<main>
	<h1>{APP_NAME}</h1>
	<p>{APP_TAGLINE}. Search is coming in stage 1.</p>
</main>
