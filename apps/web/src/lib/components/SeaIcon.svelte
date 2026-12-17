<script lang="ts">
	/* Small sea pictures for the journey: decorative, always next to words
	 * that say the same thing. */
	export type IconName =
		| 'boat'
		| 'buoy'
		| 'harbour'
		| 'ferry'
		| 'storm'
		| 'calm'
		| 'choppy'
		| 'buoy-go'
		| 'buoy-wait'
		| 'buoy-sunk'
		| 'bottle'
		| 'paperboat';

	let { name, size = 22 }: { name: IconName; size?: number } = $props();
</script>

<svg
	class="sea-icon {name}"
	viewBox="0 0 32 32"
	width={size}
	height={size}
	aria-hidden="true"
	focusable="false"
>
	{#if name === 'boat'}
		<path d="M5 19h22l-3.5 5.5h-15z" fill="currentColor" />
		<path d="M16 4v14M16 5.5 24 16h-8" fill="none" stroke="currentColor" stroke-width="2" />
		<path d="M16 8 10 16h6" fill="currentColor" opacity="0.6" />
	{:else if name === 'buoy'}
		<path d="M12 22 14 8h4l2 14z" fill="#e8b10b" stroke="#0b2239" stroke-width="1.6" />
		<path d="M13.2 14h5.6" stroke="#0b2239" stroke-width="2.4" />
		<circle cx="16" cy="6" r="2" fill="#fff" stroke="#0b2239" stroke-width="1.4" />
		<path
			d="M4 24c3 0 3-2 6-2s3 2 6 2 3-2 6-2 3 2 6 2"
			fill="none"
			stroke="#1b8fb3"
			stroke-width="2"
		/>
	{:else if name === 'harbour'}
		<path d="M3 20h26" stroke="#7a5426" stroke-width="3" />
		<path d="M7 20v7M14 20v7M21 20v7M28 20v7" stroke="#7a5426" stroke-width="2" />
		<path d="M8 13h14l-2.5 4h-9z" fill="#0b6e99" />
		<path d="M15 4v9M15 5l5 6h-5" fill="none" stroke="#0b2239" stroke-width="1.6" />
		<path
			d="M22 15q3 1 4 5"
			fill="none"
			stroke="#0b2239"
			stroke-width="1.2"
			stroke-dasharray="1.5 1.5"
		/>
	{:else if name === 'ferry'}
		<path d="M4 20h24l-3 5H7z" fill="#b65f1e" />
		<path d="M10 20v-6h12v6" fill="#fff" stroke="#0b2239" stroke-width="1.6" />
		<path d="M13 16h2M17 16h2" stroke="#0b2239" stroke-width="1.6" />
		<path
			d="M3 28c3 0 3-1.6 6-1.6s3 1.6 6 1.6 3-1.6 6-1.6 3 1.6 6 1.6"
			fill="none"
			stroke="#1b8fb3"
			stroke-width="1.8"
		/>
	{:else if name === 'storm'}
		<path
			d="M3 24c4 0 5-9 11-9 4 0 5 3 3 5 3 0 4-2 4-4 4 2 4 8 8 8"
			fill="#fde8e6"
			stroke="#b3261e"
			stroke-width="2"
			stroke-linejoin="round"
		/>
		<path d="M18 3 13 11h4l-3 6 7-9h-4l2-5z" fill="#b3261e" />
	{:else if name === 'calm'}
		<path
			d="M3 16c4 0 4-1.2 8-1.2s4 1.2 8 1.2 4-1.2 8-1.2"
			fill="none"
			stroke="currentColor"
			stroke-width="2.2"
			stroke-linecap="round"
		/>
		<path
			d="M3 22c4 0 4-1.2 8-1.2s4 1.2 8 1.2 4-1.2 8-1.2"
			fill="none"
			stroke="currentColor"
			stroke-width="2.2"
			stroke-linecap="round"
			opacity="0.5"
		/>
	{:else if name === 'choppy'}
		<path
			d="M3 17c2.5 0 3-4 6.5-4S13 17 16 17s3-4 6.5-4 3.5 4 6.5 4"
			fill="none"
			stroke="currentColor"
			stroke-width="2.2"
			stroke-linecap="round"
		/>
		<path
			d="M3 24c2.5 0 3-4 6.5-4S13 24 16 24s3-4 6.5-4 3.5 4 6.5 4"
			fill="none"
			stroke="currentColor"
			stroke-width="2.2"
			stroke-linecap="round"
			opacity="0.5"
		/>
	{:else if name === 'buoy-go'}
		<path d="M11 24 13 9h6l2 15z" fill="#2e9b57" stroke="#0b2239" stroke-width="1.5" />
		<path d="M12.3 15h7.4" stroke="#fff" stroke-width="2" />
		<path d="M16 9V4" stroke="#0b2239" stroke-width="1.5" />
		<path
			d="M4 25c3 0 3-1.5 6-1.5s3 1.5 6 1.5 3-1.5 6-1.5 3 1.5 6 1.5"
			fill="none"
			stroke="#1b8fb3"
			stroke-width="2"
		/>
	{:else if name === 'buoy-wait'}
		<g transform="rotate(16 16 22)">
			<path d="M11 24 13 9h6l2 15z" fill="#e8b10b" stroke="#0b2239" stroke-width="1.5" />
			<path d="M12.3 15h7.4" stroke="#0b2239" stroke-width="2" />
			<path d="M16 9V4" stroke="#0b2239" stroke-width="1.5" />
		</g>
		<path
			d="M4 25c3 0 3-1.5 6-1.5s3 1.5 6 1.5 3-1.5 6-1.5 3 1.5 6 1.5"
			fill="none"
			stroke="#1b8fb3"
			stroke-width="2"
		/>
	{:else if name === 'buoy-sunk'}
		<path d="M12 28 13.5 19h5L20 28z" fill="#c0392b" stroke="#0b2239" stroke-width="1.5" />
		<path d="M16 19V7" stroke="#0b2239" stroke-width="1.5" />
		<path d="M16 7h8l-2 3 2 3h-8z" fill="#c0392b" stroke="#0b2239" stroke-width="1.2" />
		<path
			d="M4 21c3 0 3-1.5 6-1.5s3 1.5 6 1.5 3-1.5 6-1.5 3 1.5 6 1.5"
			fill="none"
			stroke="#1b8fb3"
			stroke-width="2"
		/>
	{:else if name === 'bottle'}
		<path
			d="M9 13c0-2 2-3 4-3h7c2 0 3 1 3 3v8c0 2-1 3-3 3h-7c-2 0-4-1-4-3z"
			fill="#bfe8e2"
			stroke="#0b2239"
			stroke-width="1.4"
			transform="rotate(-18 16 17)"
		/>
		<rect x="22" y="6" width="4" height="5" rx="1" fill="#a0703a" transform="rotate(-18 16 17)" />
		<path d="M12 15h8M12 18h6" stroke="#a0703a" stroke-width="1.4" transform="rotate(-18 16 17)" />
	{:else if name === 'paperboat'}
		<path
			d="M3 18h26l-5 6H8z"
			fill="#fff"
			stroke="#0b2239"
			stroke-width="1.4"
			stroke-linejoin="round"
		/>
		<path
			d="M8 18 16 6l8 12"
			fill="#f4f8fb"
			stroke="#0b2239"
			stroke-width="1.4"
			stroke-linejoin="round"
		/>
		<path d="M16 6v12" stroke="#0b2239" stroke-width="1.2" />
	{/if}
</svg>

<style>
	svg {
		flex: none;
		display: inline-block;
		vertical-align: middle;
	}
</style>
