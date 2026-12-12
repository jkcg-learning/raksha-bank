import React from "react";
import { color, sans } from "../theme";

export const ChatShell: React.FC<{ width?: number; height?: number; children: React.ReactNode }> = ({
  width = 480,
  height = 720,
  children,
}) => (
  <div
    style={{
      width,
      height,
      background: "#fff",
      border: "1px solid #dce5d2",
      borderRadius: 24,
      boxShadow: "0 30px 80px rgba(23,58,48,0.22)",
      display: "flex",
      flexDirection: "column",
      overflow: "hidden",
      fontFamily: sans,
    }}
  >
    <header
      style={{
        display: "flex",
        alignItems: "center",
        gap: 14,
        padding: 22,
        background: "#f3f7ed",
        borderBottom: "1px solid #e4ecdb",
      }}
    >
      <div
        style={{
          width: 44,
          height: 44,
          borderRadius: 14,
          background: "#0c4c3a",
          color: "#ddebc3",
          display: "grid",
          placeItems: "center",
          fontWeight: 700,
          fontSize: 18,
        }}
      >
        ✦
      </div>
      <div style={{ flex: 1 }}>
        <strong style={{ display: "block", fontSize: 19, color: color.ink }}>Ask Raksha</strong>
        <small style={{ fontSize: 13, color: "#52644d" }}>Your banking assistant · here to help</small>
      </div>
    </header>
    <div
      style={{
        padding: "24px 18px",
        flex: 1,
        display: "flex",
        flexDirection: "column",
        gap: 14,
        background: "#fff",
      }}
    >
      {children}
    </div>
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 10,
        border: "1px solid #dfe8d4",
        borderRadius: 13,
        margin: "0 16px 18px",
        padding: 7,
        background: "#fafcf6",
      }}
    >
      <span style={{ flex: 1, fontSize: 16, color: "#a7afa0", padding: "9px 12px" }}>
        Message Raksha…
      </span>
      <span
        style={{
          width: 38,
          height: 38,
          borderRadius: 9,
          display: "grid",
          placeItems: "center",
          background: "#144f3b",
          color: "#fff",
          fontSize: 16,
        }}
      >
        ↑
      </span>
    </div>
  </div>
);

export const Bubble: React.FC<{
  who: "assistant" | "user";
  warning?: boolean;
  children: React.ReactNode;
  style?: React.CSSProperties;
}> = ({ who, warning = false, children, style }) => {
  const base: React.CSSProperties = {
    fontSize: 16,
    lineHeight: 1.55,
    padding: "13px 16px",
    maxWidth: "90%",
    borderRadius: 14,
    whiteSpace: "pre-wrap",
  };
  const skin: React.CSSProperties =
    who === "user"
      ? { background: "#104d3c", color: "#f6faee", alignSelf: "flex-end", borderBottomRightRadius: 3 }
      : warning
        ? { background: "#fff5df", border: "1px solid #deb467", color: "#684011", alignSelf: "flex-start" }
        : { background: "#f0f5e9", color: "#46623a", alignSelf: "flex-start", borderBottomLeftRadius: 3 };
  return <div style={{ ...base, ...skin, ...style }}>{children}</div>;
};

export type StepState = "pending" | "running" | "done";

