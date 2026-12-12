import React from "react";
import { ShotScene } from "./ShotScene";

/** The real dashboard — slow zoom toward the balance card. */
export const Dashboard: React.FC = () => (
  <ShotScene src="shots/dashboard.png" vo="vo/dashboard.mp3" originX={50} originY={34} startScale={1.0} endScale={1.09} />
);
