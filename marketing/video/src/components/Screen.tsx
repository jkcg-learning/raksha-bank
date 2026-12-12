import React from "react";
import { Img, staticFile, useCurrentFrame, interpolate } from "remotion";
import { color, sans } from "../theme";

/** A browser frame with a MASKED address bar (lock + dots, never the real URL). */
export const MaskedChrome: React.FC<{ width: number; children: React.ReactNode }> = ({
  width,
  children,
}) => (
  <div
    style={{
      width,
      borderRadius: 22,
      overflow: "hidden",
      background: "#fff",
      border: `1px solid ${color.line}`,
      boxShadow: "0 50px 120px rgba(16,55,45,0.28), 0 12px 30px rgba(16,55,45,0.10)",
      fontFamily: sans,
    }}
  >
    <div
      style={{
        height: 56,
        display: "flex",
        alignItems: "center",
        gap: 16,
        padding: "0 24px",
        background: "#eef1ea",
        borderBottom: `1px solid ${color.line}`,
      }}
    >
      <div style={{ display: "flex", gap: 9 }}>
        {["#e0675f", "#e8b54a", "#5bb961"].map((c) => (
          <span key={c} style={{ width: 14, height: 14, borderRadius: "50%", background: c }} />
        ))}
      </div>
      <div
        style={{
          flex: 1,
          maxWidth: 520,
          margin: "0 auto",
          height: 32,
          borderRadius: 9,
          background: "#fff",
          border: `1px solid ${color.line}`,
          display: "flex",
          alignItems: "center",
          gap: 10,
          padding: "0 16px",
          color: "#9aa79d",
          fontSize: 15,
          letterSpacing: "2px",
        }}
      >
        <span style={{ color: color.green2, letterSpacing: 0 }}>🔒</span>
        {"•".repeat(22)}
      </div>
      <div style={{ width: 46 }} />
    </div>
    {children}
  </div>
);

/**
 * A product screenshot with a slow Ken-Burns move, framed by masked chrome.
 * `focus` biases the pan toward a region: "top" | "center" | "balance".
 */
export const Shot: React.FC<{
  src: string;
  frameW: number;
  frameH: number;
  from?: number;
  to?: number;
  startScale?: number;
  endScale?: number;
  originX?: number;
  originY?: number;
}> = ({ src, frameW, frameH, from = 0, to = 120, startScale = 1.04, endScale = 1.12, originX = 50, originY = 30 }) => {
  const f = useCurrentFrame();
  const scale = interpolate(f, [from, to], [startScale, endScale], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return (
    <MaskedChrome width={frameW}>
      <div style={{ width: "100%", height: frameH, overflow: "hidden", background: color.bg }}>
        <Img
          src={staticFile(src)}
          style={{
            width: "100%",
            display: "block",
            transformOrigin: `${originX}% ${originY}%`,
            transform: `scale(${scale})`,
          }}
        />
      </div>
    </MaskedChrome>
  );
};
