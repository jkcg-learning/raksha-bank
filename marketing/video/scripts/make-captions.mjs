// Generate an SRT subtitle file from the shared timeline, using the same cue
// math as src/captions.ts. Run: node scripts/make-captions.mjs
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..");
const timeline = JSON.parse(readFileSync(join(root, "src/timeline.json"), "utf8"));

const { fps, transition, audioLead, scenes } = timeline;

const cues = [];
let start = 0;
scenes.forEach((s, i) => {
  const voStart = start + audioLead;
  const totalChars = s.captions.reduce((a, c) => a + c.length, 0);
  let cur = voStart;
  s.captions.forEach((text, idx) => {
    const share = Math.round((text.length / totalChars) * s.voFrames);
    const to = idx === s.captions.length - 1 ? voStart + s.voFrames : cur + share;
    cues.push({ from: cur, to, text });
    cur = to;
  });
  start += s.frames - (i < scenes.length - 1 ? transition : 0);
});

const stamp = (frame) => {
  const totalMs = Math.round((frame / fps) * 1000);
  const ms = totalMs % 1000;
  const totalS = Math.floor(totalMs / 1000);
  const s = totalS % 60;
  const m = Math.floor(totalS / 60) % 60;
  const h = Math.floor(totalS / 3600);
  const p = (n, w = 2) => String(n).padStart(w, "0");
  return `${p(h)}:${p(m)}:${p(s)},${p(ms, 3)}`;
};

const srt = cues
  .map((c, i) => `${i + 1}\n${stamp(c.from)} --> ${stamp(c.to)}\n${c.text}\n`)
  .join("\n");

mkdirSync(join(root, "public/captions"), { recursive: true });
const out = join(root, "public/captions/raksha-demo.srt");
writeFileSync(out, srt, "utf8");
console.log(`Wrote ${cues.length} cues -> ${out}`);
