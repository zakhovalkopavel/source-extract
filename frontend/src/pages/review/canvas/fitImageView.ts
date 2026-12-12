import type { Point2 } from '../types';

const MIN_SCALE = 0.08;
const MAX_SCALE = 5;

/** Scale and offset that place the whole scan inside the canvas. */
export function fitImageView(
  canvasWidth: number,
  canvasHeight: number,
  imageWidth: number,
  imageHeight: number,
  pad: number,
): { scale: number; offset: Point2 } {
  const width = Math.max(1, imageWidth);
  const height = Math.max(1, imageHeight);
  const raw = Math.min((canvasWidth - pad * 2) / width, (canvasHeight - pad * 2) / height);
  const scale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, raw));
  return {
    scale,
    offset: [(canvasWidth - width * scale) / 2, (canvasHeight - height * scale) / 2],
  };
}
