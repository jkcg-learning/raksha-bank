import React from "react";
import { AbsoluteFill } from "remotion";
import { TransitionSeries, linearTiming } from "@remotion/transitions";
import { fade } from "@remotion/transitions/fade";
import { Hook } from "./scenes/Hook";
import { Promise as PromiseScene } from "./scenes/Promise";
import { Dashboard } from "./scenes/Dashboard";
import { AskRaksha } from "./scenes/AskRaksha";
import { Confirm } from "./scenes/Confirm";
import { Outro } from "./scenes/Outro";
import { color } from "./theme";

// Scene lengths in frames @ 30fps. Transitions overlap by TRANSITION frames each.
export const SCENES = {
  hook: 90,
  promise: 140,
  dashboard: 165,
  askRaksha: 230,
  confirm: 150,
  outro: 130,
} as const;
export const TRANSITION = 15;

const sum = Object.values(SCENES).reduce((a, b) => a + b, 0);
// 6 scenes -> 5 transitions, each overlapping TRANSITION frames.
export const DEMO_DURATION = sum - 5 * TRANSITION; // 830

const t = linearTiming({ durationInFrames: TRANSITION });

export const RakshaDemo: React.FC = () => (
  <AbsoluteFill style={{ background: color.bg }}>
    <TransitionSeries>
      <TransitionSeries.Sequence durationInFrames={SCENES.hook}>
        <Hook />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition presentation={fade()} timing={t} />

      <TransitionSeries.Sequence durationInFrames={SCENES.promise}>
        <PromiseScene />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition presentation={fade()} timing={t} />

      <TransitionSeries.Sequence durationInFrames={SCENES.dashboard}>
        <Dashboard />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition presentation={fade()} timing={t} />

      <TransitionSeries.Sequence durationInFrames={SCENES.askRaksha}>
        <AskRaksha />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition presentation={fade()} timing={t} />

      <TransitionSeries.Sequence durationInFrames={SCENES.confirm}>
        <Confirm />
      </TransitionSeries.Sequence>
      <TransitionSeries.Transition presentation={fade()} timing={t} />

      <TransitionSeries.Sequence durationInFrames={SCENES.outro}>
        <Outro />
      </TransitionSeries.Sequence>
    </TransitionSeries>
  </AbsoluteFill>
);
