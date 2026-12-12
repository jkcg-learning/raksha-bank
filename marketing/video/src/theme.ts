/**
 * Design tokens copied verbatim from the Raksha Bank frontend
 * (frontend/src/styles.css) so the video matches the real product UI.
 */
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import { loadFont as loadGelasio } from "@remotion/google-fonts/Gelasio";

// Inter is the app body face. Gelasio is metric-compatible with Georgia,
// which the app uses for its serif display headings. Only the latin subset and
// the weights actually used are loaded, so renders stay fast and deterministic.
export const inter = loadInter("normal", {
  subsets: ["latin"],
  weights: ["400", "500", "600", "700"],
});
export const gelasio = loadGelasio("normal", {
  subsets: ["latin"],
  weights: ["400", "600"],
});

export const sans = inter.fontFamily;
export const serif = gelasio.fontFamily;

export const color = {
  green: "#073e34",
  green2: "#145847",
  greenDeep: "#0b4638",
  lime: "#ddebba",
  limeSoft: "#e8f0d7",
  muted: "#75817b",
  line: "#e6e9e2",
  cream: "#f6f7f1",
  bg: "#fafbf5",
  ink: "#142d2a",
  inkSoft: "#163f34",
  serifAccent: "#52785e",
  cardText: "#f5f8ee",
  cardMuted: "#abc5b2",
  incoming: "#34805a",
} as const;

export const FPS = 30;
export const WIDTH = 1920;
export const HEIGHT = 1080;
