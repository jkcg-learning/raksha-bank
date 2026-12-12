import React from "react";
import { color, sans } from "../theme";

/** Small uppercase label with a dot, matching the app's .eyebrow. */
export const Eyebrow: React.FC<{ children: React.ReactNode; light?: boolean }> = ({
  children,
  light = false,
}) => (
  <div
    style={{
      display: "flex",
      alignItems: "center",
      gap: 8,
      fontFamily: sans,
      fontSize: 15,
      lineHeight: 1.5,
      letterSpacing: "2.4px",
      fontWeight: 650,
      color: light ? "#b4c7a6" : "#687b70",
    }}
  >
    <span
      style={{
        width: 9,
        height: 9,
        borderRadius: "50%",
        background: light ? "#a6c38c" : "#a6c38c",
      }}
    />
    {children}
  </div>
);

/** A clean browser chrome that frames a product screen and shows the live URL. */
export const BrowserFrame: React.FC<{
  url?: string;
  children: React.ReactNode;
  width: number;
}> = ({ url = "raksha-bank-production.up.railway.app", children, width }) => (
  <div
    style={{
      width,
      borderRadius: 20,
      overflow: "hidden",
      background: "#fff",
      border: `1px solid ${color.line}`,
      boxShadow: "0 40px 90px rgba(20,60,45,0.18), 0 8px 24px rgba(20,60,45,0.08)",
      fontFamily: sans,
    }}
  >
    <div
      style={{
        height: 52,
        display: "flex",
        alignItems: "center",
        gap: 16,
        padding: "0 22px",
        background: "#eef1ea",
        borderBottom: `1px solid ${color.line}`,
      }}
    >
      <div style={{ display: "flex", gap: 8 }}>
        {["#e0675f", "#e8b54a", "#5bb961"].map((c) => (
          <span key={c} style={{ width: 13, height: 13, borderRadius: "50%", background: c }} />
        ))}
      </div>
      <div
        style={{
          flex: 1,
          height: 30,
          borderRadius: 8,
          background: "#fff",
          border: `1px solid ${color.line}`,
          display: "flex",
          alignItems: "center",
          gap: 9,
          padding: "0 14px",
          fontSize: 14,
          color: "#5d6b62",
          letterSpacing: "0.1px",
        }}
      >
        <span style={{ color: color.green2 }}>🔒</span>
        {url}
      </div>
    </div>
    {children}
  </div>
);
