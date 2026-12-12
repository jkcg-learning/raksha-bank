import React from "react";
import { AbsoluteFill, Audio, Sequence, staticFile, useCurrentFrame, useVideoConfig, interpolate } from "remotion";
import { color, serif, sans } from "../theme";
import { Brand } from "../components/Brand";
import { BalanceCard } from "../components/BalanceCard";
import { Eyebrow } from "../components/kit";
import { BrowserFrame } from "../components/kit";
import { fadeUp } from "../anim";

const NAV = ["Overview", "Payments", "Documents", "Activity"];
const QUICK = [
  { icon: "→", title: "Plan a payment", sub: "Make a little room for later." },
  { icon: "⇪", title: "Upload an invoice", sub: "Keep the details in one place." },
  { icon: "✦", title: "Ask Raksha", sub: "A question is always welcome." },
];

const ACTIVITY = [
  { name: "Lumière Électricité", when: "Today · Supplier payment", amount: "−€248.00", incoming: false },
  { name: "Salary · Atelier Noor", when: "Mon · Incoming transfer", amount: "+€2,640.00", incoming: true },
  { name: "Marché Bastille", when: "Sun · Card purchase", amount: "−€36.20", incoming: false },
];

export const Dashboard: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = interpolate(frame, [0, 24], [40, 0], { extrapolateRight: "clamp" });
  const op = interpolate(frame, [0, 18], [0, 1], { extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ background: color.bg, alignItems: "center", justifyContent: "center" }}>
      <Sequence from={12}>
        <Audio src={staticFile("vo/dashboard.mp3")} />
      </Sequence>
      <div style={{ transform: `translateY(${enter}px)`, opacity: op }}>
        <BrowserFrame width={1580}>
          <div style={{ display: "flex", height: 820, background: color.bg }}>
            {/* sidebar */}
            <div
              style={{
                width: 240,
                background: "#fff",
                borderRight: `1px solid ${color.line}`,
                padding: "30px 20px",
                display: "flex",
                flexDirection: "column",
              }}
            >
              <div style={{ marginBottom: 44 }}>
                <Brand size={22} />
              </div>
              <div style={{ fontSize: 11, letterSpacing: "1.7px", color: "#9aa297", paddingLeft: 13, marginBottom: 14 }}>
                YOUR EVERYDAY BANK
              </div>
              {NAV.map((n, i) => (
                <div
                  key={n}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 12,
                    padding: "14px",
                    borderRadius: 10,
                    fontSize: 15,
                    color: i === 0 ? color.green : "#778179",
                    background: i === 0 ? "#eff4e8" : "transparent",
                    fontWeight: i === 0 ? 600 : 400,
                  }}
                >
                  <span style={{ width: 7, height: 7, borderRadius: 2, background: i === 0 ? color.green : "#c3ccbf" }} />
                  {n}
                </div>
              ))}
            </div>

            {/* workspace */}
            <div style={{ flex: 1, padding: "38px 44px", fontFamily: sans }}>
              <div style={fadeUp(frame, fps, 6)}>
                <Eyebrow>YOUR SPACE TO GROW</Eyebrow>
                <h1
                  style={{
                    fontFamily: sans,
                    fontSize: 38,
                    fontWeight: 450,
                    letterSpacing: "-1px",
                    color: color.ink,
                    margin: "12px 0 30px",
                  }}
                >
                  Good afternoon, Antoine.
                </h1>
              </div>

              <div style={{ display: "flex", gap: 28 }}>
                <div style={fadeUp(frame, fps, 14)}>
                  <BalanceCard width={560} />
                </div>

                <div
                  style={{
                    flex: 1,
                    background: "#fff",
                    border: `1px solid ${color.line}`,
                    borderRadius: 15,
                    padding: "26px 28px",
                    ...fadeUp(frame, fps, 22),
                  }}
                >
                  <div style={{ fontSize: 12, letterSpacing: "1.5px", color: "#7d8c6e", fontWeight: 600 }}>
                    LET&rsquo;S MAKE IT SIMPLE
                  </div>
                  <h3 style={{ fontFamily: serif, fontSize: 30, fontWeight: 400, letterSpacing: "-0.6px", margin: "10px 0 20px", color: color.ink }}>
                    Your next move.
                  </h3>
                  {QUICK.map((q) => (
                    <div key={q.title} style={{ display: "flex", alignItems: "center", gap: 14, padding: "12px 0" }}>
                      <span
                        style={{
                          width: 44,
                          height: 44,
                          borderRadius: 12,
                          background: "#edf2e8",
                          color: color.green,
                          display: "grid",
                          placeItems: "center",
                          fontSize: 20,
                        }}
                      >
                        {q.icon}
                      </span>
                      <span style={{ flex: 1 }}>
                        <strong style={{ display: "block", fontSize: 16, color: color.ink }}>{q.title}</strong>
                        <small style={{ display: "block", fontSize: 13, color: "#899582", marginTop: 4 }}>{q.sub}</small>
                      </span>
                      <span style={{ color: "#8e9b86", fontSize: 18 }}>›</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* recent activity */}
              <div
                style={{
                  marginTop: 28,
                  background: "#fff",
                  border: `1px solid ${color.line}`,
                  borderRadius: 15,
                  padding: "22px 28px",
                  ...fadeUp(frame, fps, 32),
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
                  <h3 style={{ fontFamily: sans, fontSize: 16, fontWeight: 550, letterSpacing: "-0.25px", color: color.ink, margin: 0 }}>
                    Recent activity
                  </h3>
                  <span style={{ fontSize: 13, color: color.green2, fontWeight: 600 }}>View all</span>
                </div>
                {ACTIVITY.map((a, i) => (
                  <div
                    key={a.name}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 14,
                      padding: "14px 0",
                      borderBottom: i < ACTIVITY.length - 1 ? "1px solid #eff1eb" : "none",
                    }}
                  >
                    <span
                      style={{
                        width: 40,
                        height: 40,
                        borderRadius: 12,
                        display: "grid",
                        placeItems: "center",
                        fontSize: 17,
                        background: a.incoming ? "#e8f2e7" : "#f0f3e9",
                        color: a.incoming ? color.incoming : "#748a62",
                      }}
                    >
                      {a.incoming ? "↓" : "↑"}
                    </span>
                    <span style={{ flex: 1 }}>
                      <strong style={{ display: "block", fontSize: 15, color: color.ink }}>{a.name}</strong>
                      <small style={{ display: "block", fontSize: 12.5, color: "#97a08d", marginTop: 4 }}>{a.when}</small>
                    </span>
                    <span
                      style={{
                        fontSize: 16,
                        fontWeight: 550,
                        fontVariantNumeric: "tabular-nums",
                        color: a.incoming ? color.incoming : color.ink,
                      }}
                    >
                      {a.amount}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </BrowserFrame>
      </div>
    </AbsoluteFill>
  );
};
