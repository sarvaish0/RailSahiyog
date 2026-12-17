# RailSahiyog web app

Mobile-first SvelteKit PWA (static build, `@sveltejs/adapter-static`). See the root README and `DECISIONS.md` (R1-Q2, R3-Q7, R4-Q1) for the constraints: about 200 KB first-load JavaScript, WCAG 2.2 AA, English and Hindi.

```sh
npm ci
npm run dev        # local dev server
npm run check      # type check
npm run lint       # prettier + eslint
npm test           # vitest unit tests
npm run build      # static output in build/
```

The API base URL will come from `PUBLIC_API_BASE_URL` (see `.env.example`) once the app starts calling the API in stage 1.
