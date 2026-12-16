import { Box, Typography } from '@mui/material';
import { useCallback, useEffect, useRef, useState } from 'react';
import { seClient } from '../../../shared/api/se-client';
import { mutateReviewSession } from '../../../shared/review/mutate-review-session';
import {
  isPointHit,
  isSeedTool,
  type Hit,
  type Point2,
  type ReviewSession,
  type SelectionInfo,
  type SessionView,
  type ToolMode,
} from '../types';
import { CANVAS_BG, IMAGE_POINT_TOL_PX, type ViewOpacity } from './curveStyles';
import { withDraggedPoint } from './dragPreview';
import { drawSessionView } from './drawView';
import { fitImageView } from './fitImageView';
import {
  connectedFreezingIndexes,
  mergeTargetLabel,
  nearestFreezingSection,
  reviewPointLandmarks,
} from './freezing-curve';
import { diagramPointerLines, diagramPointerReading } from '../diagram-pointer-reading';
import { selectedPointPixel } from './selected-point-id';
import { hitTestView } from './hitTest';
import { selectedPointId } from './selected-point-id';
import {
  collectPointsInRect,
  hitToBatchItem,
  isDeletablePointHit,
  marqueeScreenSize,
  multiKey,
  nextMultiSelection,
  type MarqueeBox,
} from './multiSelect';

const DRAG_THRESHOLD_PX = 4;

type Props = {
  session: ReviewSession;
  tool: ToolMode;
  opacity: ViewOpacity;
  onSession: (s: ReviewSession) => void;
  onStatus: (msg: string) => void;
  onSelectionChange?: (info: SelectionInfo) => void;
  /** Keep curve highlight after Save when join/remap shifts the index. */
  externalCurveIndex?: number | null;
  /** Id / notation for Add invariant (from ToolsRail). */
  invariantDraftId?: string;
  /** Select this invariant when chosen from the off-canvas list. */
  focusInvariantId?: string | null;
  /** Highlight this field when chosen from the Fields list. */
  focusFieldName?: string | null;
  /** Register Delete selected / keyboard handler with the parent. */
  onRegisterDelete?: (fn: () => void) => void;
  /** Register Commit seed handler (Enter / ToolsRail button). */
  onRegisterCommitSeed?: (fn: () => void) => void;
  /** Register Cancel seed handler (clears waypoints). */
  onRegisterCancelSeed?: (fn: () => void) => void;
  /** Session undo (Ctrl+Z when not peeling a seed waypoint). */
  onUndo?: () => void | Promise<void>;
  /** Field / °C for Seed isotherm (from ToolsRail — no window.prompt). */
  seedField?: string;
  seedTemperatureC?: string;
  /** Live waypoint count for the ToolsRail Commit button. */
  onSeedCount?: (n: number) => void;
  /** After a successful seed commit — parent can switch tool / focus the new curve. */
  onSeedCommitted?: (curve: { kind: 'boundary' | 'isotherm' | 'liquidus'; index: number }) => void;
  /** Temperature assigned to the next axis click. */
  axisTemperatureC?: string;
  /** wt% of the x-component on the temperature axis (0 = 100% H2O). */
  axisCompositionWt?: string;
};

function isAdditiveModifier(ev: { ctrlKey: boolean; metaKey: boolean; shiftKey: boolean }): boolean {
  return ev.ctrlKey || ev.metaKey || ev.shiftKey;
}

function formatApiError(e: unknown): string {
  const ax = e as { response?: { data?: { detail?: unknown } }; message?: string };
  const detail = ax.response?.data?.detail;
  if (detail == null) return ax.message || String(e);
  if (typeof detail === 'string') return detail;
  try {
    return JSON.stringify(detail);
  } catch {
    return String(detail);
  }
}

