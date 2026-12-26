const MARK_DRAW = {
  radiusPx: 6,
  selectedRadiusPx: 8,
  strokePx: 2,
  selectedStrokePx: 3,
  fillAlpha: 0.38,
  dimAlpha: 0.22,
  triangleBase: 0.72,
} as const;

/** Draws one overlay mark in the series colour and the printed sign shape. */
export class FigureMarkDraw {
  static readonly dimAlpha = MARK_DRAW.dimAlpha;

  static draw(
    ctx: CanvasRenderingContext2D,
    x: number,
    y: number,
    shape: string,
    color: string,
    selected: boolean,
    dimmed = false,
  ): void {
    const radius = selected ? MARK_DRAW.selectedRadiusPx : MARK_DRAW.radiusPx;
    ctx.save();
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = selected ? MARK_DRAW.selectedStrokePx : MARK_DRAW.strokePx;
    ctx.lineJoin = 'round';
    ctx.lineCap = 'round';
    ctx.globalAlpha = dimmed ? MARK_DRAW.dimAlpha : 1;
    this.path(ctx, x, y, radius, shape);
    if (this.filled(shape)) {
      ctx.globalAlpha = dimmed ? MARK_DRAW.dimAlpha * MARK_DRAW.fillAlpha : MARK_DRAW.fillAlpha;
      ctx.fill();
      ctx.globalAlpha = dimmed ? MARK_DRAW.dimAlpha : 1;
    }
    ctx.stroke();
    ctx.restore();
  }

  private static filled(shape: string): boolean {
    return (
      shape === 'filled_circle' ||
      shape === 'filled_square' ||
      shape === 'filled_triangle' ||
      shape === 'filled_inverted_triangle'
    );
  }

  private static path(
    ctx: CanvasRenderingContext2D,
    x: number,
    y: number,
    radius: number,
    shape: string,
  ): void {
    ctx.beginPath();
    if (shape === 'plus') {
      ctx.moveTo(x - radius, y);
      ctx.lineTo(x + radius, y);
      ctx.moveTo(x, y - radius);
      ctx.lineTo(x, y + radius);
      return;
    }
    if (shape === 'other' || shape === 'cross') {
      ctx.moveTo(x - radius, y - radius);
      ctx.lineTo(x + radius, y + radius);
      ctx.moveTo(x + radius, y - radius);
      ctx.lineTo(x - radius, y + radius);
      return;
    }
    if (shape === 'open_square' || shape === 'filled_square') {
      ctx.rect(x - radius, y - radius, radius * 2, radius * 2);
      return;
    }
    if (shape === 'open_triangle' || shape === 'filled_triangle') {
      this.triangle(ctx, x, y, radius, true);
      return;
    }
    if (shape === 'open_inverted_triangle' || shape === 'filled_inverted_triangle') {
      this.triangle(ctx, x, y, radius, false);
      return;
    }
    ctx.arc(x, y, radius, 0, Math.PI * 2);
  }

  private static triangle(
    ctx: CanvasRenderingContext2D,
    x: number,
    y: number,
    radius: number,
    pointUp: boolean,
  ): void {
    const tip = pointUp ? -radius : radius;
    const base = pointUp ? radius * MARK_DRAW.triangleBase : -radius * MARK_DRAW.triangleBase;
    ctx.moveTo(x, y + tip);
    ctx.lineTo(x + radius, y + base);
    ctx.lineTo(x - radius, y + base);
    ctx.closePath();
  }
}
