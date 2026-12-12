import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { color, serif, sans } from "../theme";
import { Eyebrow } from "../components/kit";
import { fadeUp } from "../anim";

const FEATURES = [
  {
    icon: "◳",
    title: "Everyday, effortless.",
    body: "Your balance, payments, and account details. Together in one clear space.",
  },
  {
    icon: "✦",
    title: "A helping hand.",
    body: "Ask Raksha a question, check your balance, or get help paying an invoice.",
  },
  {
    icon: "✓",
    title: "Always your decision.",
    body: "Review the recipient and amount. A transfer only goes ahead when you confirm.",
  },
];

export const Promise: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  return (
    <AbsoluteFill style={{ background: color.bg, alignItems: "center", justifyContent: "center" }}>
      <Sequence from={12}>
        <Audio src={staticFile("vo/promise.mp3")} />
      </Sequence>
      <div style={{ width: 1500 }}>
        <div style={fadeUp(frame, fps, 0)}>
          <Eyebrow>DESIGNED AROUND YOU</Eyebrow>
          <h2
            style={{
              fontFamily: serif,
              fontSize: 72,
              fontWeight: 400,
              letterSpacing: "-2.5px",
              color: color.inkSoft,
              margin: "18px 0 60px",
            }}
          >
            Thoughtful banking.
          </h2>
        </div>

        <div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 0 }}>
          {FEATURES.map((f, i) => (
            <div
              key={f.title}
              style={{
                padding: "0 46px",
                borderRight: i < 2 ? `1px solid ${color.line}` : "none",
                ...fadeUp(frame, fps, 12 + i * 10),
              }}
            >
              <div
                style={{
                  width: 64,
                  height: 64,
                  borderRadius: "50%",
                  background: "#edf2e8",
                  color: color.green,
                  display: "grid",
                  placeItems: "center",
                  fontSize: 28,
                  marginBottom: 26,
                }}
              >
                {f.icon}
              </div>
              <h3
                style={{
                  fontFamily: sans,
                  fontSize: 30,
                  fontWeight: 500,
                  letterSpacing: "-0.5px",
                  color: color.ink,
                  marginBottom: 16,
                }}
              >
                {f.title}
              </h3>
              <p style={{ fontFamily: sans, fontSize: 19, lineHeight: 1.75, color: "#7a867b", margin: 0 }}>
                {f.body}
              </p>
            </div>
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};
