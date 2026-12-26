import {
  Alert,
  Box,
  Button,
  List,
  ListItemButton,
  ListItemText,
  MenuItem,
  Stack,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { seClient } from '../shared/api/se-client';
import { isAdminAuthenticated } from '../shared/auth/read-admin-token';
import { FigureCanvas } from './figures/FigureCanvas';
import { FigureDatasetView } from './figures/FigureDatasetView';
import { FigureLegend } from './figures/FigureLegend';
import { figureReviewStatusLabel } from './figures/figure-review-status';
import {
  loadGuestFigure,
  loadGuestUndo,
  saveGuestFigure,
  saveGuestUndo,
  type GuestUndoSnapshot,
} from './figures/figure-guest-storage';
import {
  FIGURE_CURVE_STYLES,
  type FigureCurve,
  type FigureReviewStatus,
  type FigureRow,
  type FigureSession,
  type FigureTool,
} from './figures/figure-types';

export function FiguresPage() {
  const admin = isAdminAuthenticated();
  const [figures, setFigures] = useState<FigureRow[]>([]);
  const [session, setSession] = useState<FigureSession | null>(null);
  const [tool, setTool] = useState<FigureTool>('select');
  const [seriesId, setSeriesId] = useState('1');
  const [curveStyle, setCurveStyle] = useState('solid');
  const [selectedIds, setSelectedIds] = useState<string[]>([]);
  const [selectedCurveId, setSelectedCurveId] = useState<string | null>(null);
  const [highlightSeriesId, setHighlightSeriesId] = useState<string | null>(null);
  const [seedWaypoints, setSeedWaypoints] = useState<Array<{ x: number; y: number }>>([]);
  const [showIsolate, setShowIsolate] = useState(false);
  const [datasetOpen, setDatasetOpen] = useState(false);
  const [datasetPath, setDatasetPath] = useState('');
  const [datasetContent, setDatasetContent] = useState('');
  const [status, setStatus] = useState('');
  const [undoStack, setUndoStack] = useState<GuestUndoSnapshot[]>([]);

  const selected = useMemo(
    () => session?.marks.find((mark) => mark.id === selectedIds[0]) || null,
    [session, selectedIds],
  );
  const selectedCurve = useMemo(
    () => (session?.curves || []).find((curve) => curve.id === selectedCurveId) || null,
    [session, selectedCurveId],
  );
  const serverSession = Boolean(admin && session && !session.id.startsWith('draft-'));

  const refreshList = useCallback(async () => {
    const res = await seClient.get('/figures');
    setFigures((res.data as { figures: FigureRow[] }).figures || []);
  }, []);

  useEffect(() => {
    void refreshList().catch((error) => setStatus(String(error)));
  }, [refreshList]);

  async function openFigure(figureId: string) {
    setSelectedIds([]);
    setSelectedCurveId(null);
    setHighlightSeriesId(null);
    setSeedWaypoints([]);
    if (admin) {
      try {
        const res = await seClient.post('/figures/sessions', { figureId, forceNew: false });
        const next = res.data as FigureSession;
        setSession(next);
        setUndoStack([]);
        setSeriesId(next.series[0]?.id || '1');
        setStatus(next.confirmed ? `Opened ${figureId} · confirmed` : `Opened ${figureId}`);
        return;
      } catch {
        // Expired admin token falls through to a local guest edit.
      }
    }
    const stored = loadGuestFigure(figureId);
    if (stored) {
      const draft = (await seClient.get(`/figures/${encodeURIComponent(figureId)}`)).data as FigureSession;
      const next = {
        ...stored,
        series: draft.series,
        xTicks: draft.xTicks,
        yTicks: draft.yTicks,
        logX: draft.logX,
        logY: draft.logY,
        xName: draft.xName,
        yName: draft.yName,
        imageUrl: draft.imageUrl,
      };
      setSession(next);
      setUndoStack(loadGuestUndo(figureId));
      setSeriesId(next.series[0]?.id || '1');
      setStatus(`Opened ${figureId}. Log in at /admin to save or confirm.`);
      return;
    }
    const res = await seClient.get(`/figures/${encodeURIComponent(figureId)}`);
    const next = res.data as FigureSession;
    setSession(next);
    setUndoStack([]);
    setSeriesId(next.series[0]?.id || '1');
    setStatus(`Opened ${figureId}. Log in at /admin to save or confirm.`);
  }

  function remember(current: FigureSession) {
    const nextStack = [
      ...undoStack.slice(-49),
      {
        marks: current.marks.map((mark) => ({ ...mark })),
        curves: (current.curves || []).map((curve) => ({ ...curve })),
      },
    ];
    setUndoStack(nextStack);
    saveGuestUndo(current.figureId, nextStack);
  }

  async function commitLocal(next: FigureSession) {
    const reviewStatus: FigureReviewStatus = next.datasetStored ? 'confirmed-edited' : 'edited';
    const stored = { ...next, reviewStatus, confirmed: Boolean(next.datasetStored) };
    setSession(stored);
    saveGuestFigure(stored);
  }

  async function applyServer(path: string, body?: unknown) {
    if (!session) return;
    const res = await seClient.post(path, body);
    setSession(res.data as FigureSession);
    await refreshList();
  }

  async function moveMark(markId: string, xPage: number, yPage: number) {
    if (!session) return;
    if (serverSession) {
      await applyServer(`/figures/sessions/${session.id}/marks/move`, { markId, xPage, yPage });
      return;
    }
    remember(session);
    await commitLocal({
      ...session,
      marks: session.marks.map((mark) =>
        mark.id === markId ? { ...mark, xPage, yPage, status: 'edited' } : mark,
      ),
    });
  }

  async function deleteMarks(markIds: string[]) {
    if (!session || !markIds.length) return;
    if (serverSession) {
      if (markIds.length === 1) {
        await applyServer(`/figures/sessions/${session.id}/marks/delete`, { markId: markIds[0] });
      } else {
        await applyServer(`/figures/sessions/${session.id}/marks/delete-batch`, { markIds });
      }
      setSelectedIds([]);
      return;
    }
    remember(session);
    setSelectedIds([]);
    await commitLocal({
      ...session,
      marks: session.marks.filter((mark) => !markIds.includes(mark.id)),
    });
  }

  async function addMark(xPage: number, yPage: number) {
    if (!session) return;
    if (serverSession) {
      await applyServer(`/figures/sessions/${session.id}/marks/add`, { seriesId, xPage, yPage });
      return;
    }
    remember(session);
    const id = `local-${Date.now()}`;
    await commitLocal({
      ...session,
      marks: [...session.marks, { id, series: seriesId, xPage, yPage, status: 'edited' }],
    });
  }

  function highlightSeries(nextSeries: string) {
    setSeriesId(nextSeries);
    setHighlightSeriesId((current) => (current === nextSeries ? null : nextSeries));
    if (session) {
      const count = session.marks.filter((mark) => mark.series === nextSeries).length;
      setStatus(
        highlightSeriesId === nextSeries
          ? 'Showing every series'
          : `Highlighting series ${nextSeries} · ${count} marks`,
      );
    }
  }

  async function changeSeries(nextSeries: string) {
    setSeriesId(nextSeries);
    setHighlightSeriesId(nextSeries);
    if (!session || !selectedIds.length) return;
    if (serverSession) {
      if (selectedIds.length === 1) {
        await applyServer(`/figures/sessions/${session.id}/marks/series`, {
          markId: selectedIds[0],
          seriesId: nextSeries,
        });
      } else {
        await applyServer(`/figures/sessions/${session.id}/marks/series-batch`, {
          markIds: selectedIds,
          seriesId: nextSeries,
        });
      }
      return;
    }
    remember(session);
    await commitLocal({
      ...session,
      marks: session.marks.map((mark) =>
        selectedIds.includes(mark.id) ? { ...mark, series: nextSeries, status: 'edited' } : mark,
      ),
    });
  }

  async function undo() {
    if (!session) return;
    if (serverSession) {
      await applyServer(`/figures/sessions/${session.id}/undo`);
      return;
    }
    const previous = undoStack[undoStack.length - 1];
    if (!previous) return;
    const nextStack = undoStack.slice(0, -1);
    setUndoStack(nextStack);
    saveGuestUndo(session.figureId, nextStack);
    await commitLocal({ ...session, marks: previous.marks, curves: previous.curves });
  }

  async function confirmSession() {
    if (!session || !serverSession) return;
    await applyServer(`/figures/sessions/${session.id}/confirm`);
    await refreshList();
    setStatus(`Confirmed ${session.figureId}. Stored in the shared figure-reads dataset.`);
  }

  async function viewDataset() {
    if (!session) return;
    const res = await seClient.get(`/figures/${encodeURIComponent(session.figureId)}/dataset`);
    const payload = res.data as { path: string; content: string };
    setDatasetPath(payload.path);
    setDatasetContent(payload.content);
    setDatasetOpen(true);
  }

  async function commitSeed() {
    if (!session || seedWaypoints.length < 2) {
      setStatus('Need at least 2 seed waypoints');
      return;
    }
    const waypoints = seedWaypoints.map((point) => [point.x, point.y]);
    if (serverSession) {
      await applyServer(`/figures/sessions/${session.id}/curves/seed`, {
        waypoints,
        seriesId,
        style: curveStyle,
      });
      setSeedWaypoints([]);
      return;
    }
    remember(session);
    const curve: FigureCurve = {
      id: `local-c-${Date.now()}`,
      series: seriesId,
      style: curveStyle,
      source: 'manual',
      points: seedWaypoints.map((point) => ({ xPage: point.x, yPage: point.y })),
    };
    setSeedWaypoints([]);
    await commitLocal({ ...session, curves: [...(session.curves || []), curve] });
  }

  async function autoCurves() {
    if (!session) return;
    if (serverSession) {
      await applyServer(`/figures/sessions/${session.id}/curves/auto`);
      setStatus('Auto-seeded printed curves');
      return;
    }
    const res = await seClient.post(`/figures/${session.figureId}/curves/auto`, {
      marks: session.marks,
    });
    remember(session);
    const curves = ((res.data as { curves: FigureCurve[] }).curves || []).concat(
      (session.curves || []).filter((curve) => curve.source !== 'auto'),
    );
    await commitLocal({ ...session, curves });
    setStatus('Auto-seeded printed curves');
  }

  async function fitSeries(all: boolean) {
    if (!session) return;
    const seriesIds = all ? session.series.map((item) => item.id) : [seriesId];
    if (serverSession) {
      await applyServer(`/figures/sessions/${session.id}/curves/fit`, { seriesIds });
      setStatus(all ? 'Fitted curves for every series' : `Fitted series ${seriesId}`);
      return;
    }
    const res = await seClient.post(`/figures/${session.figureId}/curves/fit`, {
      marks: session.marks,
      seriesIds,
    });
    remember(session);
    const kept = (session.curves || []).filter(
      (curve) => curve.source !== 'series-fit' || !seriesIds.includes(String(curve.series || '')),
    );
    await commitLocal({
      ...session,
      curves: [...kept, ...((res.data as { curves: FigureCurve[] }).curves || [])],
    });
  }

  async function deleteCurve() {
    if (!session || !selectedCurveId) return;
    if (serverSession) {
      await applyServer(`/figures/sessions/${session.id}/curves/delete`, {
        curveId: selectedCurveId,
      });
      setSelectedCurveId(null);
      return;
    }
    remember(session);
    await commitLocal({
      ...session,
      curves: (session.curves || []).filter((curve) => curve.id !== selectedCurveId),
    });
    setSelectedCurveId(null);
  }

  async function changeCurveStyle(style: string) {
    setCurveStyle(style);
    if (!session || !selectedCurveId) return;
    if (serverSession) {
      await applyServer(`/figures/sessions/${session.id}/curves/style`, {
        curveId: selectedCurveId,
        style,
      });
      return;
    }
    remember(session);
    await commitLocal({
      ...session,
      curves: (session.curves || []).map((curve) =>
        curve.id === selectedCurveId ? { ...curve, style } : curve,
      ),
    });
  }

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (target && ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName)) return;
      if (event.key === 'Delete' || event.key === 'Backspace') {
        event.preventDefault();
        if (selectedCurveId) void deleteCurve();
        else if (selectedIds.length) void deleteMarks(selectedIds);
      }
      if (event.key === 'Enter' && tool === 'seed') {
        event.preventDefault();
        void commitSeed();
      }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'z') {
        event.preventDefault();
        if (tool === 'seed' && seedWaypoints.length) {
          setSeedWaypoints((prev) => prev.slice(0, -1));
          return;
        }
        void undo();
      }
    }
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [session, selectedIds, selectedCurveId, serverSession, undoStack, seriesId, tool, seedWaypoints, curveStyle]);

  return (
    <Box sx={{ display: 'flex', gap: 1, height: '100%', minHeight: 0 }}>
      <Box sx={{ width: 240, overflow: 'auto', borderRight: '1px solid #ddd' }}>
        <Typography variant="subtitle2" sx={{ px: 1, py: 1 }}>
          Figures
        </Typography>
        <List dense>
          {figures.map((figure) => (
            <ListItemButton
              key={figure.id}
              selected={session?.figureId === figure.id}
              onClick={() => void openFigure(figure.id).catch((error) => setStatus(String(error)))}
            >
              <ListItemText
                primary={figure.id}
                secondary={`${figure.markCount} marks · ${figureReviewStatusLabel(figure.reviewStatus)}`}
              />
            </ListItemButton>
          ))}
        </List>
      </Box>
      <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: 1 }}>
        <Stack direction="row" spacing={1} alignItems="center" flexWrap="wrap">
          <ToggleButtonGroup
            exclusive
            size="small"
            value={tool}
            onChange={(_event, next: FigureTool | null) => {
              if (!next) return;
              if (next === 'delete') {
                if (selectedCurveId) void deleteCurve();
                else if (selectedIds.length) void deleteMarks(selectedIds);
                setTool('delete');
                return;
              }
              setTool(next);
            }}
          >
            <ToggleButton value="select">Select</ToggleButton>
            <ToggleButton value="move">Move</ToggleButton>
            <ToggleButton value="add">Add</ToggleButton>
            <ToggleButton value="delete">Delete</ToggleButton>
            <ToggleButton value="seed">Seed</ToggleButton>
          </ToggleButtonGroup>
          <TextField
            select
            size="small"
            label="Series"
            value={seriesId}
            onChange={(event) => void changeSeries(event.target.value)}
            sx={{ minWidth: 140 }}
          >
            {(session?.series || []).map((item) => (
              <MenuItem key={item.id} value={item.id}>
                {item.id} · {item.shape}
              </MenuItem>
            ))}
          </TextField>
          <TextField
            select
            size="small"
            label="Curve"
            value={curveStyle}
            onChange={(event) => void changeCurveStyle(event.target.value)}
            sx={{ minWidth: 120 }}
          >
            {FIGURE_CURVE_STYLES.map((style) => (
              <MenuItem key={style} value={style}>
                {style}
              </MenuItem>
            ))}
          </TextField>
          <Button size="small" onClick={() => void undo()} disabled={!session}>
            Undo
          </Button>
          <Button size="small" onClick={() => void commitSeed()} disabled={!session || tool !== 'seed'}>
            Commit seed
          </Button>
          <Button size="small" onClick={() => void autoCurves()} disabled={!session}>
            Auto curves
          </Button>
          <Button size="small" onClick={() => void fitSeries(false)} disabled={!session}>
            Fit series
          </Button>
          <Button size="small" onClick={() => void fitSeries(true)} disabled={!session}>
            Fit all
          </Button>
          <Button
            size="small"
            variant={showIsolate ? 'contained' : 'outlined'}
            onClick={() => setShowIsolate((value) => !value)}
            disabled={!session}
          >
            Isolate
          </Button>
          <Button
            size="small"
            variant="contained"
            onClick={() => void confirmSession()}
            disabled={!serverSession}
          >
            Confirm
          </Button>
          <Button
            size="small"
            onClick={() => void viewDataset().catch((error) => setStatus(String(error)))}
            disabled={!session || (!session.datasetStored && !figures.find((item) => item.id === session.figureId)?.datasetFile)}
          >
            Dataset
          </Button>
        </Stack>
        {!serverSession && (
          <Alert severity="info">Log in at /admin to save figure edits and Confirm.</Alert>
        )}
        {session && (
          <Typography variant="body2">
            {figureReviewStatusLabel(session.reviewStatus)}
            {session.datasetPath ? ` · ${session.datasetPath}` : ''}
          </Typography>
        )}
        {status && (
          <Typography variant="body2" color="text.secondary">
            {status}
          </Typography>
        )}
        {selected && (
          <Typography variant="body2">
            {selectedIds.length > 1 ? `${selectedIds.length} marks · ` : ''}
            Series {selected.series} · pixel {selected.xPage.toFixed(1)}, {selected.yPage.toFixed(1)}
            {selected.xValue != null && selected.yValue != null
              ? ` · ${session?.xName} ${selected.xValue.toPrecision(5)}, ${session?.yName} ${selected.yValue.toPrecision(5)}`
              : ''}
          </Typography>
        )}
        {selectedCurve && (
          <Typography variant="body2">
            Curve {selectedCurve.id} · {selectedCurve.style}
            {selectedCurve.series ? ` · series ${selectedCurve.series}` : ''}
            {selectedCurve.source ? ` · ${selectedCurve.source}` : ''}
          </Typography>
        )}
        <Box sx={{ flex: 1, minHeight: 420, border: '1px solid #ddd' }}>
          {session ? (
            <FigureCanvas
              imageUrl={session.imageUrl}
              isolateUrl={`/api/v1/figures/${session.figureId}/isolate`}
              showIsolate={showIsolate}
              marks={session.marks}
              curves={session.curves || []}
              series={session.series}
              selectedIds={selectedIds}
              selectedCurveId={selectedCurveId}
              highlightSeriesId={highlightSeriesId}
              seedWaypoints={seedWaypoints}
              tool={tool}
              xTicks={session.xTicks}
              yTicks={session.yTicks}
              logX={session.logX}
              logY={session.logY}
              xName={session.xName}
              yName={session.yName}
              onSelect={(ids, curveId) => {
                setSelectedIds(ids);
                setSelectedCurveId(curveId);
              }}
              onMove={(markId, xPage, yPage) => void moveMark(markId, xPage, yPage)}
              onAdd={(xPage, yPage) => void addMark(xPage, yPage)}
              onDelete={(markId) => void deleteMarks([markId])}
              onSeedPoint={(x, y) => setSeedWaypoints((prev) => [...prev, { x, y }])}
            />
          ) : (
            <Typography sx={{ p: 2 }}>Open a figure to edit its overlay marks.</Typography>
          )}
        </Box>
      </Box>
      {session && (
        <FigureLegend
          series={session.series}
          activeId={seriesId}
          highlightId={highlightSeriesId}
          onPick={highlightSeries}
          onShowAll={() => {
            setHighlightSeriesId(null);
            setStatus('Showing every series');
          }}
        />
      )}
      <FigureDatasetView
        open={datasetOpen}
        path={datasetPath}
        content={datasetContent}
        onClose={() => setDatasetOpen(false)}
      />
    </Box>
  );
}
