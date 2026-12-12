import React from "react";
import { ShotScene } from "./ShotScene";

/** The real transfer review — zoom toward the confirm card. */
export const Confirm: React.FC = () => (
  <ShotScene src="shots/transfer-review.png" vo="vo/confirm.mp3" originX={46} originY={46} startScale={1.0} endScale={1.1} />
);
