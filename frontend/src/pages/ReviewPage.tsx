import {
  Alert,
  Box,
  Button,
  CircularProgress,
  Stack,
  MenuItem,
  TextField,
  ToggleButton,
  ToggleButtonGroup,
  Typography,
} from '@mui/material';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useCallback, useMemo, useRef, useState } from 'react';
import { seClient } from '../shared/api/se-client';
import { isAdminAuthenticated } from '../shared/auth/read-admin-token';
import {
  guestUndoDepth,
  loadGuestDraft,
  popGuestUndo,
  saveGuestDraft,
} from '../shared/guest-draft/guest-draft-storage';
import { mutateReviewSession } from '../shared/review/mutate-review-session';
import { DEFAULT_VIEW_OPACITY, type ViewOpacity } from './review/canvas/curveStyles';
import { ReviewCanvas } from './review/canvas/ReviewCanvas';
import { IsothermLegend } from './review/IsothermLegend';
import { JobOverlay } from './review/JobOverlay';
import { ReviewSidePanel } from './review/ReviewSidePanel';
import { ToolTiles, type SeedCurveKind } from './review/ToolTiles';
import type { ReviewSession, SelectedCurve, SelectionInfo, ToolMode } from './review/types';
import { resolveCanvasTool } from './review/types';

type PlateRow = {
  draftId: string;
  figure?: number;
  label?: string;
  closedVolume?: boolean;
  plateRole?: string;
  hasImage?: boolean;
  n_liquidus?: number;
  n_invariants?: number;
  draftSource?: string;
};

type SystemRow = {
  id: string;
  system?: string;
  diagramKind?: string;
  draftSource?: string;
  availableSources?: string[];
  activeDraftId?: string;
  plates?: PlateRow[];
  n_boundaries?: number;
  n_isotherms?: number;
  n_invariants?: number;
  n_liquidus?: number;
  contentScore?: number;
  hasImage?: boolean;
};

const MINERAL_ADAPTER = 'phase-diagrams';
const AQUEOUS_ADAPTER = 'aqueous-phase-diagrams';

