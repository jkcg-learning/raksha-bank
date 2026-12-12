import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { Shot } from "../components/Screen";
import { fadeUp } from "../anim";

/** A scene that showcases one real product screenshot with masked chrome + Ken Burns. */
export const ShotScene: React.FC<{
  src: string;
  vo: string;
  originX?: number;
  originY?: number;
  startScale?: number;
  endScale?: number;
  panTo?: number;
}> = ({ src, vo, originX = 50, originY = 24, startScale = 1.03, endScale = 1.12, panTo = 200 }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = fadeUp(frame, fps, 0, 36);
  const bgDrift = interpolate(frame, [0, panTo], [0, -14], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(ellipse at 50% 18%,#e7efd8 0%,#eef3e4 38%,#f7f9f0 70%,#fafbf5 100%)",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <Sequence from={12}>
        <Audio src={staticFile(vo)} />
      </Sequence>
      <div style={{ ...enter, transform: `${enter.transform} translateY(${bgDrift}px)` }}>
        <Shot
          src={src}
          frameW={1600}
          frameH={972}
          from={0}
          to={panTo}
          startScale={startScale}
          endScale={endScale}
          originX={originX}
          originY={originY}
        />
      </div>
    </AbsoluteFill>
  );
};
