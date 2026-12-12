import React from "react";
import { useCurrentFrame, interpolate } from "remotion";
import { CUES } from "../captions";
import { sans } from "../theme";

/** Burned-in captions: one legible line at a time, readable on light and dark scenes. */
export const Captions: React.FC = () => {
  const frame = useCurrentFrame();
  const cue = CUES.find((c) => frame >= c.from && frame < c.to);
  if (!cue) return null;

  const fadeInOut = Math.min(
    interpolate(frame - cue.from, [0, 6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
    interpolate(cue.to - frame, [0, 6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
  );

  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        right: 0,
        bottom: 54,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          maxWidth: 1180,
          margin: "0 60px",
          textAlign: "center",
          fontFamily: sans,
          fontSize: 27,
          lineHeight: 1.45,
          fontWeight: 500,
          color: "#f5f8ee",
          background: "rgba(7,62,52,0.9)",
          padding: "14px 26px",
          borderRadius: 12,
          boxShadow: "0 8px 30px rgba(10,40,30,0.25)",
          opacity: fadeInOut,
        }}
      >
        {cue.text}
      </div>
    </div>
  );
};
