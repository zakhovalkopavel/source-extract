import { useEffect, useRef, useState } from 'react';
import { seClient } from '../../shared/api/se-client';
import { figurePointerLines } from './figure-axis-reading';
import { FigureMarkDraw } from './figure-mark-draw';
import {
  FIGURE_SERIES_COLORS,
  type FigureCurve,
  type FigureMark,
  type FigureSeries,
  type FigureTool,
} from './figure-types';

type Props = {
  imageUrl: string;
  isolateUrl?: string;
  showIsolate?: boolean;
  marks: FigureMark[];
  curves: FigureCurve[];
  series: FigureSeries[];
  selectedIds: string[];
  selectedCurveId: string | null;
  highlightSeriesId: string | null;
  seedWaypoints: Array<{ x: number; y: number }>;
  tool: FigureTool;
  xTicks?: number[][];
  yTicks?: number[][];
  logX?: boolean;
  logY?: boolean;
  xName?: string;
  yName?: string;
  onSelect: (markIds: string[], curveId: string | null) => void;
  onMove: (markId: string, xPage: number, yPage: number) => void;
  onAdd: (xPage: number, yPage: number) => void;
  onDelete: (markId: string) => void;
  onSeedPoint: (xPage: number, yPage: number) => void;
};

type View = { scale: number; offsetX: number; offsetY: number };
type Marquee = { x0: number; y0: number; x1: number; y1: number };

const HIT_PX = 10;
const DRAG_THRESHOLD_PX = 3;

