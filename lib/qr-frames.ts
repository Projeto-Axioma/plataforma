import type { QRFrame } from "./api.ts";

/** O código que está na vez, `elapsed` segundos depois de os códigos chegarem. */
export function frameAt(frames: QRFrame[], elapsed: number): QRFrame | null {
  let until = 0;
  for (const frame of frames) {
    until += frame.seconds;
    if (elapsed < until) return frame;
  }
  return null;
}
