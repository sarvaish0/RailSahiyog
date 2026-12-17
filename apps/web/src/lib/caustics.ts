/** Light caustics on the water, drawn with a small WebGL shader (OGL). Loaded
 * on demand, only on phones that get full motion. Renders at reduced
 * resolution, at most 30 frames a second, and stops when the tab is hidden. */
import { Mesh, Program, Renderer, Triangle } from 'ogl';

const vertex = /* glsl */ `
attribute vec2 position;
attribute vec2 uv;
varying vec2 vUv;
void main() {
	vUv = uv;
	gl_Position = vec4(position, 0.0, 1.0);
}`;

// Caustics from layered, domain-warped sine fields: cheap enough for phones.
const fragment = /* glsl */ `
precision mediump float;
uniform float uTime;
uniform vec2 uRes;
uniform vec3 uTint;
uniform float uStrength;
varying vec2 vUv;

float field(vec2 p, float t) {
	vec2 i = p;
	float c = 1.0;
	for (int n = 0; n < 4; n++) {
		float tt = t * (1.0 - 3.5 / float(n + 1));
		i = p + vec2(cos(tt - i.x) + sin(tt + i.y), sin(tt - i.y) + cos(tt + i.x));
		c += 1.0 / length(vec2(p.x / (sin(i.x + tt) / 0.006), p.y / (cos(i.y + tt) / 0.006)));
	}
	c /= 4.0;
	return 1.17 - pow(c, 1.4);
}

void main() {
	vec2 p = vUv * vec2(uRes.x / uRes.y, 1.0) * 5.0;
	float c = pow(abs(field(mod(p, 6.2831) - 250.0, uTime * 0.35 + 23.0)), 8.0);
	// Fade with depth: brightest just under the surface.
	float fade = smoothstep(0.0, 0.85, vUv.y);
	float a = clamp(c, 0.0, 1.0) * fade * uStrength;
	gl_FragColor = vec4(uTint * a, a);
}`;

export interface Caustics {
	setTint(rgb: [number, number, number], strength: number): void;
	pause(paused: boolean): void;
	destroy(): void;
}

export function startCaustics(canvas: HTMLCanvasElement): Caustics | null {
	let renderer: Renderer;
	try {
		renderer = new Renderer({
			canvas,
			dpr: Math.min(devicePixelRatio, 2) * 0.5,
			alpha: true,
			premultipliedAlpha: true,
			antialias: false,
			powerPreference: 'low-power'
		});
	} catch {
		return null;
	}
	const gl = renderer.gl;
	gl.clearColor(0, 0, 0, 0);
	// Kept typed here; OGL's own uniform map is untyped.
	const uniforms = {
		uTime: { value: 0 },
		uRes: { value: [1, 1] },
		uTint: { value: [0.85, 1, 1] },
		uStrength: { value: 0.55 }
	};
	const program = new Program(gl, { vertex, fragment, transparent: true, uniforms });
	const mesh = new Mesh(gl, { geometry: new Triangle(gl), program });

	// Size from the container; CSS keeps the canvas filling it.
	const box = canvas.parentElement ?? canvas;
	const resize = () => {
		const { clientWidth: w, clientHeight: h } = box;
		renderer.setSize(w, h);
		canvas.style.width = '';
		canvas.style.height = '';
		uniforms.uRes.value = [w, h];
	};
	const observer = new ResizeObserver(resize);
	observer.observe(box);
	resize();

	let frame = 0;
	let last = 0;
	let paused = false;
	const start = performance.now();
	const loop = (now: number) => {
		frame = requestAnimationFrame(loop);
		if (paused || now - last < 33) return;
		last = now;
		uniforms.uTime.value = (now - start) / 1000;
		renderer.render({ scene: mesh });
	};
	frame = requestAnimationFrame(loop);

	return {
		setTint(rgb, strength) {
			uniforms.uTint.value = rgb;
			uniforms.uStrength.value = strength;
		},
		pause(p) {
			paused = p;
		},
		destroy() {
			cancelAnimationFrame(frame);
			observer.disconnect();
			gl.getExtension('WEBGL_lose_context')?.loseContext();
		}
	};
}
