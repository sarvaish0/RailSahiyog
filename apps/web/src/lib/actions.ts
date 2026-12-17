/** Small DOM behaviours for the ocean theme. All check the motion level on
 * <html> (data-motion: full, lite, none) so reduced-motion users and
 * low-end phones get calm versions. */

function motion(): string {
	return document.documentElement.dataset.motion ?? 'full';
}

/** Sways an element a degree or two, once, as it first floats into view. */
export function afloat(node: HTMLElement): { destroy(): void } {
	if (motion() !== 'full') return { destroy() {} };
	const observer = new IntersectionObserver(
		(entries) => {
			for (const e of entries) {
				if (e.isIntersecting) {
					node.classList.add('afloat');
					observer.disconnect();
				}
			}
		},
		{ threshold: 0.25 }
	);
	observer.observe(node);
	return { destroy: () => observer.disconnect() };
}

/** A ring ripple where the element is touched. */
export function ripple(node: HTMLElement): { destroy(): void } {
	const onDown = (e: PointerEvent) => {
		if (motion() === 'none') return;
		const box = node.getBoundingClientRect();
		const ring = document.createElement('span');
		ring.className = 'ripple-ring';
		ring.setAttribute('aria-hidden', 'true');
		ring.style.left = `${e.clientX - box.left}px`;
		ring.style.top = `${e.clientY - box.top}px`;
		(node.querySelector('.ripple-host') ?? node).appendChild(ring);
		ring.addEventListener('animationend', () => ring.remove());
	};
	node.addEventListener('pointerdown', onDown);
	return { destroy: () => node.removeEventListener('pointerdown', onDown) };
}
