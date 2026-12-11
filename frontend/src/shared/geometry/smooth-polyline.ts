/** Shape-preserving cubic Hermite smoothing (parity with review/retrace_smooth.py). */

export type Point2 = [number, number];

function chordParameters(pts: Point2[]): number[] {
  const s = [0];
  for (let i = 1; i < pts.length; i++) {
    const dx = pts[i][0] - pts[i - 1][0];
    const dy = pts[i][1] - pts[i - 1][1];
    s.push(s[i - 1] + Math.hypot(dx, dy));
  }
  return s;
}

/** Fritsch–Carlson / Brodlie monotone slopes — no new extrema between knots. */
function fritschCarlsonSlopes(s: number[], v: number[]): number[] {
  const n = v.length;
  if (n < 2) return Array(n).fill(0);
  const delta: number[] = [];
  for (let i = 0; i < n - 1; i++) {
    const h = s[i + 1] - s[i];
    delta.push(Math.abs(h) < 1e-15 ? 0 : (v[i + 1] - v[i]) / h);
  }
  const m = Array(n).fill(0);
  m[0] = delta[0];
  m[n - 1] = delta[n - 2];
  for (let i = 1; i < n - 1; i++) {
    if (delta[i - 1] * delta[i] <= 0) {
      m[i] = 0;
    } else {
      const w1 = 2 * (s[i + 1] - s[i]) + (s[i] - s[i - 1]);
      const w2 = s[i + 1] - s[i] + 2 * (s[i] - s[i - 1]);
      m[i] = (w1 + w2) / (w1 / delta[i - 1] + w2 / delta[i]);
    }
  }
  for (let i = 0; i < n - 1; i++) {
    if (Math.abs(delta[i]) < 1e-15) {
      m[i] = 0;
      m[i + 1] = 0;
      continue;
    }
    const alpha = m[i] / delta[i];
    const beta = m[i + 1] / delta[i];
    const tau = alpha * alpha + beta * beta;
    if (tau > 9) {
      const scale = 3 / Math.sqrt(tau);
      m[i] = scale * alpha * delta[i];
      m[i + 1] = scale * beta * delta[i];
    }
  }
  return m;
}

function hermiteCubic(
  v0: number,
  v1: number,
  m0: number,
  m1: number,
  h: number,
  t: number,
): number {
  const t2 = t * t;
  const t3 = t2 * t;
  const h00 = 2 * t3 - 3 * t2 + 1;
  const h10 = t3 - 2 * t2 + t;
  const h01 = -2 * t3 + 3 * t2;
  const h11 = t3 - t2;
  return h00 * v0 + h10 * h * m0 + h01 * v1 + h11 * h * m1;
}

/**
 * Dense image-space polyline through waypoints (cubic Hermite, degree ≤ 3).
 * 2 points → samples along the chord. Matches backend ``smooth_image_polyline``.
 */
export function smoothImagePolyline(
  imageWaypoints: Point2[],
  samplesPerSegment = 24,
): Point2[] {
  const pts = imageWaypoints.map((p) => [Number(p[0]), Number(p[1])] as Point2);
  if (pts.length < 2) return pts.map((p) => [...p] as Point2);
  if (pts.length === 2) {
    const [a, b] = pts;
    const n = Math.max(16, samplesPerSegment);
    const out: Point2[] = [];
    for (let i = 0; i < n; i++) {
      const t = i / (n - 1);
      out.push([(1 - t) * a[0] + t * b[0], (1 - t) * a[1] + t * b[1]]);
    }
    return out;
  }

  const s = chordParameters(pts);
  const xs = pts.map((p) => p[0]);
  const ys = pts.map((p) => p[1]);
  const mx = fritschCarlsonSlopes(s, xs);
  const my = fritschCarlsonSlopes(s, ys);
  const dense: Point2[] = [[xs[0], ys[0]]];
  const nSeg = Math.max(8, samplesPerSegment);
  for (let i = 0; i < pts.length - 1; i++) {
    const h = s[i + 1] - s[i];
    if (h < 1e-15) continue;
    for (let k = 1; k <= nSeg; k++) {
      const t = k / nSeg;
      dense.push([
        hermiteCubic(xs[i], xs[i + 1], mx[i], mx[i + 1], h, t),
        hermiteCubic(ys[i], ys[i + 1], my[i], my[i + 1], h, t),
      ]);
    }
  }
  return dense;
}
