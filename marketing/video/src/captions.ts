import timeline from "./timeline.json";

export type Cue = { from: number; to: number; text: string };

/**
 * Build caption cues (in frames) from the shared timeline. Scene start frames
 * account for the crossfade overlap; within a scene, the voice-over window
 * (starting at audioLead) is split across the scene's caption chunks in
 * proportion to their length. The same math backs scripts/make-captions.mjs.
 */
export function buildCues(): Cue[] {
  const { transition, audioLead, scenes } = timeline;
  const cues: Cue[] = [];
  let start = 0;
  for (let i = 0; i < scenes.length; i++) {
    const s = scenes[i];
    const voStart = start + audioLead;
    const totalChars = s.captions.reduce((a, c) => a + c.length, 0);
    let cur = voStart;
    s.captions.forEach((text, idx) => {
      const share = Math.round((text.length / totalChars) * s.voFrames);
      const to = idx === s.captions.length - 1 ? voStart + s.voFrames : cur + share;
      cues.push({ from: cur, to, text });
      cur = to;
    });
    // next scene starts after this one minus the overlapping transition
    start += s.frames - (i < scenes.length - 1 ? transition : 0);
  }
  return cues;
}

export const CUES = buildCues();
