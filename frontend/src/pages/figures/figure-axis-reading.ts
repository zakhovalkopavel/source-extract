type Tick = number[];

function pair(ticks: Tick[], pixel: number): [Tick, Tick] {
  const ordered = [...ticks].sort((a, b) => a[0] - b[0]);
  if (pixel <= ordered[0][0]) return [ordered[0], ordered[1]];
  if (pixel >= ordered[ordered.length - 1][0]) {
    return [ordered[ordered.length - 2], ordered[ordered.length - 1]];
  }
  for (let i = 0; i < ordered.length - 1; i += 1) {
    if (pixel >= ordered[i][0] && pixel <= ordered[i + 1][0]) {
      return [ordered[i], ordered[i + 1]];
    }
  }
  return [ordered[0], ordered[1]];
}

function valueAt(ticks: Tick[] | undefined, pixel: number, logarithmic: boolean): number | null {
  if (!ticks || ticks.length < 2) return null;
  const [left, right] = pair(ticks, pixel);
  const span = right[0] - left[0];
  if (span === 0) return left[1];
  const fraction = (pixel - left[0]) / span;
  if (logarithmic) {
    if (left[1] <= 0 || right[1] <= 0) return null;
    return Math.exp(Math.log(left[1]) + fraction * (Math.log(right[1]) - Math.log(left[1])));
  }
  return left[1] + fraction * (right[1] - left[1]);
}

export function figurePointerLines(
  xPage: number,
  yPage: number,
  xTicks: number[][] | undefined,
  yTicks: number[][] | undefined,
  logX: boolean | undefined,
  logY: boolean | undefined,
  xName: string | undefined,
  yName: string | undefined,
): string[] {
  const lines = [`pixel ${xPage.toFixed(1)}, ${yPage.toFixed(1)}`];
  const xValue = valueAt(xTicks, xPage, Boolean(logX));
  const yValue = valueAt(yTicks, yPage, Boolean(logY));
  if (xValue != null) lines.push(`${xName || 'x'} ${xValue.toPrecision(5)}`);
  if (yValue != null) lines.push(`${yName || 'y'} ${yValue.toPrecision(5)}`);
  return lines;
}
