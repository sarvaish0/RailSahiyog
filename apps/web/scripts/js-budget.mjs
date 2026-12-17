// First-load JavaScript budget (DECISIONS.md R3-Q7): sums the gzipped size of
// every script each prerendered page loads before it is interactive, and fails
// over 200 KB. Run after `npm run build`.
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { gzipSync } from 'node:zlib';

const BUDGET = 200 * 1024;
const build = 'build';
const pages = ['index.html', 'results.html', 'journey.html'].filter((p) =>
	existsSync(join(build, p))
);
if (!pages.length) {
	console.error('No build output: run `npm run build` first.');
	process.exit(1);
}

const size = (file) => gzipSync(readFileSync(join(build, file)), { level: 9 }).length;

/** Scripts a page loads up front: modulepreload links plus the static imports
 * of the entry modules, followed transitively. */
function firstLoad(html) {
	const files = new Set();
	for (const m of html.matchAll(/(?:href|src)="([^"]+\.js)"/g)) files.add(m[1]);
	for (const m of html.matchAll(/import\("([^"]+\.js)"\)/g)) files.add(m[1]);
	const queue = [...files].map((f) => f.replace(/^\.?\//, ''));
	const seen = new Set();
	while (queue.length) {
		const f = queue.pop();
		if (seen.has(f) || !existsSync(join(build, f))) continue;
		seen.add(f);
		const code = readFileSync(join(build, f), 'utf8');
		const dir = f.split('/').slice(0, -1).join('/');
		// Static imports only: `import ... from "./x.js"` and `import "./x.js"`.
		for (const m of code.matchAll(
			/(?:^|[;\s])import\s*(?:[\w*{}\s,$]+from\s*)?["']([^"']+\.js)["']/g
		)) {
			const rel = m[1];
			const path = rel.startsWith('.') ? join(dir, rel) : rel.replace(/^\//, '');
			queue.push(path.replace(/\\/g, '/'));
		}
	}
	return [...seen];
}

let failed = false;
for (const page of pages) {
	const files = firstLoad(readFileSync(join(build, page), 'utf8'));
	const total = files.reduce((n, f) => n + size(f), 0);
	const ok = total <= BUDGET;
	failed ||= !ok;
	console.log(
		`${ok ? 'ok  ' : 'OVER'} ${page}: ${(total / 1024).toFixed(1)} KB gzipped JS in ${files.length} files (budget 200 KB)`
	);
}
process.exit(failed ? 1 : 0);
