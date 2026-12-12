import React from "react";
import { color, serif, sans } from "../theme";

/** The dark-green account card from the dashboard overview. Fictional demo data. */
export const BalanceCard: React.FC<{
  amount?: string;
  iban?: string;
  width?: number;
}> = ({
  amount = "€4,820.50",
  iban = "FR76 3000 1007 6400 0000 0000 142",
  width = 560,
}) => (
  <div
    style={{
      position: "relative",
      overflow: "hidden",
      background: "linear-gradient(125deg,#104e40,#073e34)",
      color: color.cardText,
      borderRadius: 18,
      padding: "34px 38px",
      width,
      minHeight: 320,
      fontFamily: sans,
      boxShadow: "0 30px 60px rgba(13,55,45,0.28)",
    }}
  >
    {/* decorative arcs */}
    <div style={{ position: "absolute", right: -50, top: 78, transform: "rotate(-22deg)" }}>
      {[0, 30, 60].map((r) => (
        <i
          key={r}
          style={{
            width: 190,
            height: 268,
            borderRadius: 90,
            border: "1px solid rgba(113,154,103,0.28)",
            display: "block",
            position: "absolute",
            top: 0,
            right: r,
          }}
        />
      ))}
    </div>

    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", position: "relative", zIndex: 1 }}>
      <span style={{ display: "flex", alignItems: "center", gap: 9, fontSize: 12, letterSpacing: "1.9px", color: "#d0dfc3" }}>
        <span style={{ width: 7, height: 7, borderRadius: "50%", background: "#a6c38c" }} />
        EVERYDAY ACCOUNT
      </span>
      <span
        style={{
          border: "1px solid rgba(167,190,152,0.44)",
          borderRadius: 20,
          fontSize: 12,
          letterSpacing: "0.5px",
          padding: "6px 14px",
        }}
      >
        Standard
      </span>
    </div>

    <span style={{ display: "block", color: color.cardMuted, fontSize: 15, marginTop: 40, position: "relative", zIndex: 1 }}>
      Available balance
    </span>
    <h2
      style={{
        fontFamily: serif,
        fontSize: 64,
        fontWeight: 400,
        letterSpacing: "-2.5px",
        margin: "10px 0 14px",
        position: "relative",
        zIndex: 1,
        fontVariantNumeric: "tabular-nums",
      }}
    >
      {amount}
    </h2>
    <div
      style={{
        display: "flex",
        alignItems: "center",
        gap: 10,
        color: "#b1c8b3",
        fontSize: 15,
        letterSpacing: "1px",
        fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
        position: "relative",
        zIndex: 1,
      }}
    >
      {iban}
    </div>

    <footer
      style={{
        borderTop: "1px solid rgba(158,191,162,0.22)",
        marginTop: 26,
        paddingTop: 18,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        fontSize: 13,
        position: "relative",
        zIndex: 1,
        color: "#e0e8d6",
      }}
    >
      <span style={{ display: "flex", alignItems: "center", gap: 7 }}>
        <span style={{ width: 6, height: 6, borderRadius: "50%", background: "#7d9d5a" }} />
        Virtual banking · Simulated funds
      </span>
      <span style={{ letterSpacing: "1.5px" }}>RAKSHA</span>
    </footer>
  </div>
);
