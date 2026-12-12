import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { color, serif } from "../theme";
import { Brand } from "../components/Brand";
import { Eyebrow } from "../components/kit";
import { fadeUp } from "../anim";

export const Hook: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(ellipse at 62% 46%,#dce6c8 0%,#eaf0d9 34%,#f3f5e9 58%,#fafbf5 76%)",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <Sequence from={12}>
        <Audio src={staticFile("vo/hook.mp3")} />
      </Sequence>

      {/* orbit rings, echoing the hero art */}
      {[560, 760, 940].map((d, i) => (
        <div
          key={d}
          style={{
            position: "absolute",
            width: d,
            height: d,
            borderRadius: "50%",
            border: `1px ${i === 2 ? "dashed" : "solid"} #dde4cf`,
            opacity: interpolate(frame, [0, 30], [0, i === 2 ? 0.45 : 0.8], {
              extrapolateRight: "clamp",
            }),
            transform: `rotate(-30deg) scale(${interpolate(frame, [0, 40], [0.92, 1], { extrapolateRight: "clamp" })})`,
          }}
        />
      ))}

      <div style={{ textAlign: "center", maxWidth: 1200, padding: 40, zIndex: 1 }}>
        <div style={{ display: "flex", justifyContent: "center", ...fadeUp(frame, fps, 0) }}>
          <Brand size={34} />
        </div>
        <div style={{ display: "flex", justifyContent: "center", marginTop: 44, ...fadeUp(frame, fps, 10) }}>
          <Eyebrow>A DIFFERENT KIND OF EVERYDAY BANKING</Eyebrow>
        </div>
        <h1
          style={{
            fontFamily: serif,
            fontSize: 118,
            fontWeight: 400,
            letterSpacing: "-5px",
            lineHeight: 1.05,
            color: color.inkSoft,
            margin: "26px 0 0",
            ...fadeUp(frame, fps, 18),
          }}
        >
          A little more
          <br />
          <em style={{ fontStyle: "normal", color: color.serifAccent }}>peace of mind.</em>
        </h1>
      </div>
    </AbsoluteFill>
  );
};
