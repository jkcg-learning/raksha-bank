import React from "react";
import { color, serif, sans } from "../theme";

/** The Raksha monogram: a rounded green tile with a serif R and a corner tick. */
export const Monogram: React.FC<{ size?: number; light?: boolean }> = ({
  size = 38,
  light = false,
}) => {
  const bg = light ? color.lime : color.green;
  const fg = light ? color.green : color.limeSoft;
  return (
    <div
      style={{
        width: size,
        height: size * 1.08,
        borderRadius: `${size * 0.29}px ${size * 0.29}px ${size * 0.39}px ${size * 0.29}px`,
        display: "grid",
        placeItems: "center",
        position: "relative",
        background: bg,
        color: fg,
        fontFamily: serif,
        fontSize: size * 0.82,
        fontWeight: 600,
        lineHeight: 1,
      }}
    >
      R
      <span
        style={{
          position: "absolute",
          width: size * 0.21,
          height: size * 0.37,
          border: `2px solid ${light ? color.green : "#f5f7ea"}`,
          borderLeft: 0,
          borderBottom: 0,
          right: size * 0.13,
          top: size * 0.21,
          transform: "rotate(15deg)",
        }}
      />
    </div>
  );
};

/** Full lockup: monogram + "Raksha" wordmark + small "Bank". */
export const Brand: React.FC<{ size?: number; light?: boolean }> = ({
  size = 26,
  light = false,
}) => {
  return (
    <div
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 11,
        fontFamily: sans,
        fontSize: size,
        fontWeight: 700,
        letterSpacing: "-1.3px",
        whiteSpace: "nowrap",
        color: light ? "#f3f5e8" : color.green,
      }}
    >
      <Monogram size={size * 1.46} light={light} />
      <span>
        Raksha
        <span style={{ fontSize: size * 0.54, fontWeight: 450, marginLeft: 5, letterSpacing: "-0.3px" }}>
          Bank
        </span>
      </span>
    </div>
  );
};
