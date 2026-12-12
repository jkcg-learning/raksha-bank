import React from "react";
import { Composition } from "remotion";
import { RakshaDemo, DEMO_DURATION } from "./RakshaDemo";
import { FPS, WIDTH, HEIGHT } from "./theme";

export const RemotionRoot: React.FC = () => (
  <Composition
    id="RakshaDemo"
    component={RakshaDemo}
    durationInFrames={DEMO_DURATION}
    fps={FPS}
    width={WIDTH}
    height={HEIGHT}
  />
);