function apiPath(url: string | undefined): string | null {
  if (!url) return null;
  const marker = '/api/v1/';
  const i = url.indexOf(marker);
  if (i >= 0) return url.slice(i + marker.length);
  if (url.startsWith('/review/')) return url.replace(/^\//, '');
  return url.replace(/^\/+/, '');
}

/** Append ``t=`` without breaking an existing query (e.g. ``draftSource=``). */
function withCacheBust(path: string, bust: number): string {
  const sep = path.includes('?') ? '&' : '?';
  return `${path}${sep}t=${bust}`;
}

/**
 * Load a review PNG through ``seClient`` so Bearer auth is applied.
 * Plain ``new Image().src = url`` omits Authorization and 401s on gated routes.
 */
async function loadAuthImage(apiRelativePath: string): Promise<{
  img: HTMLImageElement;
  objectUrl: string;
}> {
  const res = await seClient.get(apiRelativePath, { responseType: 'blob' });
  const objectUrl = URL.createObjectURL(res.data as Blob);
  const img = new Image();
  await new Promise<void>((resolve, reject) => {
    img.onload = () => resolve();
    img.onerror = () => reject(new Error(`Failed to decode image ${apiRelativePath}`));
    img.src = objectUrl;
  });
  return { img, objectUrl };
}

function hitLabel(hit: Hit, components?: string[], view?: SessionView): string {
  if (hit.kind === 'frame') {
    const name = components?.[hit.index];
    return name ? `triangle corner ${name}` : selectedPointId(hit);
  }
  return selectedPointId(hit, view);
}

export function ReviewCanvas({
  session,
  tool,
  opacity,
  onSession,
  onStatus,
  onSelectionChange,
  externalCurveIndex = null,
  invariantDraftId = '',
  focusInvariantId = null,
  focusFieldName = null,
  onRegisterDelete,
  onRegisterCommitSeed,
  onRegisterCancelSeed,
  onUndo,
  seedField = '',
  seedTemperatureC = '1500',
  onSeedCount,
  onSeedCommitted,
  axisTemperatureC = '0',
  axisCompositionWt = '0',
}: Props) {
  const [selectedField, setSelectedField] = useState<string | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const [baseImg, setBaseImg] = useState<HTMLImageElement | null>(null);
  const [liveImg, setLiveImg] = useState<HTMLImageElement | null>(null);
  const [refImg, setRefImg] = useState<HTMLImageElement | null>(null);
  const [scale, setScale] = useState(0.4);
  const [offset, setOffset] = useState<Point2>([16, 16]);
  const [selected, setSelected] = useState<Hit | null>(null);
  const [multi, setMulti] = useState<Hit[]>([]);
  const [marquee, setMarquee] = useState<MarqueeBox | null>(null);
  const [seed, setSeed] = useState<Point2[]>([]);
  /** Live image-space position while dragging a vertex / invariant / node. */
  const [dragPt, setDragPt] = useState<Point2 | null>(null);
  const [pointerTip, setPointerTip] = useState<{
    x: number;
    y: number;
    lines: string[];
    estimated: boolean;
  } | null>(null);
  const pointerTipKey = useRef('');
  const drag = useRef<{ hit: Hit; last: Point2; moved: boolean } | null>(null);
  /** Select-mode: wait for a small pointer move before treating as drag. */
  const dragCandidate = useRef<{ hit: Hit; screen: Point2 } | null>(null);
  const panDrag = useRef<{ last: Point2 } | null>(null);
  const marqueeDrag = useRef<MarqueeBox | null>(null);
  /** Field under a click that may become a marquee — select field only if no drag. */
  const fieldClickCandidate = useRef<string | null>(null);
  const spaceDown = useRef(false);
  const [panning, setPanning] = useState(false);
  const fittedKey = useRef<string | null>(null);
  const bust = useRef(0);
  const objectUrls = useRef<{ base?: string; live?: string; ref?: string }>({});
  const scaleRef = useRef(scale);
  const offsetRef = useRef(offset);
  const multiRef = useRef(multi);
  const selectedRef = useRef(selected);
  const toolRef = useRef(tool);
  const sessionRef = useRef(session);
  const seedFieldRef = useRef(seedField);
  const seedTempRef = useRef(seedTemperatureC);
  scaleRef.current = scale;
  offsetRef.current = offset;
  multiRef.current = multi;
  selectedRef.current = selected;
  toolRef.current = tool;
  sessionRef.current = session;
  seedFieldRef.current = seedField;
  seedTempRef.current = seedTemperatureC;

  const revokeObjectUrl = useCallback((key: 'base' | 'live' | 'ref') => {
    const prev = objectUrls.current[key];
    if (prev) {
      URL.revokeObjectURL(prev);
      delete objectUrls.current[key];
    }
  }, []);

  const reloadImages = useCallback(() => {
    bust.current += 1;
    const gen = bust.current;
    const basePath = withCacheBust(
      apiPath(session.image?.url) || `review/sessions/${session.id}/image`,
      gen,
    );
    const livePath = withCacheBust(
      apiPath(session.image?.liveOverlayUrl) || `review/sessions/${session.id}/overlay.png`,
      gen,
    );
    const refPathRaw = apiPath(session.image?.referenceOverlayUrl || undefined);

    void (async () => {
      try {
        const { img, objectUrl } = await loadAuthImage(basePath);
        if (bust.current !== gen) {
          URL.revokeObjectURL(objectUrl);
          return;
        }
        revokeObjectUrl('base');
        objectUrls.current.base = objectUrl;
        setBaseImg(img);
      } catch {
        // Keep the previous scan on failure — never blank the canvas after a move.
      }
    })();

    if (opacity.live > 0) {
      void (async () => {
        try {
          const { img, objectUrl } = await loadAuthImage(livePath);
          if (bust.current !== gen) {
            URL.revokeObjectURL(objectUrl);
            return;
          }
          revokeObjectUrl('live');
          objectUrls.current.live = objectUrl;
          setLiveImg(img);
        } catch {
          if (bust.current === gen) setLiveImg(null);
        }
      })();
    } else {
      revokeObjectUrl('live');
      setLiveImg(null);
    }

    if (refPathRaw && opacity.reference > 0) {
      const refPath = withCacheBust(refPathRaw, gen);
      void (async () => {
        try {
          const { img, objectUrl } = await loadAuthImage(refPath);
          if (bust.current !== gen) {
            URL.revokeObjectURL(objectUrl);
            return;
          }
          revokeObjectUrl('ref');
          objectUrls.current.ref = objectUrl;
          setRefImg(img);
        } catch {
          if (bust.current === gen) setRefImg(null);
        }
      })();
    } else {
      revokeObjectUrl('ref');
      setRefImg(null);
    }
  }, [
    session.id,
    session.image?.url,
    session.image?.liveOverlayUrl,
    session.image?.referenceOverlayUrl,
    opacity.reference,
    opacity.live,
    revokeObjectUrl,
  ]);

  // Base scan only when session / URLs change — NOT after every view edit (that
  // raced the save and cleared the background via onerror).
  useEffect(() => {
    fittedKey.current = null;
    reloadImages();
  }, [reloadImages]);

  const [viewSize, setViewSize] = useState({ width: 0, height: 0 });

  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap) return;
    const measure = () => {
      const width = wrap.clientWidth;
      const height = wrap.clientHeight;
      setViewSize((prev) => (prev.width === width && prev.height === height ? prev : { width, height }));
    };
    measure();
    const observer = new ResizeObserver(measure);
    observer.observe(wrap);
    return () => observer.disconnect();
  }, [session.id]);

  useEffect(() => {
    if (!baseImg || viewSize.width < 2 || viewSize.height < 2) return;
    const key = `${session.id}:${baseImg.naturalWidth}x${baseImg.naturalHeight}:${viewSize.width}x${viewSize.height}`;
    if (fittedKey.current === key) return;
    const fitted = fitImageView(
      viewSize.width,
      viewSize.height,
      baseImg.naturalWidth,
      baseImg.naturalHeight,
      16,
    );
    fittedKey.current = key;
    setScale(fitted.scale);
    setOffset(fitted.offset);
  }, [baseImg, session.id, viewSize.width, viewSize.height]);

  useEffect(() => {
    return () => {
      revokeObjectUrl('base');
      revokeObjectUrl('live');
      revokeObjectUrl('ref');
    };
  }, [revokeObjectUrl]);

  // Live Pillow overlay (usually opacity 0) — refresh only when the user shows it.
  useEffect(() => {
    if (opacity.live <= 0) return;
    bust.current += 1;
    const gen = bust.current;
    const livePath = withCacheBust(
      apiPath(session.image?.liveOverlayUrl) || `review/sessions/${session.id}/overlay.png`,
      gen,
    );
    void (async () => {
      try {
        const { img, objectUrl } = await loadAuthImage(livePath);
        if (bust.current !== gen) {
          URL.revokeObjectURL(objectUrl);
          return;
        }
        revokeObjectUrl('live');
        objectUrls.current.live = objectUrl;
        setLiveImg(img);
      } catch {
        if (bust.current === gen) setLiveImg(null);
      }
    })();
  }, [session.view, session.id, session.image?.liveOverlayUrl, opacity.live, revokeObjectUrl]);

  const toImage = useCallback(
    (screen: Point2): Point2 => [(screen[0] - offset[0]) / scale, (screen[1] - offset[1]) / scale],
    [offset, scale],
  );

  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    const wrap = wrapRef.current;
    if (!canvas || !wrap) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    const w = wrap.clientWidth;
    const h = wrap.clientHeight;
    if (w < 2 || h < 2) return;
    if (canvas.width !== w || canvas.height !== h) {
      canvas.width = w;
      canvas.height = h;
    }
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = CANVAS_BG;
    ctx.fillRect(0, 0, w, h);
    ctx.setTransform(scale, 0, 0, scale, offset[0], offset[1]);
    if (baseImg) ctx.drawImage(baseImg, 0, 0);
    if (liveImg && opacity.live > 0) {
      ctx.globalAlpha = opacity.live;
      ctx.drawImage(liveImg, 0, 0);
      ctx.globalAlpha = 1;
    }
    if (refImg && opacity.reference > 0) {
      const baseOrigin = session.image?.pageOrigin || [0, 0];
      const refOrigin = session.image?.referencePageOrigin || baseOrigin;
      const dx = (refOrigin[0] || 0) - (baseOrigin[0] || 0);
      const dy = (refOrigin[1] || 0) - (baseOrigin[1] || 0);
      ctx.globalAlpha = opacity.reference;
      ctx.drawImage(refImg, dx, dy);
      ctx.globalAlpha = 1;
    }
    const dragHit = drag.current?.hit;
    const view =
      dragHit && dragPt && session.view
        ? withDraggedPoint(session.view, dragHit, dragPt)
        : session.view;
    drawSessionView(ctx, {
      view,
      selected,
      multi,
      marquee,
      scale,
      showHandles: tool === 'move' || tool === 'add' || tool === 'delete' || tool === 'select',
      seedWaypoints: seed,
      opacity,
      selectedField,
      pageOrigin: session.image?.pageOrigin,
      imageWidth: session.image?.width,
      imageHeight: session.image?.height,
    });
    if (dragPt) {
      ctx.fillStyle = '#fff';
      ctx.strokeStyle = '#111';
      ctx.lineWidth = 1.5 / scale;
      ctx.beginPath();
      ctx.arc(dragPt[0], dragPt[1], 5.5 / scale, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    }
  }, [
    baseImg,
    liveImg,
    refImg,
    offset,
    scale,
    session.view,
    session.image?.pageOrigin,
    session.image?.width,
    session.image?.height,
    session.image?.referencePageOrigin,
    selected,
    multi,
    marquee,
    tool,
    seed,
    opacity,
    dragPt,
    selectedField,
  ]);

  useEffect(() => {
    draw();
  }, [draw]);

  const mutate = useCallback(
    async (path: string, body?: unknown) => {
      const next = await mutateReviewSession(sessionRef.current, path, body ?? {});
      onSession(next);
      return next;
    },
    [onSession],
  );

  const deletePointRefs = useCallback(
    async (hits: Hit[]) => {
      const items = hits.map(hitToBatchItem).filter((x): x is NonNullable<typeof x> => x != null);
      if (!items.length) return;
      await mutate('/points/delete-batch', { items });
      setMulti([]);
      setSelected(null);
    },
    [mutate],
  );

  const deleteWholeCurve = useCallback(
    async (kind: 'boundary' | 'isotherm' | 'liquidus', index: number) => {
      if (kind === 'boundary') {
        await mutate('/boundaries/delete', { contourIndex: index });
      } else if (kind === 'isotherm') {
        await mutate('/isotherms/delete', { contourIndex: index });
      } else {
        const indexes = connectedFreezingIndexes(session.view?.liquidus, index);
        for (const contourIndex of [...indexes].reverse()) {
          await mutate('/liquidus/delete', { contourIndex });
        }
        setSelected(null);
        setMulti([]);
        onStatus(
          indexes.length > 1
            ? `Deleted freezing curve ${indexes.map((item) => `L${item}`).join(' ')}`
            : `Deleted ${kind} #${index}`,
        );
        return;
      }
      setSelected(null);
      setMulti([]);
      onStatus(`Deleted ${kind} #${index}`);
    },
    [mutate, onStatus, session.view],
  );

  const confirmDeleteSelection = useCallback(async () => {
    const hits = multiRef.current;
    const sel = selectedRef.current;
    const pointHits = hits.filter((hit) => isDeletablePointHit(hit));
    // Rectangle / Ctrl multi-select deletes every selected point, even if a
    // whole curve is also highlighted.
    if (pointHits.length) {
      const n = pointHits.length;
      await deletePointRefs(pointHits);
      onStatus(`Deleted ${n} selected point(s)`);
      return;
    }
    if (
      sel &&
      (sel.kind === 'boundary' || sel.kind === 'isotherm' || sel.kind === 'liquidus') &&
      sel.pointIndex == null
    ) {
      await deleteWholeCurve(sel.kind, sel.index);
      return;
    }
    // Single selected point (invariant / node / vertex) without multi
    if (sel && isDeletablePointHit(sel)) {
      await deletePointRefs([sel]);
      onStatus(`Deleted ${hitLabel(sel)}`);
      return;
    }
    onStatus('Nothing selected to delete');
  }, [deletePointRefs, deleteWholeCurve, onStatus]);

  const confirmDeleteSelectionRef = useRef(confirmDeleteSelection);
  confirmDeleteSelectionRef.current = confirmDeleteSelection;
  const onStatusRef = useRef(onStatus);
  onStatusRef.current = onStatus;

  useEffect(() => {
    // Whole-curve selection only — a vertex hit must not look like "curve selected".
    const curve =
      selected &&
      (selected.kind === 'boundary' || selected.kind === 'isotherm' || selected.kind === 'liquidus') &&
      selected.pointIndex == null
        ? { kind: selected.kind, index: selected.index }
        : null;
    const invId = selected?.kind === 'invariant' ? selected.id : null;
    // Only report a field when it is the active selection (avoids sticky highlight flicker).
    const fieldName = selected?.kind === 'field' ? selected.name : null;
    const canDelete =
      multi.length > 0 ||
      !!curve ||
      !!invId ||
      isDeletablePointHit(selected);
    const pointHits = multi.length ? multi : selected && selected.kind !== 'field' ? [selected] : [];
    onSelectionChange?.({
      pointCount: multi.length,
      curve,
      canDelete,
      invariantId: invId,
      fieldName,
      pointIds:
        curve?.kind === 'liquidus'
          ? connectedFreezingIndexes(session.view?.liquidus, curve.index).map((index) => `L${index}`)
          : pointHits.map((hit) => selectedPointId(hit, session.view)),
    });
  }, [multi, selected, onSelectionChange, session.view]);

  // Parent remaps curve index after Save/join — only follow when the prop changes,
  // never rewrite a fresh canvas click back onto a stale external index.
  useEffect(() => {
    if (externalCurveIndex == null) return;
    setSelected((prev) => {
      if (!prev) return prev;
      if (prev.kind !== 'boundary' && prev.kind !== 'isotherm' && prev.kind !== 'liquidus') return prev;
      if (prev.index === externalCurveIndex) return prev;
      return { kind: prev.kind, index: externalCurveIndex };
    });
  }, [externalCurveIndex]);

  useEffect(() => {
    if (!focusInvariantId) return;
    setSelected((prev) =>
      prev?.kind === 'invariant' && prev.id === focusInvariantId
        ? prev
        : { kind: 'invariant', id: focusInvariantId },
    );
    setMulti([{ kind: 'invariant', id: focusInvariantId }]);
    setSelectedField(null);
  }, [focusInvariantId]);

  useEffect(() => {
    if (!focusFieldName) {
      setSelected((prev) => (prev?.kind === 'field' ? null : prev));
      setSelectedField(null);
      return;
    }
    setSelected((prev) =>
      prev?.kind === 'field' && prev.name === focusFieldName
        ? prev
        : { kind: 'field', name: focusFieldName },
    );
    setSelectedField(focusFieldName);
    setMulti([]);
  }, [focusFieldName]);

  useEffect(() => {
    onRegisterDelete?.(() => {
      void confirmDeleteSelectionRef.current().catch((e) =>
        onStatusRef.current(formatApiError(e)),
      );
    });
  }, [onRegisterDelete]);

  useEffect(() => {
    onSeedCount?.(seed.length);
  }, [seed.length, onSeedCount]);

  useEffect(() => {
    if (!isSeedTool(tool) && seed.length) {
      setSeed([]);
    }
  }, [tool, seed.length]);

  const commitSeedRef = useRef<() => Promise<void>>(async () => {});
  const onUndoRef = useRef(onUndo);
  onUndoRef.current = onUndo;
  const seedRef = useRef(seed);
  seedRef.current = seed;

  const cancelSeed = useCallback(() => {
    setSeed([]);
    onStatus('Seed cancelled');
  }, [onStatus]);

  useEffect(() => {
    onRegisterCommitSeed?.(() => {
      void commitSeedRef.current().catch((e) => onStatusRef.current(formatApiError(e)));
    });
  }, [onRegisterCommitSeed]);

  useEffect(() => {
    onRegisterCancelSeed?.(() => cancelSeed());
  }, [onRegisterCancelSeed, cancelSeed]);

  useEffect(() => {
    const onKeyDown = (ev: KeyboardEvent) => {
      if (ev.code === 'Space' && !ev.repeat) {
        ev.preventDefault();
        spaceDown.current = true;
        setPanning(true);
        return;
      }
      const tag = (ev.target as HTMLElement | null)?.tagName;
      const inField =
        tag === 'INPUT' || tag === 'TEXTAREA' || (ev.target as HTMLElement)?.isContentEditable;
      if (
        ev.key === 'Escape' &&
        !inField &&
        isSeedTool(toolRef.current)
      ) {
        ev.preventDefault();
        setSeed([]);
        onStatusRef.current('Seed cancelled');
        return;
      }
      if (
        (ev.key === 'Enter' || ev.key === 'NumpadEnter') &&
        !inField &&
        isSeedTool(toolRef.current)
      ) {
        ev.preventDefault();
        void commitSeedRef.current().catch((e) => onStatusRef.current(formatApiError(e)));
        return;
      }
      // Ctrl/⌘+Z — peel last seed waypoint while seeding; otherwise session undo.
      if (
        (ev.key === 'z' || ev.key === 'Z') &&
        (ev.ctrlKey || ev.metaKey) &&
        !ev.shiftKey &&
        !ev.altKey
      ) {
        if (inField) return;
        ev.preventDefault();
        const seeding = isSeedTool(toolRef.current);
        if (seeding && seedRef.current.length > 0) {
          setSeed((s) => s.slice(0, -1));
          onStatusRef.current(
            seedRef.current.length <= 1
              ? 'Cleared last seed waypoint'
              : `Removed last seed waypoint (${seedRef.current.length - 1} left)`,
          );
          return;
        }
        void Promise.resolve(onUndoRef.current?.())
          .then(() => onStatusRef.current('Undo'))
          .catch((e) => onStatusRef.current(formatApiError(e)));
        return;
      }
      if (ev.key !== 'Delete' && ev.key !== 'Backspace') return;
      if (inField) return;
      ev.preventDefault();
      void confirmDeleteSelectionRef.current().catch((e) =>
        onStatusRef.current(formatApiError(e)),
      );
    };
    const onKeyUp = (ev: KeyboardEvent) => {
      if (ev.code === 'Space') {
        spaceDown.current = false;
        if (!panDrag.current) setPanning(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    window.addEventListener('keyup', onKeyUp);
    return () => {
      window.removeEventListener('keydown', onKeyDown);
      window.removeEventListener('keyup', onKeyUp);
    };
  }, []);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const onWheelNative = (ev: WheelEvent) => {
      ev.preventDefault();
      const rect = canvas.getBoundingClientRect();
      const mx = ev.clientX - rect.left;
      const my = ev.clientY - rect.top;
      const curScale = scaleRef.current;
      const [ox, oy] = offsetRef.current;
      const factor = ev.deltaY < 0 ? 1.1 : 0.9;
      const next = Math.min(5, Math.max(0.08, curScale * factor));
      const imgX = (mx - ox) / curScale;
      const imgY = (my - oy) / curScale;
      setScale(next);
      setOffset([mx - imgX * next, my - imgY * next]);
    };
    canvas.addEventListener('wheel', onWheelNative, { passive: false });
    return () => canvas.removeEventListener('wheel', onWheelNative);
  }, []);

  async function persistMove(hit: Hit, imgPt: Point2) {
    if (!isPointHit(hit)) return;
    const pixel = { x: imgPt[0], y: imgPt[1] };
    if ((hit.kind === 'boundary' || hit.kind === 'isotherm' || hit.kind === 'liquidus') && hit.pointIndex != null) {
      await mutate('/points/move', {
        contourKind: hit.kind,
        contourIndex: hit.index,
        pointIndex: hit.pointIndex,
        pixel,
      });
    } else if (hit.kind === 'invariant') {
      await mutate('/invariants/move', { pointId: hit.id, pixel });
    } else if (hit.kind === 'node') {
      await mutate('/nodes/move', { nodeIndex: hit.index, pixel });
    } else if (hit.kind === 'frame') {
      await mutate('/calibration/corners/move', {
        componentIndex: hit.index,
        pixel,
      });
    }
  }

  function beginPan(ev: React.PointerEvent, screen: Point2) {
    panDrag.current = { last: screen };
    setPanning(true);
    (ev.target as HTMLElement).setPointerCapture(ev.pointerId);
  }

  function beginMarquee(ev: React.PointerEvent, imgPt: Point2, additive: boolean) {
    if (!additive) setMulti([]);
    const box = { x0: imgPt[0], y0: imgPt[1], x1: imgPt[0], y1: imgPt[1] };
    marqueeDrag.current = box;
    setMarquee(box);
    (ev.target as HTMLElement).setPointerCapture(ev.pointerId);
  }

  function onPointerDown(ev: React.PointerEvent) {
    if (ev.button !== 0 && ev.button !== 1) return;
    ev.preventDefault();
    const rect = canvasRef.current!.getBoundingClientRect();
    const screen: Point2 = [ev.clientX - rect.left, ev.clientY - rect.top];
    // Ctrl/⌘/Shift = append to multi-select. Pan: middle / Space / Alt.
    const wantPan = ev.button === 1 || spaceDown.current || ev.altKey;
    if (wantPan) {
      beginPan(ev, screen);
      return;
    }

    const imgPt = toImage(screen);
    if (tool === 'axis') {
      const temperature = Number(axisTemperatureC);
      const composition = Number(axisCompositionWt);
      if (!Number.isFinite(temperature) || !Number.isFinite(composition)) {
        onStatus('Enter the temperature and axis wt% before clicking');
        return;
      }
      void mutateReviewSession(session, '/axes/y-tick', {
        pixel: { x: imgPt[0], y: imgPt[1] },
        temperature_C: temperature,
        composition_wt: composition,
      })
        .then((next) => {
          onSession(next);
          onStatus(`Axis point ${composition}% at ${temperature} °C`);
        })
        .catch((error: unknown) => onStatus(formatApiError(error)));
      return;
    }
    // Hit radii are screen pixels, converted to image pixels at the current zoom.
    // The pick radius covers the drawn marker, which stays a constant screen size.
    const markerPx = Math.max(IMAGE_POINT_TOL_PX, (Number(opacity.pointSize) || 3) + 2);
    const screenPointTol = tool === 'select' || tool === 'delete' ? markerPx : markerPx * 1.5;
    const pointTol = screenPointTol / scale;
    const curveTol = Math.max(screenPointTol * 2, 8) / scale;
    const hit = hitTestView(session.view, imgPt, curveTol, { pointTol });
    const additive = isAdditiveModifier(ev);

    if (tool === 'select' || tool === 'delete') {
      if (hit?.kind === 'frame') {
        fieldClickCandidate.current = null;
        setSelected(hit);
        if (!additive) setMulti([]);
        if (tool === 'select') {
          dragCandidate.current = { hit, screen };
          (ev.target as HTMLElement).setPointerCapture(ev.pointerId);
          onStatus(
            `Selected ${hitLabel(hit, session.view?.components)} — drag to move calibration`,
          );
        } else {
          onStatus('Calibration corners cannot be deleted — drag in Select/Move to relocate');
        }
        return;
      }
      if (isDeletablePointHit(hit)) {
        fieldClickCandidate.current = null;
        // Curve handles look like the stroke is selected; first click must grab the
        // whole curve so Delete removes boundary #N, not one polyline sample.
        const curveVertex =
          hit &&
          (hit.kind === 'boundary' || hit.kind === 'isotherm' || hit.kind === 'liquidus') &&
          hit.pointIndex != null
            ? hit
            : null;
        if (curveVertex && !additive) {
          const wholeSelected =
            selected?.kind === curveVertex.kind &&
            selected.index === curveVertex.index &&
            selected.pointIndex == null;
          if (tool === 'delete' && wholeSelected) {
            void deleteWholeCurve(curveVertex.kind, curveVertex.index).catch((e) =>
              onStatus(String(e)),
            );
            return;
          }
          // Water–salt anchors are the editable nodes. Select picks the handle on the first click.
          const pickLiquidusHandle = tool === 'select' && curveVertex.kind === 'liquidus';
          if (!wholeSelected && !pickLiquidusHandle) {
            const curveHit = { kind: curveVertex.kind, index: curveVertex.index } as Hit;
            setSelected(curveHit);
            setMulti([]);
            setSelectedField(null);
            onStatus(
              tool === 'delete'
                ? `Selected ${hitLabel(curveHit)} — Delete or click again to remove curve`
                : `Selected ${hitLabel(curveHit)} — click a handle to edit vertices`,
            );
            return;
          }
          // Select tool + curve already selected → fall through to vertex pick.
        }
        // C# compound rings → promote into draft invariants so they edit like I#.
        if (
          hit?.kind === 'node' &&
          tool === 'select' &&
          !additive &&
          (session.view?.nodes || []).find((n) => (n.nodeIndex ?? n.index) === hit.index)
            ?.kind === 'ring'
        ) {
          void mutate('/nodes/ensure-invariant', { nodeIndex: hit.index })
            .then((next) => {
              const ensured = next.lastNodeEnsure;
              const id = ensured?.id;
              if (!id) {
                setSelected(hit);
                onStatus(`Selected ${hitLabel(hit)}`);
                return;
              }
              setSelected({ kind: 'invariant', id });
              setMulti([{ kind: 'invariant', id }]);
              setSelectedField(null);
              onSelectionChange?.({
                pointCount: 1,
                curve: null,
                canDelete: true,
                invariantId: id,
                fieldName: null,
              });
              const role = ensured?.pointRole === 'compound' ? 'compound' : 'invariant';
              onStatus(
                ensured?.created
                  ? `Opened ${role} ${id} from ring — set name / °C and Save`
                  : `Selected ${role} ${id}`,
              );
            })
            .catch((e) => onStatus(formatApiError(e)));
          return;
        }
        const next = nextMultiSelection(multi, hit!, additive);
        setMulti(next);
        setSelected(hit);
        setSelectedField(null);
        if (tool === 'delete' && !additive) {
          void deletePointRefs([hit!])
            .then(() => onStatus(`Deleted ${hitLabel(hit!)}`))
            .catch((e) => onStatus(String(e)));
          return;
        }
        // Select: allow drag-to-move after a small pointer threshold
        if (tool === 'select' && !additive) {
          dragCandidate.current = { hit: hit!, screen };
          (ev.target as HTMLElement).setPointerCapture(ev.pointerId);
        }
        onStatus(
          next.length > 1
            ? `Selected ${next.length} point(s) — Delete/Backspace to remove`
            : `Selected ${hitLabel(hit!)} — drag to move, Ctrl+click to add`,
        );
        return;
      }

      if (hit && (hit.kind === 'boundary' || hit.kind === 'isotherm' || hit.kind === 'liquidus')) {
        fieldClickCandidate.current = null;
        const already =
          selected?.kind === hit.kind &&
          selected.index === hit.index &&
          selected.pointIndex == null;
        if (
          tool === 'delete' &&
          already &&
          (hit.kind === 'boundary' || hit.kind === 'isotherm' || hit.kind === 'liquidus')
        ) {
          void deleteWholeCurve(hit.kind, hit.index).catch((e) => onStatus(String(e)));
          return;
        }
        const curveHit =
          hit.pointIndex == null ? hit : ({ kind: hit.kind, index: hit.index } as Hit);
        setSelected(curveHit);
        setSelectedField(null);
        if (!additive) setMulti([]);
        const freezingIds =
          curveHit.kind === 'liquidus'
            ? connectedFreezingIndexes(session.view?.liquidus, curveHit.index)
            : [];
        const curveLabel =
          freezingIds.length > 1
            ? `freezing curve ${freezingIds.map((index) => `L${index}`).join(' ')}`
            : hitLabel(curveHit);
        onStatus(
          tool === 'delete'
            ? `Selected ${curveLabel} — Delete or click again to remove curve`
            : `Selected ${curveLabel} — click a handle to edit vertices`,
        );
        return;
      }

      if (hit?.kind === 'field') {
        // Field fills cover the triangle — don't steal marquee / multi-select.
        // Click (no drag) selects the field; drag selects points inside it.
        fieldClickCandidate.current = hit.name;
        beginMarquee(ev, imgPt, additive);
        onStatus(
          additive
            ? 'Drag to add points — click (no drag) selects the field'
            : 'Drag to select points — Ctrl+click/drag to add, click selects the field',
        );
        return;
      }

      // Empty space → marquee (not pan) in select/delete
      fieldClickCandidate.current = null;
      beginMarquee(ev, imgPt, additive);
      onStatus('Drag to select points — Ctrl+click to add, Space/Alt/middle-drag to pan');
      return;
    }

    // Add point: uses the already-selected curve (click does not need to re-hit it).
    if (tool === 'add') {
      const target =
        selected &&
        (selected.kind === 'boundary' || selected.kind === 'isotherm' || selected.kind === 'liquidus')
          ? selected
          : hit && (hit.kind === 'boundary' || hit.kind === 'isotherm' || hit.kind === 'liquidus')
            ? hit
            : null;
      if (!target) {
        onStatus('Select a curve first, then Add point');
        return;
      }
      const kind = target.kind as 'boundary' | 'isotherm' | 'liquidus';
      const index =
        kind === 'liquidus'
          ? nearestFreezingSection(session.view?.liquidus, target.index, [imgPt[0], imgPt[1]])
          : target.index;
      setSelected({ kind, index });

      // Click a vertex of another same-kind curve → join into one (ask first).
      if (
        hit &&
        hit.kind === kind &&
        hit.index !== index &&
        hit.pointIndex != null
      ) {
        const ok = window.confirm(
          `Merge ${kind} #${hit.index} into ${kind} #${index} at this point?`,
        );
        if (!ok) {
          onStatus('Join cancelled — click elsewhere or confirm to merge curves');
          return;
        }
        void mutate('/points/join', {
          contourKind: kind,
          keepIndex: index,
          otherIndex: hit.index,
          otherPointIndex: hit.pointIndex,
          pixel: { x: imgPt[0], y: imgPt[1] },
        })
          .then((next) => {
            const joined = next.lastContourJoin;
            const keep = joined?.index ?? index;
            setSelected({ kind, index: keep });
            onStatus(`Joined ${kind} #${hit.index} into #${keep} — Undo available`);
          })
          .catch((e) => onStatus(formatApiError(e)));
        return;
      }

      // Snap / share with an existing point or another curve — ask before merging.
      let px = imgPt[0];
      let py = imgPt[1];
      let snapNote = '';
      let allowMerge = false;
      let mergeLabel = '';

      if (hit?.kind === 'invariant') {
        const inv = (session.view?.invariants || session.view?.points || []).find(
          (p) => p.id === hit.id,
        );
        if (inv?.pixel && inv.pixel.length >= 2) {
          mergeLabel = inv.label || inv.id || hitLabel(hit);
          px = Number(inv.pixel[0]);
          py = Number(inv.pixel[1]);
          snapNote = ` (merged with ${mergeLabel})`;
        }
      } else if (hit?.kind === 'node') {
        const node = (session.view?.nodes || []).find(
          (n) => (n.nodeIndex ?? n.index) === hit.index,
        );
        if (node?.pixel && node.pixel.length >= 2) {
          mergeLabel = node.label || `node #${hit.index}`;
          px = Number(node.pixel[0]);
          py = Number(node.pixel[1]);
          snapNote = ` (merged with ${mergeLabel})`;
        }
      } else if (hit?.kind === 'frame') {
        const c = session.view?.cornersImage?.[hit.index];
        if (c && c.length >= 2) {
          mergeLabel = hitLabel(hit, session.view?.components);
          px = Number(c[0]);
          py = Number(c[1]);
          snapNote = ` (merged with ${mergeLabel})`;
        }
      } else if (
        hit &&
        (hit.kind === 'boundary' || hit.kind === 'isotherm') &&
        hit.pointIndex != null
      ) {
        const curve =
          hit.kind === 'isotherm'
            ? session.view?.isotherms?.find((c) => c.index === hit.index)
            : session.view?.boundaries?.find((c) => c.index === hit.index);
        const pts =
          hit.kind === 'isotherm'
            ? curve?.controls || curve?.pixels
            : curve?.pixels;
        const p = pts?.[hit.pointIndex];
        if (p && p.length >= 2) {
          mergeLabel = hitLabel(hit);
          px = Number(p[0]);
          py = Number(p[1]);
          snapNote = ` (merged with ${mergeLabel})`;
        }
      } else if (
        hit &&
        (hit.kind === 'boundary' || hit.kind === 'isotherm') &&
        hit.pointIndex == null &&
        !(hit.kind === kind && hit.index === index)
      ) {
        // Click near another curve's stroke → sharing a vertex with that curve.
        mergeLabel = hitLabel(hit);
        snapNote = ` (shared with ${mergeLabel})`;
      }

      if (mergeLabel) {
        const ok = window.confirm(
          `Merge this new point on ${kind} #${index} with ${mergeLabel}?`,
        );
        if (!ok) {
          // Place only on the selected curve — no snap / nearby join.
          px = imgPt[0];
          py = imgPt[1];
          snapNote = ' (no merge)';
          allowMerge = false;
          onStatus(`Add without merge on ${kind} #${index}`);
        } else {
          allowMerge = true;
        }
      }

      void mutate('/points/add', {
        contourKind: kind,
        contourIndex: index,
        pixel: { x: px, y: py },
        allowMerge,
      })
        .then(() => {
          setSelected({ kind, index });
          onStatus(`Added point on ${kind} #${index}${snapNote} — Undo available`);
        })
        .catch((e) => onStatus(formatApiError(e)));
      return;
    }

    setSelected(hit);

    if (tool === 'move') {
      if (isPointHit(hit)) {
        drag.current = { hit: hit!, last: imgPt, moved: false };
        setDragPt(imgPt);
        (ev.target as HTMLElement).setPointerCapture(ev.pointerId);
        onStatus(`Moving ${hitLabel(hit!)}`);
        return;
      }
      if (hit && (hit.kind === 'boundary' || hit.kind === 'isotherm' || hit.kind === 'liquidus')) {
        onStatus(`Selected ${hitLabel(hit)} — drag a handle to move vertices`);
        return;
      }
      beginPan(ev, screen);
      onStatus('Panning — drop on a handle / point to move it');
      return;
    }

    if (isSeedTool(tool)) {
      setSeed((s) => [...s, imgPt]);
      return;
    }
    if (tool === 'add-invariant') {
      // Place first — type / name / °C are set in the right panel after click.
      const draftId = invariantDraftId.trim();
      void mutate('/invariants', {
        ...(draftId ? { pointId: draftId } : {}),
        pixel: { x: imgPt[0], y: imgPt[1] },
      })
        .then((next) => {
          const look = next.lastInvariantLookup;
          const id = String(look?.id || draftId || '');
          if (!id) {
            onStatus('Placed point but no id returned');
            return;
          }
          setSelected({ kind: 'invariant', id });
          setMulti([{ kind: 'invariant', id }]);
          setSelectedField(null);
          onSelectionChange?.({
            pointCount: 1,
            curve: null,
            canDelete: true,
            invariantId: id,
            fieldName: null,
          });
          onStatus(`Placed point — choose type, name, °C and Save`);
        })
        .catch((e) => onStatus(String(e)));
      return;
    }
    if (tool === 'arrows' && hit?.kind === 'boundary') {
      void mutate('/arrows/cycle', {
        contourIndex: hit.index,
        segmentIndex: Math.max(0, hit.pointIndex ?? 0),
      }).catch((e) => onStatus(String(e)));
      return;
    }
    if (!hit) beginPan(ev, screen);
  }

  function showPointerReading(screen: Point2) {
    const scaleNow = scaleRef.current || 1;
    const imagePoint: Point2 = [
      (screen[0] - offsetRef.current[0]) / scaleNow,
      (screen[1] - offsetRef.current[1]) / scaleNow,
    ];
    const sessionView = sessionRef.current.view;
    const dragging = drag.current;
    const view =
      sessionView && dragging ? withDraggedPoint(sessionView, dragging.hit, imagePoint) : sessionView;
    const reading = diagramPointerReading(view, imagePoint, sessionRef.current.image?.pageOrigin, {
      invariantSnapPx: 10 / scaleNow,
      isothermSnapPx: 6 / scaleNow,
    });
    const lines = reading ? diagramPointerLines(reading) : [];
    if (!lines.length) {
      if (pointerTipKey.current) {
        pointerTipKey.current = '';
        setPointerTip(null);
      }
      return;
    }
    const wrap = wrapRef.current;
    const width = wrap?.clientWidth ?? 0;
    const height = wrap?.clientHeight ?? 0;
    const estW = Math.min(520, Math.max(...lines.map((line) => line.length), 1) * 7.1 + 18);
    const estH = lines.length * 16 + 12;
    let x = screen[0] + 16;
    let y = screen[1] + 16;
    if (width && x + estW > width - 4) x = Math.max(4, screen[0] - estW - 10);
    if (height && y + estH > height - 4) y = Math.max(4, screen[1] - estH - 8);
    const key = `${Math.round(x)}|${Math.round(y)}|${lines.join('\n')}`;
    if (pointerTipKey.current === key) return;
    pointerTipKey.current = key;
    setPointerTip({
      x,
      y,
      lines,
      estimated: Boolean(reading?.temperatureEstimated),
    });
  }

  function hidePointerReading() {
    if (!pointerTipKey.current) return;
    pointerTipKey.current = '';
    setPointerTip(null);
  }

  function onPointerMove(ev: React.PointerEvent) {
    const rect = canvasRef.current!.getBoundingClientRect();
    const screen: Point2 = [ev.clientX - rect.left, ev.clientY - rect.top];
    showPointerReading(screen);
    if (panDrag.current) {
      const [lx, ly] = panDrag.current.last;
      setOffset(([ox, oy]) => [ox + (screen[0] - lx), oy + (screen[1] - ly)]);
      panDrag.current = { last: screen };
      return;
    }
    if (marqueeDrag.current) {
      const imgPt = toImage(screen);
      const box = {
        ...marqueeDrag.current,
        x1: imgPt[0],
        y1: imgPt[1],
      };
      marqueeDrag.current = box;
      setMarquee(box);
      return;
    }
    // Select: promote click → drag once the pointer moves enough
    if (dragCandidate.current && !drag.current) {
      const [sx, sy] = dragCandidate.current.screen;
      if (Math.hypot(screen[0] - sx, screen[1] - sy) >= DRAG_THRESHOLD_PX) {
        const imgPt = toImage(screen);
        drag.current = { hit: dragCandidate.current.hit, last: imgPt, moved: true };
        dragCandidate.current = null;
        setDragPt(imgPt);
        onStatus(`Moving ${hitLabel(drag.current.hit)}`);
      }
      return;
    }
    if (!drag.current) return;
    const imgPt = toImage(screen);
    drag.current = { ...drag.current, last: imgPt, moved: true };
    setDragPt(imgPt);
  }

  async function onPointerUp(ev: React.PointerEvent) {
    if (panDrag.current) {
      panDrag.current = null;
      if (!spaceDown.current) setPanning(false);
      try {
        (ev.target as HTMLElement).releasePointerCapture(ev.pointerId);
      } catch {
        /* not captured */
      }
      return;
    }
    if (marqueeDrag.current) {
      const box = marqueeDrag.current;
      marqueeDrag.current = null;
      setMarquee(null);
      try {
        (ev.target as HTMLElement).releasePointerCapture(ev.pointerId);
      } catch {
        /* not captured */
      }
      const [sw, sh] = marqueeScreenSize(box, scaleRef.current);
      const fieldName = fieldClickCandidate.current;
      fieldClickCandidate.current = null;
      const additiveUp = isAdditiveModifier(ev);
      if (sw < 6 && sh < 6) {
        // Click without drag on a field → select that field (list click still works too).
        if (
          fieldName &&
          !additiveUp &&
          (toolRef.current === 'select' || toolRef.current === 'delete')
        ) {
          setMulti([]);
          setSelected({ kind: 'field', name: fieldName });
          setSelectedField(fieldName);
          onSelectionChange?.({
            pointCount: 0,
            curve: null,
            canDelete: false,
            invariantId: null,
            fieldName,
          });
          onStatus(`Selected field ${fieldName}`);
          return;
        }
        if (!additiveUp && (toolRef.current === 'select' || toolRef.current === 'delete')) {
          setMulti([]);
          setSelected(null);
          setSelectedField(null);
        }
        return;
      }
      const refs = collectPointsInRect(
        sessionRef.current.view,
        box.x0,
        box.y0,
        box.x1,
        box.y1,
        selectedRef.current,
      );
      setMulti((prev) => {
        if (!additiveUp) return refs;
        const seen = new Set(prev.map(multiKey));
        const merged = [...prev];
        for (const r of refs) {
          const k = multiKey(r);
          if (seen.has(k)) continue;
          seen.add(k);
          merged.push(r);
        }
        return merged;
      });
      setSelected(null);
      setSelectedField(null);
      onStatus(
        refs.length
          ? `Selected ${refs.length} point(s) — Delete/Backspace to remove`
          : 'No points in rectangle',
      );
      return;
    }
    dragCandidate.current = null;
    if (!drag.current) return;
    const { hit, last, moved } = drag.current;
    drag.current = null;
    setDragPt(null);
    try {
      (ev.target as HTMLElement).releasePointerCapture(ev.pointerId);
    } catch {
      /* not captured */
    }
    if (!moved) return;
    try {
      const merged = mergeTargetLabel(
        reviewPointLandmarks(session.view, hit),
        last,
        selectedPointPixel(hit, session.view),
      );
      await persistMove(hit, last);
      onStatus(merged ? `Moved ${hitLabel(hit)} and merged with ${merged}` : `Moved ${hitLabel(hit)}`);
    } catch (e) {
      onStatus(String(e));
    }
  }

  const commitSeed = useCallback(async () => {
    const waypoints = seed;
    const mode = toolRef.current;
    if (!isSeedTool(mode)) return;
    if (waypoints.length < 2) {
      onStatus('Need ≥2 seed waypoints — click the diagram, then Commit / Enter');
      return;
    }
    try {
      if (mode === 'seed-freezing' || mode === 'seed-boiling') {
        const kind = mode === 'seed-boiling' ? 'boiling' : 'freezing';
        const phase =
          kind === 'boiling'
            ? 'boiling'
            : seedFieldRef.current.trim() ||
              (sessionRef.current.phases || []).find((p) => p !== 'boiling') ||
              '';
        if (kind === 'freezing' && (!phase || phase === 'boiling')) {
          onStatus('Set the solid phase (ice or hydrate) before saving a freezing seed');
          return;
        }
        const next = await mutate('/liquidus', {
          kind,
          phase,
          waypoints: waypoints.map(([x, y]) => ({ x, y })),
        });
        setSeed([]);
        const idx =
          next.lastLiquidusBuild?.index ??
          Math.max(0, (next.view?.liquidus?.length || 1) - 1);
        setSelected({ kind: 'liquidus', index: idx });
        setMulti([]);
        setSelectedField(null);
        onSelectionChange?.({
          pointCount: 0,
          curve: null,
          canDelete: false,
          invariantId: null,
          fieldName: null,
        });
        onSeedCommitted?.({ kind: 'liquidus', index: idx });
        onStatus(
          kind === 'boiling'
            ? `Seeded boiling branch #${idx}`
            : `Seeded freezing ${phase} #${idx}`,
        );
        return;
      }
      if (mode === 'seed-boundary') {
        const next = await mutate('/boundaries', {
          waypoints: waypoints.map(([x, y]) => ({ x, y })),
        });
        setSeed([]);
        const idx =
          next.lastBoundaryBuild?.index ??
          Math.max(0, (next.view?.boundaries?.length || 1) - 1);
        const curve = { kind: 'boundary' as const, index: idx };
        setSelected(curve);
        setMulti([]);
        setSelectedField(null);
        onSelectionChange?.({
          pointCount: 0,
          curve,
          canDelete: true,
          invariantId: null,
          fieldName: null,
        });
        onSeedCommitted?.(curve);
        onStatus(`Seeded boundary #${idx} — set fields and Save`);
        return;
      }
      const field =
        seedFieldRef.current.trim() ||
        sessionRef.current.phases?.[0] ||
        '';
      const t = Number(seedTempRef.current);
      if (!Number.isFinite(t)) {
        onStatus('Set a valid Temperature °C before committing');
        return;
      }
      if (!field) {
        onStatus('Set Field name before committing');
        return;
      }
      const next = await mutate('/isotherms', {
        field,
        temperature_C: t,
        waypoints: waypoints.map(([x, y]) => ({ x, y })),
      });
      setSeed([]);
      const build = next.lastIsothermBuild;
      const idx = build?.index ?? Math.max(0, (next.view?.isotherms?.length || 1) - 1);
      const removed = build?.removedCount || 0;
      const curve = { kind: 'isotherm' as const, index: idx };
      setSelected(curve);
      setMulti([]);
      setSelectedField(null);
      onSelectionChange?.({
        pointCount: 0,
        curve,
        canDelete: true,
        invariantId: null,
        fieldName: null,
      });
      onSeedCommitted?.(curve);
      onStatus(
        `Seeded isotherm ${field} @ ${t}°C (#${idx})` +
          (removed > 0 ? ` — removed ${removed} crossed` : '') +
          ' — edit and Save',
      );
    } catch (e) {
      onStatus(`Seed failed: ${formatApiError(e)}`);
    }
  }, [seed, mutate, onStatus, onSelectionChange, onSeedCommitted]);

  commitSeedRef.current = commitSeed;

  function onDoubleClick() {
    if (isSeedTool(tool)) void commitSeed();
  }

  if (!session.view) {
    return <Typography color="warning.main">Session has no view payload yet.</Typography>;
  }

  return (
    <Box
      ref={wrapRef}
      sx={{
        position: 'relative',
        flex: 1,
        width: '100%',
        height: '100%',
        minHeight: 0,
        border: '1px solid',
        borderColor: 'divider',
        borderRadius: 1,
        overflow: 'hidden',
        bgcolor: CANVAS_BG,
      }}
    >
      <canvas
        ref={canvasRef}
        style={{
          width: '100%',
          height: '100%',
          display: 'block',
          cursor: panning || spaceDown.current ? 'grab' : 'crosshair',
          touchAction: 'none',
        }}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerCancel={onPointerUp}
        onPointerLeave={hidePointerReading}
        onDoubleClick={onDoubleClick}
      />
      {pointerTip && (
        <Box
          sx={{
            position: 'absolute',
            left: pointerTip.x,
            top: pointerTip.y,
            pointerEvents: 'none',
            bgcolor: 'rgba(16, 18, 24, 0.9)',
            color: '#ffe08a',
            px: 0.75,
            py: 0.4,
            borderRadius: 0.5,
            fontSize: 12,
            lineHeight: 1.35,
            fontFamily: 'monospace',
            whiteSpace: 'nowrap',
            zIndex: 2,
          }}
          title={
            pointerTip.estimated
              ? 'Temperature estimated from nearby isotherms'
              : 'Read from the diagram scale'
          }
        >
          {pointerTip.lines.map((line) => (
            <Box key={line} component="div">
              {line}
            </Box>
          ))}
        </Box>
      )}
    </Box>
  );
}