export function FigureCanvas(props: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const imageRef = useRef<HTMLImageElement | null>(null);
  const viewRef = useRef<View>({ scale: 1, offsetX: 0, offsetY: 0 });
  const dragRef = useRef<{
    markId: string | null;
    pan: boolean;
    marquee: boolean;
    lastX: number;
    lastY: number;
    startX: number;
    startY: number;
    moved: boolean;
    preview: { xPage: number; yPage: number } | null;
  } | null>(null);
  const marqueeRef = useRef<Marquee | null>(null);
  const propsRef = useRef(props);
  const spaceRef = useRef(false);
  const [ready, setReady] = useState(0);
  const [tip, setTip] = useState<{ x: number; y: number; lines: string[] } | null>(null);
  propsRef.current = props;

  useEffect(() => {
    let objectUrl = '';
    let cancelled = false;
    const url = props.showIsolate && props.isolateUrl ? props.isolateUrl : props.imageUrl;
    const path = url.replace(/^\/api\/v1\//, '');
    void seClient.get(path, { responseType: 'blob' }).then(async (res) => {
      if (cancelled) return;
      objectUrl = URL.createObjectURL(res.data as Blob);
      const img = new Image();
      await new Promise<void>((resolve, reject) => {
        img.onload = () => resolve();
        img.onerror = () => reject(new Error('figure image failed'));
        img.src = objectUrl;
      });
      if (cancelled) return;
      imageRef.current = img;
      fitView();
      setReady((n) => n + 1);
    });
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [props.imageUrl, props.isolateUrl, props.showIsolate]);

  useEffect(() => {
    draw();
  }, [
    props.marks,
    props.curves,
    props.selectedIds,
    props.selectedCurveId,
    props.highlightSeriesId,
    props.seedWaypoints,
    ready,
    props.series,
  ]);

  useEffect(() => {
    const down = (event: KeyboardEvent) => {
      if (event.code === 'Space') spaceRef.current = true;
    };
    const up = (event: KeyboardEvent) => {
      if (event.code === 'Space') spaceRef.current = false;
    };
    window.addEventListener('keydown', down);
    window.addEventListener('keyup', up);
    return () => {
      window.removeEventListener('keydown', down);
      window.removeEventListener('keyup', up);
    };
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const onWheelNative = (event: WheelEvent) => {
      event.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const view = viewRef.current;
      const factor = event.deltaY < 0 ? 1.15 : 1 / 1.15;
      const next = Math.min(12, Math.max(0.1, view.scale * factor));
      const cx = event.clientX - rect.left;
      const cy = event.clientY - rect.top;
      viewRef.current = {
        scale: next,
        offsetX: cx - ((cx - view.offsetX) / view.scale) * next,
        offsetY: cy - ((cy - view.offsetY) / view.scale) * next,
      };
      draw();
    };
    canvas.addEventListener('wheel', onWheelNative, { passive: false });
    const observer = new ResizeObserver(() => draw());
    observer.observe(canvas);
    return () => {
      canvas.removeEventListener('wheel', onWheelNative);
      observer.disconnect();
    };
  }, [ready]);

  function fitView() {
    const canvas = canvasRef.current;
    const img = imageRef.current;
    if (!canvas || !img || canvas.clientWidth === 0) return;
    const scale = Math.min(canvas.clientWidth / img.width, canvas.clientHeight / img.height);
    viewRef.current = {
      scale,
      offsetX: (canvas.clientWidth - img.width * scale) / 2,
      offsetY: (canvas.clientHeight - img.height * scale) / 2,
    };
  }

  function colorOf(seriesId: string | null | undefined) {
    const index = Math.max(
      0,
      propsRef.current.series.findIndex((item) => item.id === seriesId),
    );
    return FIGURE_SERIES_COLORS[index % FIGURE_SERIES_COLORS.length];
  }

  function shapeOf(seriesId: string | null | undefined) {
    const match = propsRef.current.series.find((item) => item.id === seriesId);
    return match?.shape ?? 'open_circle';
  }

  function draw() {
    const canvas = canvasRef.current;
    const img = imageRef.current;
    if (!canvas || !img) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.max(1, Math.floor(canvas.clientWidth * ratio));
    canvas.height = Math.max(1, Math.floor(canvas.clientHeight * ratio));
    ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    ctx.fillStyle = '#f4f1ea';
    ctx.fillRect(0, 0, canvas.clientWidth, canvas.clientHeight);
    const view = viewRef.current;
    ctx.drawImage(img, view.offsetX, view.offsetY, img.width * view.scale, img.height * view.scale);
    const current = propsRef.current;
    for (const curve of current.curves) {
      if (curve.points.length < 2) continue;
      ctx.beginPath();
      curve.points.forEach((point, index) => {
        const x = view.offsetX + (point.xPage + 0.5) * view.scale;
        const y = view.offsetY + (point.yPage + 0.5) * view.scale;
        if (index === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.strokeStyle = colorOf(curve.series);
      ctx.globalAlpha =
        current.highlightSeriesId && curve.series !== current.highlightSeriesId
          ? FigureMarkDraw.dimAlpha
          : 1;
      ctx.lineWidth = curve.id === current.selectedCurveId ? 3 : 2;
      ctx.setLineDash(dashOf(curve.style));
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.globalAlpha = 1;
    }
    const preview = dragRef.current?.preview;
    const previewId = dragRef.current?.markId;
    for (const mark of current.marks) {
      const xPage = preview && mark.id === previewId ? preview.xPage : mark.xPage;
      const yPage = preview && mark.id === previewId ? preview.yPage : mark.yPage;
      const x = view.offsetX + (xPage + 0.5) * view.scale;
      const y = view.offsetY + (yPage + 0.5) * view.scale;
      const selected = current.selectedIds.includes(mark.id);
      const highlighted = current.highlightSeriesId === mark.series;
      const dimmed = Boolean(current.highlightSeriesId) && !highlighted && !selected;
      FigureMarkDraw.draw(
        ctx,
        x,
        y,
        shapeOf(mark.series),
        colorOf(mark.series),
        selected || highlighted,
        dimmed,
      );
    }
    if (current.seedWaypoints.length) {
      ctx.beginPath();
      current.seedWaypoints.forEach((point, index) => {
        const x = view.offsetX + (point.x + 0.5) * view.scale;
        const y = view.offsetY + (point.y + 0.5) * view.scale;
        if (index === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      });
      ctx.strokeStyle = '#111';
      ctx.setLineDash([4, 3]);
      ctx.stroke();
      ctx.setLineDash([]);
    }
    const box = marqueeRef.current;
    if (box) {
      const x = view.offsetX + Math.min(box.x0, box.x1) * view.scale;
      const y = view.offsetY + Math.min(box.y0, box.y1) * view.scale;
      ctx.strokeStyle = '#111';
      ctx.strokeRect(x, y, Math.abs(box.x1 - box.x0) * view.scale, Math.abs(box.y1 - box.y0) * view.scale);
    }
  }

  function pagePoint(clientX: number, clientY: number): { x: number; y: number } | null {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const view = viewRef.current;
    return {
      x: (clientX - rect.left - view.offsetX) / view.scale - 0.5,
      y: (clientY - rect.top - view.offsetY) / view.scale - 0.5,
    };
  }

  function hitMark(clientX: number, clientY: number): FigureMark | null {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const view = viewRef.current;
    const sx = clientX - rect.left;
    const sy = clientY - rect.top;
    let best: FigureMark | null = null;
    let bestDist = HIT_PX;
    for (const mark of propsRef.current.marks) {
      const x = view.offsetX + (mark.xPage + 0.5) * view.scale;
      const y = view.offsetY + (mark.yPage + 0.5) * view.scale;
      const dist = Math.hypot(sx - x, sy - y);
      if (dist <= bestDist) {
        best = mark;
        bestDist = dist;
      }
    }
    return best;
  }

  function hitCurve(clientX: number, clientY: number): FigureCurve | null {
    const canvas = canvasRef.current;
    if (!canvas) return null;
    const rect = canvas.getBoundingClientRect();
    const view = viewRef.current;
    const sx = clientX - rect.left;
    const sy = clientY - rect.top;
    let best: FigureCurve | null = null;
    let bestDist = HIT_PX;
    for (const curve of propsRef.current.curves) {
      for (const point of curve.points) {
        const x = view.offsetX + (point.xPage + 0.5) * view.scale;
        const y = view.offsetY + (point.yPage + 0.5) * view.scale;
        const dist = Math.hypot(sx - x, sy - y);
        if (dist <= bestDist) {
          best = curve;
          bestDist = dist;
        }
      }
    }
    return best;
  }

  return (
    <div style={{ position: 'relative', width: '100%', height: '100%' }}>
      <canvas
        ref={canvasRef}
        style={{
          width: '100%',
          height: '100%',
          display: 'block',
          cursor: props.tool === 'move' ? 'grab' : 'crosshair',
          touchAction: 'none',
        }}
        onPointerDown={(event) => {
          if (event.button !== 0 && event.button !== 1) return;
          const point = pagePoint(event.clientX, event.clientY);
          const hit = hitMark(event.clientX, event.clientY);
          const wantPan = event.button === 1 || spaceRef.current || event.altKey;
          if (wantPan) {
            event.preventDefault();
            dragRef.current = {
              markId: null,
              pan: true,
              marquee: false,
              lastX: event.clientX,
              lastY: event.clientY,
              startX: event.clientX,
              startY: event.clientY,
              moved: false,
              preview: null,
            };
            event.currentTarget.setPointerCapture(event.pointerId);
            return;
          }
          if (propsRef.current.tool === 'seed' && point) {
            propsRef.current.onSeedPoint(point.x, point.y);
            return;
          }
          if (propsRef.current.tool === 'add' && point) {
            propsRef.current.onAdd(point.x, point.y);
            return;
          }
          if (propsRef.current.tool === 'delete' && hit) {
            propsRef.current.onSelect([hit.id], null);
            propsRef.current.onDelete(hit.id);
            return;
          }
          if (hit) {
            const additive = event.ctrlKey || event.metaKey || event.shiftKey;
            const next = additive
              ? Array.from(new Set([...propsRef.current.selectedIds, hit.id]))
              : [hit.id];
            propsRef.current.onSelect(next, null);
            dragRef.current = {
              markId:
                propsRef.current.tool === 'move' || propsRef.current.tool === 'select'
                  ? hit.id
                  : null,
              pan: false,
              marquee: false,
              lastX: event.clientX,
              lastY: event.clientY,
              startX: event.clientX,
              startY: event.clientY,
              moved: false,
              preview: null,
            };
          } else {
            const curve = hitCurve(event.clientX, event.clientY);
            if (curve) {
              propsRef.current.onSelect([], curve.id);
            } else if (
              propsRef.current.tool === 'select' &&
              !spaceRef.current &&
              event.button === 0 &&
              point
            ) {
              marqueeRef.current = { x0: point.x, y0: point.y, x1: point.x, y1: point.y };
              dragRef.current = {
                markId: null,
                pan: false,
                marquee: true,
                lastX: event.clientX,
                lastY: event.clientY,
                startX: event.clientX,
                startY: event.clientY,
                moved: false,
                preview: null,
              };
            } else {
              propsRef.current.onSelect([], null);
              dragRef.current = {
                markId: null,
                pan: true,
                marquee: false,
                lastX: event.clientX,
                lastY: event.clientY,
                startX: event.clientX,
                startY: event.clientY,
                moved: false,
                preview: null,
              };
            }
          }
          event.currentTarget.setPointerCapture(event.pointerId);
        }}
        onPointerMove={(event) => {
          const point = pagePoint(event.clientX, event.clientY);
          if (point) {
            const current = propsRef.current;
            setTip({
              x: event.clientX,
              y: event.clientY,
              lines: figurePointerLines(
                point.x,
                point.y,
                current.xTicks,
                current.yTicks,
                current.logX,
                current.logY,
                current.xName,
                current.yName,
              ),
            });
          }
          const drag = dragRef.current;
          if (!drag) return;
          if (drag.pan) {
            viewRef.current = {
              ...viewRef.current,
              offsetX: viewRef.current.offsetX + event.clientX - drag.lastX,
              offsetY: viewRef.current.offsetY + event.clientY - drag.lastY,
            };
            drag.lastX = event.clientX;
            drag.lastY = event.clientY;
            draw();
            return;
          }
          if (drag.marquee && point && marqueeRef.current) {
            marqueeRef.current = { ...marqueeRef.current, x1: point.x, y1: point.y };
            draw();
            return;
          }
          if (!drag.markId) return;
          const dist = Math.hypot(event.clientX - drag.startX, event.clientY - drag.startY);
          if (dist < DRAG_THRESHOLD_PX) return;
          if (!point) return;
          drag.moved = true;
          drag.preview = { xPage: point.x, yPage: point.y };
          draw();
        }}
        onPointerUp={() => {
          const drag = dragRef.current;
          dragRef.current = null;
          if (drag?.marquee && marqueeRef.current) {
            const box = marqueeRef.current;
            marqueeRef.current = null;
            const left = Math.min(box.x0, box.x1);
            const right = Math.max(box.x0, box.x1);
            const top = Math.min(box.y0, box.y1);
            const bottom = Math.max(box.y0, box.y1);
            if (right - left < 3 && bottom - top < 3) {
              propsRef.current.onSelect([], null);
            } else {
              const ids = propsRef.current.marks
                .filter(
                  (mark) =>
                    mark.xPage >= left &&
                    mark.xPage <= right &&
                    mark.yPage >= top &&
                    mark.yPage <= bottom,
                )
                .map((mark) => mark.id);
              propsRef.current.onSelect(ids, null);
            }
            draw();
            return;
          }
          if (drag?.markId && drag.moved && drag.preview) {
            propsRef.current.onMove(drag.markId, drag.preview.xPage, drag.preview.yPage);
          } else {
            draw();
          }
        }}
        onPointerLeave={() => setTip(null)}
      />
      {tip && (
        <div
          style={{
            position: 'fixed',
            left: tip.x + 12,
            top: tip.y + 12,
            background: 'rgba(20,20,20,0.88)',
            color: '#fff',
            padding: '4px 8px',
            fontSize: 12,
            pointerEvents: 'none',
            zIndex: 20,
            whiteSpace: 'nowrap',
          }}
        >
          {tip.lines.map((line) => (
            <div key={line}>{line}</div>
          ))}
        </div>
      )}
    </div>
  );
}

function dashOf(style: string): number[] {
  if (style === 'dashed') return [10, 6];
  if (style === 'dotted') return [2, 4];
  if (style === 'dash_dot') return [10, 4, 2, 4];
  return [];
}
