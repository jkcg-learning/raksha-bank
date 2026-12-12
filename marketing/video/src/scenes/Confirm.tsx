import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig, interpolate, spring } from "remotion";
import { color, serif, sans } from "../theme";
import { Eyebrow } from "../components/kit";
import { ReviewCard } from "../components/ChatPanel";
import { fadeUp } from "../anim";

export const Confirm: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const CONFIRM_AT = 150;
  const confirmed = frame >= CONFIRM_AT;

  // cursor glides toward the Confirm button, then a small press dip
  const cx = interpolate(frame, [30, 138], [360, 150], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const cy = interpolate(frame, [30, 138], [300, 430], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const press = frame >= 140 && frame < 150 ? 0.9 : 1;

  const pressPulse = confirmed
    ? spring({ frame: frame - CONFIRM_AT, fps, config: { damping: 12, mass: 0.5 } })
    : 0;

  const toast = spring({ frame: frame - 168, fps, config: { damping: 200 } });

  return (
    <AbsoluteFill style={{ background: color.bg }}>
      <Sequence from={12}>
        <Audio src={staticFile("vo/confirm.mp3")} />
      </Sequence>
      <div style={{ display: "flex", width: "100%", height: "100%", alignItems: "center", padding: "0 120px", gap: 90 }}>
        <div style={{ flex: 1 }}>
          <div style={fadeUp(frame, fps, 0)}>
            <Eyebrow>ALWAYS YOUR DECISION</Eyebrow>
          </div>
          <h2
            style={{
              fontFamily: serif,
              fontSize: 80,
              fontWeight: 400,
              letterSpacing: "-3px",
              lineHeight: 1.06,
              color: color.inkSoft,
              margin: "22px 0 26px",
              ...fadeUp(frame, fps, 8),
            }}
          >
            One final
            <br />
            check.
          </h2>
          <p
            style={{
              fontFamily: sans,
              fontSize: 22,
              lineHeight: 1.8,
              color: "#768277",
              maxWidth: 540,
              margin: 0,
              ...fadeUp(frame, fps, 16),
            }}
          >
            Review the recipient and amount. Whether you started in the app or in
            chat, a transfer only goes ahead when <strong>you</strong> confirm.
          </p>

          {/* success note */}
          <div
            style={{
              marginTop: 34,
              display: "inline-flex",
              alignItems: "center",
              gap: 12,
              padding: "14px 20px",
              borderRadius: 11,
              background: "#edf5e6",
              color: "#4f7844",
              fontFamily: sans,
              fontSize: 17,
              fontWeight: 500,
              opacity: toast,
              transform: `translateY(${interpolate(toast, [0, 1], [16, 0])}px)`,
            }}
          >
            <span style={{ fontSize: 18 }}>✓</span>
            &euro;248.00 sent to Lumi&egrave;re &Eacute;lectricit&eacute;.
          </div>
        </div>

        <div style={{ position: "relative", ...fadeUp(frame, fps, 4) }}>
          <div
            style={{
              width: 460,
              transform: `scale(${interpolate(pressPulse, [0, 1], [1, 1.015])})`,
            }}
          >
            <ReviewCard confirmed={confirmed} />
          </div>
          {/* cursor */}
          {frame < 166 && (
            <div
              style={{
                position: "absolute",
                left: cx,
                top: cy,
                fontSize: 40,
                transform: `scale(${press})`,
                filter: "drop-shadow(0 4px 6px rgba(0,0,0,0.25))",
                pointerEvents: "none",
              }}
            >
              🖱️
            </div>
          )}
        </div>
      </div>
    </AbsoluteFill>
  );
};
