# Raksha Bank — launch video

A ~65-second launch/demo video of Raksha Bank, built with our in-house
code-driven video toolkit. It pairs **real screenshots of the running app**
with motion-graphics scenes, a narrated **voice-over**, **captions**, and an
original ambient **soundtrack**. This is a **dedicated, self-contained package** —
it is not part of the shipping frontend bundle and has no effect on the deployed app.

| | |
| --- | --- |
| Output | [`raksha-demo.mp4`](raksha-demo.mp4) — 1920×1080, 30 fps, H.264 + AAC, ~65 s |
| Poster | [`poster.png`](poster.png) |
| Captions | [`public/captions/raksha-demo.srt`](public/captions/raksha-demo.srt) (also burned into the video) |
| Voice-over | [`public/vo/`](public/vo/) (one clip per scene) |
| Music | [`public/audio/bgm.mp3`](public/audio/bgm.mp3) (original, synthesized) |
| Screens | [`public/shots/`](public/shots/) (real UI captures) |
| Composition | `RakshaDemo` (`src/RakshaDemo.tsx`) |

![poster](poster.png)

**No live URL is shown.** The product screens are real captures framed in a browser
chrome whose address bar is **masked** (lock + dots), and the outro shows no domain —
so the video never advertises the live deployment host.

## Story

Problem → product → one real task → outcome → call to action:

1. **Hook** — "A little more peace of mind."
2. **The landing** — a real capture of the app's landing page.
3. **The dashboard** — a real capture: balance, quick actions, recent activity.
4. **Ask Raksha** — the assistant shown as a **visible agent**: it thinks, then calls
   tools (`read_invoice`, `match_supplier`, `verify_iban`, `check_balance`) with live
   running → done status, summarises, and drafts a payment. (This scene is a faithful
   **recreation** of the chat UI — the agent's thinking/tool-calling is mimicked for
   the demo; everything else is a real screenshot.)
5. **One final check** — a real capture of the transfer **confirm** step.
6. **Less friction. More living.** — brand close + CTA (no URL).

A **voice-over** narrates the flow (one clip per scene), **captions** are burned in
and shipped as an `.srt`, and an original ambient **soundtrack** sits under the
narration.

## Run it

```bash
cd marketing/video
npm install
npm run preview        # interactive studio preview
npm run compositions   # list compositions
npm run still          # a single frame -> out/frame.png
npm run render         # full video -> out/raksha-demo.mp4
npm run typecheck
npm run voiceover      # regenerate public/vo/*.mp3  (Phonon TTS, custom voice)
npm run captions       # regenerate public/captions/raksha-demo.srt
```

### Voice-over (custom voice via Gradium Phonon)

- Narration is synthesized with **Gradium Phonon** (`gradium/phonon-31m-en` — public,
  Apache-2.0, on-device, English) through the `ptts` engine, using a custom voice
  **embedding** (`.safetensors`, a single `speaker_wavs[1,512,125]` tensor created in
  Gradium Studio). See `scripts/make-voiceover.sh`.
- The voice embedding is **not committed** (it is a reusable voice identity). Supply
  its path to regenerate:
  `VOICE_SAFETENSORS=/path/to/voice.safetensors npm run voiceover`.
- `phonon-31m-en` is public and needs no Hugging Face token. (The higher-quality
  `phonon-40m-en` is gated and would require accepting its terms + an `HF_TOKEN`.)

### Timing & captions stay in sync

- Scene order, per-scene frame lengths, voice-over lengths and caption text live in
  one place, `src/timeline.json`. Both the video (`src/captions.ts`) and the `.srt`
  generator (`scripts/make-captions.mjs`) derive their timings from it, so they never
  drift. If you re-record narration and a clip's length changes, update its `voFrames`
  (and, if needed, `frames`) in `timeline.json`, then `npm run captions`.

### Soundtrack

- `public/audio/bgm.mp3` is an **original** ambient pad (I–vi–IV–V in A major)
  synthesized locally with `sox` + `ffmpeg` — no third-party music, no licensing. It
  is ducked under the narration and faded at both ends in `src/RakshaDemo.tsx`.

### Screens

- `public/shots/*.png` are **real captures of the running frontend**, taken by
  serving the production build and intercepting the `/api/*` calls with fictional
  demo fixtures in a headless browser. So the UI, layout, CSS and flow are the real
  app's — only the data is fictional, and no real customer PII is shown.

## Provenance (truthful marketing)

- **Real UI**: the landing, dashboard and transfer-confirm scenes are genuine
  screenshots of the app. The brand/hook/outro and the Ask Raksha chat are
  motion-graphics built from the app's own design tokens and copy.
- **Design tokens** (`src/theme.ts`) are copied verbatim from `frontend/src/styles.css`.
- **Fonts**: Inter (the app's body face) and Gelasio (metric-compatible with the
  Georgia display face the app uses), loaded locally as web fonts.
- **All figures are fictional demo data.** Raksha Bank is a virtual banking
  experience with simulated funds (Paris AI Hackathon); no real accounts, people
  or balances are shown.
- **Voice-over** uses a custom Gradium Phonon voice supplied by the project owner.
- **Soundtrack** is original (synthesized here); **no live URL** is shown.

## Notes

- Animation is driven entirely by the frame number (no wall-clock timers), so
  preview, seeking and render agree.
- `node_modules/`, `out/` and `dist/` are gitignored; the final `raksha-demo.mp4`,
  `poster.png`, voice-over (`public/vo/`), captions (`public/captions/`), music
  (`public/audio/`) and screenshots (`public/shots/`) are committed so the video
  renders and plays from a clean checkout.
- The video toolkit version is pinned with a lockfile for reproducible renders.
