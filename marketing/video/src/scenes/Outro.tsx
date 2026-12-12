import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { color, serif, sans } from "../theme";
import { Brand } from "../components/Brand";
import { Eyebrow } from "../components/kit";
import { fadeUp } from "../anim";

export const Outro: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(ellipse at 100% 100%,#40734c,#0b4638 60%,#073e34)",
        alignItems: "center",
        justifyContent: "center",
      }}
    >
      <Sequence from={12}>
        <Audio src={staticFile("vo/outro.mp3")} />
      </Sequence>

      {/* soft ring, echoing auth-story */}
      <div
        style={{
          position: "absolute",
          right: -260,
          bottom: -220,
          width: 760,
          height: 780,
          borderRadius: "50%",
          border: "1px solid rgba(181,205,160,0.14)",
          boxShadow: "0 0 0 60px rgba(165,196,137,0.03), 0 0 0 120px rgba(165,196,137,0.03)",
          opacity: interpolate(frame, [0, 30], [0, 1], { extrapolateRight: "clamp" }),
        }}
      />

      <div style={{ textAlign: "center", zIndex: 1, padding: 40 }}>
        <div style={{ display: "flex", justifyContent: "center", ...fadeUp(frame, fps, 0) }}>
          <Brand size={34} light />
        </div>

        <div style={{ display: "flex", justifyContent: "center", marginTop: 46, ...fadeUp(frame, fps, 8) }}>
          <Eyebrow light>A BANK THAT FEELS A LITTLE MORE HUMAN</Eyebrow>
        </div>

        <h2
          style={{
            fontFamily: serif,
            fontSize: 104,
            fontWeight: 400,
            letterSpacing: "-4px",
            lineHeight: 1.05,
            color: "#f5f8e9",
            margin: "24px 0 40px",
            ...fadeUp(frame, fps, 14),
          }}
        >
          Less friction.
          <br />
          <em style={{ fontStyle: "normal", color: "#c6d9ab" }}>More living.</em>
        </h2>

        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 14,
            background: color.lime,
            color: color.green,
            fontFamily: sans,
            fontSize: 20,
            fontWeight: 600,
            padding: "18px 32px",
            borderRadius: 12,
            ...fadeUp(frame, fps, 22),
          }}
        >
          Open your account →
        </div>

        <div
          style={{
            marginTop: 30,
            fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
            fontSize: 19,
            color: "#b1c8b3",
            letterSpacing: "0.3px",
            ...fadeUp(frame, fps, 28),
          }}
        >
          app.raksha.bank
        </div>

        <div
          style={{
            marginTop: 46,
            fontFamily: sans,
            fontSize: 14,
            letterSpacing: "1.4px",
            color: "#8fae8d",
            ...fadeUp(frame, fps, 34),
          }}
        >
          PARIS AI HACKATHON · VIRTUAL BANKING EXPERIENCE · SIMULATED FUNDS
        </div>
      </div>
    </AbsoluteFill>
  );
};
