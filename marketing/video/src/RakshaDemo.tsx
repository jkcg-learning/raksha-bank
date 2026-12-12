import React from "react";
import { AbsoluteFill, Audio, staticFile, interpolate } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { Hook } from "./scenes/Hook";
import { Promise as PromiseScene } from "./scenes/Promise";
import { Dashboard } from "./scenes/Dashboard";
import { AskRaksha } from "./scenes/AskRaksha";
import { Confirm } from "./scenes/Confirm";
import { Outro } from "./scenes/Outro";
import { Captions } from "./components/Captions";
import { color } from "./theme";
import timeline from "./timeline.json";

// Scene order + per-scene frame lengths come from the shared timeline, so the
// captions/subtitle generator and the video never drift apart.
const dur = (id: string): number => {
  const s = timeline.scenes.find((x) => x.id === id);
  if (!s) throw new Error(`unknown scene ${id}`);
  return s.frames;
};

export const TRANSITION = timeline.transition;

// N scenes -> N-1 transitions, each overlapping TRANSITION frames.
export const DEMO_DURATION =
  timeline.scenes.reduce((a, s) => a + s.frames, 0) -
  (timeline.scenes.length - 1) * TRANSITION;

const t = linearTiming({ durationInFrames: TRANSITION });

export const RakshaDemo: React.FC = () => (
  <AbsoluteFill style={{ background: color.bg }}>
    {/* Original ambient BGM bed, ducked under the voice-over and faded at the ends. */}
    <Audio
      src={staticFile("audio/bgm.mp3")}
      volume={(f) =>
        interpolate(
          f,
          [0, 40, DEMO_DURATION - 40, DEMO_DURATION],
          [0, 0.5, 0.5, 0],
          { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
        )
      }
    />

    <TransitionSeries>
      <TransitionSeries.Sequence durationInFrames={dur("hook")}>
        <Hook />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition presentation={fade()} timing={t} />

      <TransitionSeries.Sequence durationInFrames={dur("promise")}>
        <PromiseScene />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition presentation={fade()} timing={t} />

      <TransitionSeries.Sequence durationInFrames={dur("dashboard")}>
        <Dashboard />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition presentation={fade()} timing={t} />

      <TransitionSeries.Sequence durationInFrames={dur("askRaksha")}>
        <AskRaksha />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition presentation={fade()} timing={t} />

      <TransitionSeries.Sequence durationInFrames={dur("confirm")}>
        <Confirm />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition presentation={fade()} timing={t} />

      <TransitionSeries.Sequence durationInFrames={dur("outro")}>
        <Outro />
      </TransitionSeries.Sequence>
    </TransitionSeries>

    <Captions />
  </AbsoluteFill>
);
