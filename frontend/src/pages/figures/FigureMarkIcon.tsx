import { useEffect, useRef } from 'react';
import { FigureMarkDraw } from './figure-mark-draw';

const ICON_PX = 18;

type Props = {
  shape: string;
  color: string;
};

export function FigureMarkIcon({ shape, color }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.floor(ICON_PX * ratio);
    canvas.height = Math.floor(ICON_PX * ratio);
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.clearRect(0, 0, ICON_PX, ICON_PX);
    FigureMarkDraw.draw(ctx, ICON_PX / 2, ICON_PX / 2, shape, color, false);
  }, [shape, color]);

  return (
    <canvas
      ref={canvasRef}
      width={ICON_PX}
      height={ICON_PX}
      style={{ width: ICON_PX, height: ICON_PX, flexShrink: 0 }}
    />
  );
}