export function ReviewPage() {
  const qc = useQueryClient();
  const isAdmin = isAdminAuthenticated();
  const [adapterId, setAdapterId] = useState(MINERAL_ADAPTER);
  const [filter, setFilter] = useState('');
  const [session, setSession] = useState<ReviewSession | null>(null);
  const [latestSession, setLatestSession] = useState<ReviewSession | null>(null);
  const [tool, setTool] = useState<ToolMode>('select');
  const [seedKind, setSeedKind] = useState<SeedCurveKind>('boundary');
  const [opacity, setOpacity] = useState<ViewOpacity>({ ...DEFAULT_VIEW_OPACITY });
  const [status, setStatus] = useState('');
  const [jobOpen, setJobOpen] = useState(false);
  const [jobTitle, setJobTitle] = useState('');
  const [jobLog, setJobLog] = useState<string[]>([]);
  const [selectionCount, setSelectionCount] = useState(0);
  const [canDelete, setCanDelete] = useState(false);
  const [selectedCurve, setSelectedCurve] = useState<SelectedCurve | null>(null);
  const [selectedPointIds, setSelectedPointIds] = useState<string[]>([]);
  const [externalCurveIndex, setExternalCurveIndex] = useState<number | null>(null);
  const [invariantId, setInvariantId] = useState('');
  const [focusInvariantId, setFocusInvariantId] = useState<string | null>(null);
  const [focusFieldName, setFocusFieldName] = useState<string | null>(null);
  const [seedCount, setSeedCount] = useState(0);
  const [seedField, setSeedField] = useState('');
  const [seedTemperatureC, setSeedTemperatureC] = useState('1500');
  const [axisTemperatureC, setAxisTemperatureC] = useState('0');
  const [axisCompositionWt, setAxisCompositionWt] = useState('0');
  const [selectedSaltId, setSelectedSaltId] = useState<string | null>(null);
  const deleteFnRef = useRef<() => void>(() => {});
  const commitSeedFnRef = useRef<() => void>(() => {});
  const cancelSeedFnRef = useRef<() => void>(() => {});

  const aqueousSeed = adapterId === AQUEOUS_ADAPTER;
  const canvasTool = resolveCanvasTool(tool, seedKind);

  const registerDelete = useCallback((fn: () => void) => {
    deleteFnRef.current = fn;
  }, []);

  const registerCommitSeed = useCallback((fn: () => void) => {
    commitSeedFnRef.current = fn;
  }, []);

  const registerCancelSeed = useCallback((fn: () => void) => {
    cancelSeedFnRef.current = fn;
  }, []);

  function requestDeleteSelection() {
    deleteFnRef.current();
  }

  function requestCommitSeed() {
    commitSeedFnRef.current();
  }

  function requestCancelSeed() {
    cancelSeedFnRef.current();
    setSeedCount(0);
    setTool('select');
    setStatus('Seed cancelled');
  }

  const handleSelectionChange = useCallback(
    (info: SelectionInfo) => {
      setSelectionCount(info.pointCount);
      setCanDelete(info.canDelete);
      setSelectedPointIds(info.pointIds || []);
      setSelectedCurve((prev) => {
        const next = info.curve;
        if (!prev && !next) return prev;
        if (prev && next && prev.kind === next.kind && prev.index === next.index) {
          return prev;
        }
        return next;
      });
      // Keep external remap index aligned with the curve the user just clicked.
      if (info.curve) {
        setExternalCurveIndex(info.curve.index);
      } else if (!info.invariantId) {
        setExternalCurveIndex(null);
      }
      if (info.invariantId) {
        setFocusInvariantId(info.invariantId);
        setFocusFieldName(null);
        // After placing a point, leave place-mode so the next click does not drop another.
        setTool((t) => (t === 'add-invariant' ? 'select' : t));
        return;
      }
      if (info.fieldName) {
        setFocusFieldName(info.fieldName);
        setFocusInvariantId(null);
        return;
      }
      setFocusFieldName(null);
      if (info.curve || info.pointCount > 0) {
        setFocusInvariantId(null);
      }
    },
    [],
  );

  function handleTool(next: ToolMode) {
    if (next === 'delete' && canDelete) {
      requestDeleteSelection();
      setTool('delete');
      return;
    }
    setTool(next);
  }

  const systems = useQuery({
    queryKey: ['systems', adapterId],
    queryFn: async () =>
      (await seClient.get(`/adapters/${adapterId}/systems`)).data as SystemRow[],
  });

  const filtered = useMemo(() => {
    const q = filter.trim().toLowerCase();
    const rows = systems.data || [];
    if (!q) return rows;
    return rows.filter(
      (s) =>
        s.id.toLowerCase().includes(q) ||
        String(s.system || '')
          .toLowerCase()
          .includes(q) ||
        String(s.draftSource || '')
          .toLowerCase()
          .includes(q),
    );
  }, [systems.data, filter]);

  const setSessionAndPersist = useCallback((next: ReviewSession) => {
    if (next.viewingConfirmed) {
      setSession(next);
      return;
    }
    if (next.persistence === 'guest') {
      next.undoDepth = guestUndoDepth(next.systemId);
      saveGuestDraft(next);
    }
    setLatestSession(next);
    setSession(next);
  }, []);

  const openSystem = useMutation({
    mutationFn: async (row: SystemRow) => {
      const draftId = row.activeDraftId || row.id;
      setSelectedSaltId(row.id);
      const openGuest = async () => {
        const local = loadGuestDraft(draftId);
        if (local?.view) {
          local.adapterId = adapterId;
          local.persistence = 'guest';
          local.undoDepth = guestUndoDepth(draftId);
          return local;
        }
        const q = new URLSearchParams({ adapterId });
        if (row.draftSource) q.set('draftSource', row.draftSource);
        const draft = (
          await seClient.get(`/review/drafts/${encodeURIComponent(draftId)}?${q}`)
        ).data as ReviewSession;
        draft.adapterId = adapterId;
        draft.persistence = 'guest';
        draft.validation = { ...(draft.validation || {}), canConfirm: false };
        draft.undoDepth = guestUndoDepth(draftId);
        saveGuestDraft(draft);
        return draft;
      };
      if (!isAdminAuthenticated()) {
        return openGuest();
      }
      try {
        const body = {
          systemId: draftId,
          draftSource: row.draftSource || null,
          forceNew: false,
          adapterId,
        };
        const opened = (await seClient.post('/review/sessions', body)).data as ReviewSession;
        opened.persistence = 'server';
        return opened;
      } catch (e: unknown) {
        const status = (e as { response?: { status?: number } })?.response?.status;
        // Expired admin JWT → open as guest instead of blocking the diagram.
        if (status === 401) {
          return openGuest();
        }
        throw e;
      }
    },
    onSuccess: (s) => {
      setLatestSession(s);
      setSession(s);
      const solid = (s.phases || []).find((p) => p !== 'boiling');
      setSeedField((prev) => prev || solid || s.phases?.[0] || '');
      setSeedCount(0);
      const admin = isAdminAuthenticated() && s.persistence === 'server';
      setStatus(
        admin
          ? `Opened ${s.systemId} (admin — saved on server)`
          : `Opened ${s.systemId} (guest — log in at /admin for Analyze and Confirm)`,
      );
      void qc.invalidateQueries({ queryKey: ['review-sessions'] });
    },
    onError: (e) => setStatus(String(e)),
  });

  async function pollJob(jobId: string) {
    for (;;) {
      const job = (await seClient.get(`/jobs/${jobId}`)).data as {
        state: string;
        log?: string[];
        exitCode?: number | null;
      };
      setJobLog(job.log || []);
      setJobTitle(`Job ${job.state}`);
      if (['succeeded', 'failed', 'cancelled'].includes(String(job.state).toLowerCase())) {
        return job;
      }
      await new Promise((r) => setTimeout(r, 1200));
    }
  }

  async function reloadAfterAnalyze(active: ReviewSession) {
    const aid = active.adapterId || adapterId;
    if (active.persistence === 'server' && isAdminAuthenticated()) {
      const reloaded = (
        await seClient.post(`/review/sessions/${active.id}/analyze-reload`)
      ).data as { session: ReviewSession };
      reloaded.session.persistence = 'server';
      reloaded.session.adapterId = reloaded.session.adapterId || aid;
      setSessionAndPersist(reloaded.session);
      return;
    }
    const q = new URLSearchParams({ adapterId: aid });
    if (active.draftSource) q.set('draftSource', active.draftSource);
    const draft = (
      await seClient.get(`/review/drafts/${encodeURIComponent(active.systemId)}?${q}`)
    ).data as ReviewSession;
    draft.adapterId = aid;
    draft.persistence = 'guest';
    draft.validation = { ...(draft.validation || {}), canConfirm: false };
    draft.undoDepth = guestUndoDepth(active.systemId);
    setSessionAndPersist(draft);
  }

  async function runAnalyze() {
    if (!session || !isAdmin) return;
    setJobOpen(true);
    setJobTitle(`Analyzing ${session.systemId}…`);
    setJobLog([]);
    try {
      const started = (
        await seClient.post('/review/analyze', {
          systemId: session.systemId,
          adapterId: session.adapterId || adapterId,
          sessionId: session.persistence === 'server' ? session.id : null,
          force: false,
        })
      ).data as { job: { id: string; jobId?: string } };
      const jobId = started.job.jobId || started.job.id;
      const done = await pollJob(jobId);
      if (String(done.state).toLowerCase() === 'succeeded') {
        await reloadAfterAnalyze(session);
        setStatus('Analyze complete — draft reloaded');
      } else {
        setStatus(`Analyze ${done.state}`);
      }
    } catch (e) {
      setStatus(String(e));
    }
  }

  async function runAnalyzeBatch() {
    if (!isAdmin || adapterId !== AQUEOUS_ADAPTER) return;
    setJobOpen(true);
    setJobTitle('Analyzing pending water–salt drafts…');
    setJobLog([]);
    try {
      const started = (
        await seClient.post('/review/analyze-batch', { adapterId })
      ).data as { job: { id: string; jobId?: string } };
      const jobId = started.job.jobId || started.job.id;
      const done = await pollJob(jobId);
      await qc.invalidateQueries({ queryKey: ['systems', adapterId] });
      if (session) await reloadAfterAnalyze(session);
      setStatus(
        String(done.state).toLowerCase() === 'succeeded'
          ? 'Batch Analyze complete'
          : `Batch Analyze ${done.state}`,
      );
    } catch (e) {
      setStatus(String(e));
    }
  }

  async function doUndo() {
    if (!session) return;
    if (session.persistence === 'guest') {
      const prev = popGuestUndo(session.systemId);
      if (!prev) {
        setStatus('Nothing to undo');
        return;
      }
      prev.persistence = 'guest';
      prev.undoDepth = guestUndoDepth(session.systemId);
      saveGuestDraft(prev);
      setSession(prev);
      setStatus('Undo (guest)');
      return;
    }
    const res = await seClient.post(`/review/sessions/${session.id}/undo`);
    const next = res.data as ReviewSession;
    next.persistence = 'server';
    setSession(next);
    setStatus('Undo');
  }

  return (
    <Stack
      direction={{ xs: 'column', md: 'row' }}
      spacing={1.5}
      alignItems="stretch"
      sx={{ flex: 1, minHeight: 0, height: '100%', overflow: 'hidden' }}
    >
      {/* Left: systems only */}
      <Stack
        spacing={1}
        sx={{
          width: { xs: '100%', md: 260 },
          flexShrink: 0,
          minHeight: 0,
          flex: { xs: session ? '0 0 auto' : 1, md: '0 0 auto' },
          maxHeight: { xs: session ? 'none' : '36vh', md: '100%' },
        }}
      >
        <Alert
          severity={isAdmin ? 'success' : 'info'}
          sx={{ py: 0.5, display: { xs: session ? 'none' : 'flex', md: 'flex' } }}
        >
          {isAdmin
            ? 'Admin — edits and Confirm save on the server.'
            : 'Guest — edits stay in this browser tab only.'}
        </Alert>
        <Typography
          variant="subtitle1"
          fontWeight={700}
          sx={{ display: { xs: session ? 'none' : 'block', md: 'block' } }}
        >
          Systems
        </Typography>
        <ToggleButtonGroup
          exclusive
          size="small"
          fullWidth
          value={adapterId}
          onChange={(_, v) => {
            if (!v) return;
            setAdapterId(v);
            setSession(null);
            setSelectedSaltId(null);
            setStatus('');
            setSeedKind(v === AQUEOUS_ADAPTER ? 'freezing' : 'boundary');
            setTool('select');
          }}
        >
          <ToggleButton value={MINERAL_ADAPTER} sx={{ textTransform: 'none', fontSize: 12 }}>
            Minerals
          </ToggleButton>
          <ToggleButton value={AQUEOUS_ADAPTER} sx={{ textTransform: 'none', fontSize: 12 }}>
            Water–salt
          </ToggleButton>
        </ToggleButtonGroup>
        <TextField
          size="small"
          label="Filter"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          fullWidth
          sx={{ display: { xs: session ? 'none' : 'block', md: 'block' } }}
        />
        {isAdmin && adapterId === AQUEOUS_ADAPTER && (
          <Button
            variant="contained"
            size="small"
            disabled={jobOpen}
            onClick={() => void runAnalyzeBatch()}
            title="Write a missing config, then extract every water–salt draft that still has no curves"
            sx={{ textTransform: 'none' }}
          >
            Analyze pending
          </Button>
        )}
        {systems.isLoading && <CircularProgress size={22} />}
        {session && (
          <TextField
            select
            size="small"
            label="System"
            value={
              filtered.some((s) => s.id === (selectedSaltId || session.systemId))
                ? selectedSaltId || session.systemId
                : ''
            }
            onChange={(e) => {
              const row = filtered.find((s) => s.id === e.target.value);
              if (row) openSystem.mutate(row);
            }}
            sx={{ display: { xs: 'block', md: 'none' } }}
          >
            {filtered.map((s) => (
              <MenuItem key={s.id} value={s.id}>
                {s.system || s.id}
              </MenuItem>
            ))}
          </TextField>
        )}
        <Box
          sx={{
            border: '1px solid',
            borderColor: 'divider',
            borderRadius: 1,
            overflow: 'auto',
            flex: 1,
            minHeight: 0,
            display: { xs: session ? 'none' : 'block', md: 'block' },
          }}
        >
          {filtered.map((s) => (
            <Button
              key={s.id}
              fullWidth
              onClick={() => openSystem.mutate(s)}
              disabled={openSystem.isPending}
              sx={{
                display: 'block',
                textAlign: 'left',
                borderRadius: 0,
                px: 1.5,
                py: 1,
                bgcolor:
                  selectedSaltId === s.id || session?.systemId === s.id || session?.systemId === s.activeDraftId
                    ? 'action.selected'
                    : 'transparent',
                borderBottom: '1px solid',
                borderColor: 'divider',
                textTransform: 'none',
              }}
            >
              <Typography fontWeight={600} noWrap>
                {s.system || s.id}
              </Typography>
              <Typography variant="caption" color="text.secondary" display="block" noWrap>
                {s.draftSource} · {s.diagramKind} ·{' '}
                {s.diagramKind === 'binary'
                  ? `${s.n_liquidus ?? 0} liq / ${s.n_invariants ?? 0} pts`
                  : `${s.n_boundaries ?? 0}b / ${s.n_isotherms ?? 0}i`}
                {(s.plates?.length || 0) > 1 ? ` · ${s.plates!.length} plates` : ''}
              </Typography>
            </Button>
          ))}
        </Box>
      </Stack>

      {/* Center: tools + canvas + isotherm legend */}
      <Stack spacing={1} flex={1} minWidth={0} minHeight={0} sx={{ height: '100%', overflow: 'hidden' }}>
        {!session ? (
          <Typography color="text.secondary" sx={{ mt: 2 }}>
            Pick a system to edit the diagram.
            {isAdmin
              ? ' Confirm writes the reviewed system, including curve fits, into the dataset.'
              : ' Guest edits are not saved to the server; log in as admin to Confirm.'}
          </Typography>
        ) : (
          <>
            {aqueousSeed &&
              (() => {
                const salt =
                  filtered.find((s) => s.id === selectedSaltId) ||
                  (systems.data || []).find((s) => s.id === selectedSaltId) ||
                  (systems.data || []).find(
                    (s) =>
                      s.id === session.systemId ||
                      s.activeDraftId === session.systemId ||
                      (s.plates || []).some((p) => p.draftId === session.systemId),
                  );
                const plates = salt?.plates || [];
                if (plates.length < 2) return null;
                return (
                  <ToggleButtonGroup
                    exclusive
                    size="small"
                    value={session.systemId}
                    onChange={(_, draftId: string | null) => {
                      if (!draftId || !salt) return;
                      const plate = plates.find((p) => p.draftId === draftId);
                      openSystem.mutate({
                        ...salt,
                        id: salt.id,
                        activeDraftId: draftId,
                        draftSource: plate?.draftSource || salt.draftSource,
                      });
                    }}
                    sx={{ alignSelf: 'flex-start' }}
                  >
                    {plates.map((plate) => (
                      <ToggleButton
                        key={plate.draftId}
                        value={plate.draftId}
                        sx={{ textTransform: 'none', fontSize: 12, px: 1.25 }}
                      >
                        {plate.label || plate.draftId}
                      </ToggleButton>
                    ))}
                  </ToggleButtonGroup>
                );
              })()}
            <ToolTiles
              tool={tool === 'seed-boundary' || tool === 'seed-isotherm' ? 'seed' : tool}
              onTool={handleTool}
              seedKind={seedKind}
              onSeedKind={setSeedKind}
              aqueousSeed={aqueousSeed}
              seedCount={seedCount}
              canDelete={canDelete}
              selectionCount={selectionCount}
              deleteLabel={
                selectedCurve
                  ? `Delete ${selectedCurve.kind} #${selectedCurve.index}`
                  : undefined
              }
              busy={openSystem.isPending}
              undoDepth={session.undoDepth ?? 0}
              canConfirm={isAdmin && session.validation?.canConfirm !== false && !session.viewingConfirmed}
              hasConfirmed={Boolean(session.hasConfirmed)}
              viewingConfirmed={Boolean(session.viewingConfirmed)}
              onUndo={() => void doUndo()}
              onViewConfirmed={async () => {
                const latest = latestSession || session;
                setLatestSession(latest);
                const q = new URLSearchParams({ adapterId: latest.adapterId || adapterId });
                if (latest.draftSource) q.set('draftSource', latest.draftSource);
                const confirmed = isAdmin && latest.persistence === 'server'
                  ? ((await seClient.get(`/review/sessions/${latest.id}/confirmed`)).data as ReviewSession)
                  : ((await seClient.get(`/review/drafts/${encodeURIComponent(latest.systemId)}/confirmed?${q}`)).data as ReviewSession);
                confirmed.persistence = latest.persistence;
                confirmed.hasConfirmed = true;
                confirmed.viewingConfirmed = true;
                confirmed.validation = { ...(confirmed.validation || {}), canConfirm: false };
                setSession(confirmed);
                setStatus(`Viewing confirmed ${latest.systemId}`);
              }}
              onBackToLatest={() => {
                if (latestSession) {
                  setSession(latestSession);
                  setStatus(`Latest ${latestSession.systemId}`);
                }
              }}
              onRollbackConfirmed={async () => {
                if (!isAdmin || session.persistence !== 'server') return;
                const res = await seClient.post(`/review/sessions/${session.id}/rollback-confirmed`);
                const next = res.data as ReviewSession;
                next.persistence = 'server';
                setLatestSession(next);
                setSession(next);
                setStatus(`Rolled back ${next.systemId} to the confirmed version`);
              }}
              onClearHistory={async () => {
                if (!isAdmin || session.persistence !== 'server') return;
                const res = await seClient.post(`/review/sessions/${session.id}/clear-history`);
                const data = res.data as { session?: ReviewSession };
                if (data.session) {
                  data.session.persistence = 'server';
                  setLatestSession(data.session);
                  setSession(data.session);
                }
                setStatus(`Cleared intermediate history for ${session.systemId}`);
              }}
              onConfirm={async () => {
                if (!isAdmin) return;
                const res = await seClient.post(`/review/sessions/${session.id}/confirm`);
                const data = res.data as {
                  session?: ReviewSession;
                  datasetJson?: string;
                  summary?: { n_liquidus?: number; n_fits?: number };
                };
                if (data.session) {
                  data.session.persistence = 'server';
                  data.session.hasConfirmed = true;
                  setLatestSession(data.session);
                  setSession(data.session);
                }
                const fits = data.summary?.n_fits ?? 0;
                const curves = data.summary?.n_liquidus ?? 0;
                const where = data.datasetJson ? ` → ${data.datasetJson}` : '';
                setStatus(`Confirmed dataset${where} (${curves} curves, ${fits} fits)`);
              }}
              onDeleteSelection={requestDeleteSelection}
              onCommitSeed={requestCommitSeed}
              onCancelSeed={requestCancelSeed}
              status={
                status ||
                `${session.systemId} · ${session.draftSource || ''} · undo ${session.undoDepth ?? 0}`
              }
            />

            <Stack
              direction={{ xs: 'column', md: 'row' }}
              spacing={1}
              sx={{ flex: 1, minHeight: 0, overflow: 'hidden' }}
              alignItems="stretch"
            >
              <Box
                sx={{
                  flex: '1 1 0%',
                  minWidth: 0,
                  minHeight: 0,
                  height: { md: '100%' },
                  display: 'flex',
                  flexDirection: 'column',
                }}
              >
                <ReviewCanvas
                  session={session}
                  tool={canvasTool}
                  opacity={opacity}
                  onSession={setSessionAndPersist}
                  onStatus={setStatus}
                  externalCurveIndex={externalCurveIndex}
                  invariantDraftId={invariantId}
                  focusInvariantId={focusInvariantId}
                  focusFieldName={focusFieldName}
                  onRegisterDelete={registerDelete}
                  onRegisterCommitSeed={registerCommitSeed}
                  onRegisterCancelSeed={registerCancelSeed}
                  seedField={seedField}
                  seedTemperatureC={seedTemperatureC}
                  axisTemperatureC={axisTemperatureC}
                  axisCompositionWt={axisCompositionWt}
                  onSeedCount={setSeedCount}
                  onSelectionChange={handleSelectionChange}
                  onUndo={() => void doUndo()}
                  onSeedCommitted={(curve) => {
                    setSelectedCurve(curve);
                    setExternalCurveIndex(curve.index);
                    setFocusInvariantId(null);
                    setTool('select');
                  }}
                />
              </Box>
              <IsothermLegend session={session} />
              <ReviewSidePanel
                session={session}
                busy={openSystem.isPending}
                isAdmin={isAdmin}
                selectedCurve={selectedCurve}
                selectedPointIds={selectedPointIds}
                onCurveIndexChange={(index) => {
                  setSelectedCurve((prev) => (prev ? { ...prev, index } : null));
                  setExternalCurveIndex(index);
                }}
                onClearCurve={() => {
                  setSelectedCurve(null);
                  setExternalCurveIndex(null);
                }}
                onDeleteCurve={requestDeleteSelection}
                selectedInvariantId={focusInvariantId}
                onSelectInvariant={(id) => {
                  setFocusInvariantId(id);
                  if (id) {
                    setFocusFieldName(null);
                    setTool('select');
                  }
                }}
                selectedField={focusFieldName}
                onSelectField={(name) => {
                  setFocusFieldName(name);
                  if (name) {
                    setFocusInvariantId(null);
                    setTool('select');
                  }
                }}
                onSession={setSessionAndPersist}
                onStatus={setStatus}
                opacity={opacity}
                onOpacity={setOpacity}
                onAnalyze={() => void runAnalyze()}
                onClearUnused={async () => {
                  const next = await mutateReviewSession(
                    session,
                    '/points/clear-unused',
                  );
                  setSessionAndPersist(next);
                  const c = next.lastClearUnused;
                  setStatus(
                    c
                      ? `Cleared unused: −${c.removedNodes ?? 0} nodes, −${c.removedInvariants ?? 0} invariants`
                      : next.lastAddNote || 'Cleared unused points',
                  );
                }}
                onNormalizePoints={
                  isAdmin
                    ? async () => {
                        const next = await mutateReviewSession(
                          session,
                          '/points/normalize',
                        );
                        setSessionAndPersist(next);
                        const n = next.lastNormalizePoints;
                        setStatus(
                          n
                            ? `Normalized: ${n.clusters ?? 0} clusters, replaced ${n.replaced ?? 0}`
                            : 'Normalized points',
                        );
                      }
                    : undefined
                }
                onRepositionInvariants={async () => {
                  if (!isAdmin) return;
                  const next = await mutateReviewSession(
                    session,
                    '/invariants/reposition',
                  );
                  setSessionAndPersist(next);
                  setStatus('Invariants repositioned from composition');
                }}
                onRestoreInvariants={async () => {
                  if (!isAdmin) return;
                  const next = await mutateReviewSession(
                    session,
                    '/invariants/restore',
                  );
                  setSessionAndPersist(next);
                  setStatus('Invariants restored from disk draft');
                }}
                onReload={async () => {
                  if (!isAdmin) return;
                  const res = await seClient.post(
                    `/review/sessions/${session.id}/reload-draft`,
                    {},
                  );
                  const next = res.data as ReviewSession;
                  next.persistence = 'server';
                  setSession(next);
                  setStatus('Draft reloaded');
                }}
                onGuidance={async () => {
                  if (!isAdmin) return;
                  const res = await seClient.post(
                    `/review/sessions/${session.id}/guidance/refresh`,
                  );
                  const next = res.data as ReviewSession;
                  next.persistence = 'server';
                  setSession(next);
                }}
                seedField={seedField}
                onSeedField={setSeedField}
                seedTemperatureC={seedTemperatureC}
                onSeedTemperatureC={setSeedTemperatureC}
                seedingIsotherm={tool === 'seed' && seedKind === 'isotherm'}
                seedingFreezing={tool === 'seed' && seedKind === 'freezing'}
                seedingBoiling={tool === 'seed' && seedKind === 'boiling'}
                aqueous={aqueousSeed}
                axisTemperatureC={axisTemperatureC}
                onAxisTemperatureC={setAxisTemperatureC}
                axisCompositionWt={axisCompositionWt}
                onAxisCompositionWt={setAxisCompositionWt}
                onCorrectAxis={() => {
                  setTool('axis');
                  setStatus(
                    `Click the ${axisCompositionWt}% point at ${axisTemperatureC} °C on the axis`,
                  );
                }}
              />
            </Stack>
          </>
        )}

        {session?.guidance?.cards && session.guidance.cards.length > 0 && (
          <Box
            sx={{
              maxHeight: 100,
              overflow: 'auto',
              borderTop: '1px solid',
              borderColor: 'divider',
              pt: 1,
            }}
          >
            {session.guidance.cards.slice(0, 4).map((c) => (
              <Typography key={String(c.id)} variant="caption" display="block">
                <strong>{String(c.title)}</strong> — {String(c.body)}
              </Typography>
            ))}
          </Box>
        )}
      </Stack>

      <JobOverlay open={jobOpen} title={jobTitle} log={jobLog} onClose={() => setJobOpen(false)} />
    </Stack>
  );
}
