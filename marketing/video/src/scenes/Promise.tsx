import React from "react";
import { ShotScene } from "./ShotScene";

/** The real landing page — slow pan across the hero. */
export const Promise: React.FC = () => (
  <ShotScene src="shots/landing.png" vo="vo/promise.mp3" originX={50} originY={20} startScale={1.0} endScale={1.07} />
);
