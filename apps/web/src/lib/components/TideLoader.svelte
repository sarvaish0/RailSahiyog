<script lang="ts">
	/* While searching: the tide rises from the bottom of the screen and a
	 * paper boat sails along the progress path. The words are announced. */
	import { t } from '../i18n.svelte';
	import SeaIcon from './SeaIcon.svelte';
</script>

<div class="tide" role="status">
	<div class="water" aria-hidden="true">
		<svg viewBox="0 0 1440 60" preserveAspectRatio="none">
			<path d="M0 30 Q 180 0 360 30 T 720 30 T 1080 30 T 1440 30 V60 H0Z" />
		</svg>
	</div>
	<div class="voyage" aria-hidden="true">
		<svg class="path" viewBox="0 0 300 40" preserveAspectRatio="none">
			<path d="M4 28 C 60 6 100 36 150 20 S 240 6 296 22" />
		</svg>
		<span class="boat"><SeaIcon name="paperboat" size={34} /></span>
	</div>
	<p class="label">{t('findingRoutes')}</p>
</div>

<style>
	.tide {
		position: fixed;
		inset: 0;
		z-index: 20;
		display: grid;
		place-items: center;
		align-content: center;
		gap: 0.6rem;
		pointer-events: none;
	}
	.water {
		position: absolute;
		inset: auto 0 0;
		height: 0;
		background: linear-gradient(180deg, rgb(63 194 207 / 0.75), rgb(6 69 107 / 0.92));
		animation: rise 2.4s cubic-bezier(0.3, 0.6, 0.3, 1) forwards;
	}
	.water svg {
		position: absolute;
		bottom: 100%;
		left: 0;
		width: 200%;
		height: 26px;
		animation: slosh 3s linear infinite;
	}
	.water path {
		fill: rgb(63 194 207 / 0.75);
	}
	@keyframes rise {
		to {
			height: 62vh;
		}
	}
	@keyframes slosh {
		to {
			translate: -50% 0;
		}
	}
	.voyage {
		position: relative;
		width: min(18rem, 80vw);
		height: 3rem;
	}
	.path {
		position: absolute;
		inset: 0;
		width: 100%;
		height: 100%;
	}
	.path path {
		fill: none;
		stroke: #fff;
		stroke-width: 2.5;
		stroke-dasharray: 2 7;
		stroke-linecap: round;
	}
	.boat {
		position: absolute;
		top: 0;
		left: 0;
		offset-path: path('M4 28 C 60 6 100 36 150 20 S 240 6 296 22');
		offset-rotate: auto;
		animation: sail 2.2s ease-in-out infinite;
	}
	@keyframes sail {
		from {
			offset-distance: 0%;
		}
		to {
			offset-distance: 100%;
		}
	}
	.label {
		position: relative;
		padding: 0.45rem 1.1rem;
		border-radius: 999px;
		background: var(--panel);
		color: var(--ink);
		font-weight: 700;
		box-shadow: 0 10px 24px -10px rgb(2 26 44 / 0.7);
	}
	:global(html[data-motion='none']) .water {
		animation: none;
		height: 30vh;
	}
	:global(html[data-motion='none']) .boat,
	:global(html[data-motion='none']) .water svg {
		animation: none;
	}
</style>
