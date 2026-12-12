# Raksha Bank — demo video

A ~28-second UI demo of [Raksha Bank](https://raksha-bank-production.up.railway.app/),
built with [Remotion](https://remotion.dev). This is a **dedicated, self-contained
package** — it is not part of the shipping frontend bundle and has no effect on the
deployed app.

| | |
| --- | --- |
| Output | [`raksha-demo.mp4`](raksha-demo.mp4) — 1920×1080, 30 fps, H.264, ~28 s |
| Poster | [`poster.png`](poster.png) |
| Composition | `RakshaDemo` (`src/RakshaDemo.tsx`) |

![poster](poster.png)

## Story

Problem → product → one real task → outcome → call to action:

1. **Hook** — "A little more peace of mind."
2. **Thoughtful banking** — the three product promises.
3. **Dashboard** — the overview: balance, quick actions, recent activity.
4. **Ask Raksha** — the AI assistant drafts a payment from an invoice.
5. **One final check** — the explicit confirm step ("a transfer only goes ahead when *you* confirm").
6. **Less friction. More living.** — the live URL and CTA.

## Run it

```bash
cd marketing/video
npm install
npm run preview        # Remotion Studio (interactive)
npm run compositions   # list compositions
npm run still          # a single frame -> out/frame.png
npm run render         # full video -> out/raksha-demo.mp4
npm run typecheck
```

A render still (frame 300) or draft can be produced with the Remotion CLI directly,
e.g. `npx remotion still src/index.ts RakshaDemo out/f.png --frame=300`.

## Provenance (truthful marketing)

- **Design tokens** (`src/theme.ts`) are copied verbatim from the app's
  `frontend/src/styles.css` (greens, cream, line colors).
- **Copy** is taken from the app's own landing, dashboard and assistant strings.
- **Fonts**: Inter (the app's body face) and Gelasio (metric-compatible with the
  Georgia display face the app uses), loaded via `@remotion/google-fonts` so renders
  are reproducible.
- **All figures are fictional demo data.** Raksha Bank is a virtual banking
  experience with simulated funds (Paris AI Hackathon); no real accounts, people
  or balances are shown.

## Notes

- Animation is driven entirely by `useCurrentFrame()` (no wall-clock timers), so
  preview, seeking and render agree.
- `node_modules/` and `out/` are gitignored; the final `raksha-demo.mp4` and
  `poster.png` are committed so the video is viewable from GitHub.
- Remotion version is pinned (`4.0.549`) with a lockfile.
