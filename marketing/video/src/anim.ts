import { interpolate, spring } from "remotion";

/** Fade + rise entrance driven by the current frame. */
export const fadeUp = (
  frame: number,
  fps: number,
  delay = 0,
  distance = 28,
): React.CSSProperties => {
  const s = spring({ frame: frame - delay, fps, config: { damping: 200, mass: 0.7 } });
  return {
    opacity: interpolate(s, [0, 1], [0, 1]),
    transform: `translateY(${interpolate(s, [0, 1], [distance, 0])}px)`,
  };
};

/** Simple opacity fade-in at a delay (in frames). */
export const fadeIn = (frame: number, delay = 0, over = 12): number =>
  interpolate(frame - delay, [0, over], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
