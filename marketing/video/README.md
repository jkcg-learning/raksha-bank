# Raksha Bank — demo video

A ~28-second UI demo of [Raksha Bank](https://raksha-bank-production.up.railway.app/),
built with [Remotion](https://remotion.dev). This is a **dedicated, self-contained
package** — it is not part of the shipping frontend bundle and has no effect on the
deployed app.

| | |
| --- | --- |
| Output | [`raksha-demo.mp4`](raksha-demo.mp4) — 1920×1080, 30 fps, H.264 + AAC, ~56 s |
| Poster | [`poster.png`](poster.png) |
| Captions | [`public/captions/raksha-demo.srt`](public/captions/raksha-demo.srt) (also burned into the video) |
| Voice-over | [`public/vo/`](public/vo/) (one clip per scene) |
| Composition | `RakshaDemo` (`src/RakshaDemo.tsx`) |

![poster](poster.png)

The on-screen address is a **masked placeholder** (`app.raksha.bank`), not the real
deployment host — so the public demo does not advertise a live target.

## Story

Problem → product → one real task → outcome → call to action:

1. **Hook** — "A little more peace of mind."
2. **Thoughtful banking** — the three product promises.
3. **Dashboard** — the overview: balance, quick actions, recent activity.
4. **Ask Raksha** — the assistant runs as a **visible agent**: it thinks, then calls
   tools (`read_invoice`, `match_supplier`, `verify_iban`, `check_balance`) with live
   running → done status, summarises, and drafts a payment.
5. **One final check** — the explicit confirm step ("a transfer only goes ahead when *you* confirm").
6. **Less friction. More living.** — the masked URL and CTA.

A **voice-over** narrates the flow (one clip per scene) and **captions** are burned
into the video and shipped as an `.srt`.

## Run it

```bash
cd marketing/video
npm install
npm run preview        # Remotion Studio (interactive)
npm run compositions   # list compositions
npm run still          # a single frame -> out/frame.png
npm run render         # full video -> out/raksha-demo.mp4
npm run typecheck
npm run voiceover      # regenerate public/vo/*.mp3  (macOS `say` + ffmpeg)
npm run captions       # regenerate public/captions/raksha-demo.srt
```

### Voice-over & captions

- Narration is generated locally with macOS `say` (a synthetic system voice — no
  cloning) and encoded to MP3 with ffmpeg; see `scripts/make-voiceover.sh`. Swap in
  a higher-quality or different voice via `VOICE=... RATE=... npm run voiceover`.
- Scene order, per-scene frame lengths, voice-over lengths and caption text live in
  one place, `src/timeline.json`. Both the video (`src/captions.ts`) and the `.srt`
  generator (`scripts/make-captions.mjs`) derive their timings from it, so they never
  drift. If you re-record narration and a clip's length changes, update its `voFrames`
  (and, if needed, `frames`) in `timeline.json`, then `npm run captions`.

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
- **Voice-over** is a synthetic macOS system voice (not a cloned or real person's
  voice).
- **The deployment URL is masked** on screen (`app.raksha.bank`) so the demo does
  not point viewers at the real live host.

## Notes

- Animation is driven entirely by `useCurrentFrame()` (no wall-clock timers), so
  preview, seeking and render agree.
- `node_modules/` and `out/` are gitignored; the final `raksha-demo.mp4`,
  `poster.png`, the voice-over clips (`public/vo/`) and captions
  (`public/captions/`) are committed so the video renders and plays from a clean
  checkout.
- Remotion version is pinned (`4.0.549`) with a lockfile.