/** One visible agent tool call: a function-style name, a live status, and a result. */
export const ToolStep: React.FC<{
  name: string;
  result: string;
  state: StepState;
  spin: number;
}> = ({ name, result, state, spin }) => {
  const dim = state === "pending";
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 11,
        padding: "9px 0",
        opacity: dim ? 0.38 : 1,
      }}
    >
      <span
        style={{
          width: 22,
          height: 22,
          flexShrink: 0,
          display: "grid",
          placeItems: "center",
          borderRadius: "50%",
          background: state === "done" ? "#0b7a4a" : "transparent",
          color: state === "done" ? "#fff" : "#8aa07f",
          fontSize: 13,
        }}
      >
        {state === "done" ? (
          "✓"
        ) : state === "running" ? (
          <span
            style={{
              width: 14,
              height: 14,
              borderRadius: "50%",
              border: "2px solid #c7d6b4",
              borderTopColor: "#2f7d55",
              display: "block",
              transform: `rotate(${spin}deg)`,
            }}
          />
        ) : (
          "○"
        )}
      </span>
      <code
        style={{
          fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
          fontSize: 14,
          color: "#3f5e3a",
          whiteSpace: "nowrap",
        }}
      >
        {name}
      </code>
      <span
        style={{
          marginLeft: "auto",
          fontSize: 13.5,
          color: state === "done" ? "#46623a" : "#9aa893",
          fontWeight: state === "done" ? 500 : 400,
          textAlign: "right",
        }}
      >
        {state === "done" ? result : state === "running" ? "running…" : "queued"}
      </span>
    </div>
  );
};

/** The agent's working panel: a header plus its tool-call steps. */
export const AgentPanel: React.FC<{ children: React.ReactNode; done: boolean }> = ({
  children,
  done,
}) => (
  <Bubble who="assistant" style={{ width: "100%", maxWidth: "100%" }}>
    <div style={{ display: "flex", alignItems: "center", gap: 8, fontWeight: 600, fontSize: 13, marginBottom: 6 }}>
      <span>{done ? "✓ Checks complete" : "⚙ Working on it"}</span>
    </div>
    <div style={{ borderTop: "1px solid #dce7cf", marginTop: 4, paddingTop: 2 }}>{children}</div>
  </Bubble>
);

/** The in-chat payment review card with the explicit confirm/cancel step. */
export const ReviewCard: React.FC<{ confirmed?: boolean }> = ({ confirmed = false }) => (
  <Bubble who="assistant" style={{ width: "100%", maxWidth: "100%" }}>
    <div style={{ display: "flex", alignItems: "center", gap: 6, fontWeight: 600, fontSize: 13, marginBottom: 8 }}>
      ✓ Ready to review
    </div>
    <div style={{ background: "#fff", margin: 0, padding: 14, borderRadius: 9, color: "#173c32" }}>
      <dl style={{ margin: 0 }}>
        <dt style={{ color: "#577162", fontSize: 12 }}>To</dt>
        <dd style={{ margin: 0, fontWeight: 600, fontSize: 14, fontVariantNumeric: "tabular-nums" }}>
          Lumière Électricité
        </dd>
        <dt style={{ color: "#577162", fontSize: 12, marginTop: 6 }}>IBAN</dt>
        <dd style={{ margin: 0, fontWeight: 600, fontSize: 13, fontFamily: "ui-monospace, Menlo, monospace" }}>
          FR76 3000 4019 0500 0010 7020 541
        </dd>
        <dt style={{ color: "#577162", fontSize: 12, marginTop: 6 }}>Amount</dt>
        <dd style={{ margin: 0, fontWeight: 600, fontSize: 21, fontVariantNumeric: "tabular-nums" }}>€248.00</dd>
      </dl>
    </div>
    <div style={{ display: "flex", gap: 8, margin: "12px 0 0" }}>
      <div
        style={{
          flex: 1,
          minHeight: 40,
          display: "grid",
          placeItems: "center",
          borderRadius: 9,
          fontSize: 14,
          fontWeight: 600,
          background: confirmed ? "#0b7a4a" : color.green,
          color: "#fff",
          transition: "none",
        }}
      >
        {confirmed ? "✓ Payment sent" : "Confirm & pay"}
      </div>
      <div
        style={{
          flex: 1,
          minHeight: 40,
          display: "grid",
          placeItems: "center",
          borderRadius: 9,
          fontSize: 14,
          fontWeight: 600,
          background: "#fff",
          color: "#254239",
          border: "1px solid #dfe5dc",
        }}
      >
        Not now
      </div>
    </div>
  </Bubble>
);
