import {
  Accordion,
  AccordionDetails,
  AccordionSummary,
  Button,
  Box,
  Divider,
  MenuItem,
  Stack,
  TextField,
  Typography,
} from '@mui/material';
import ExpandMoreIcon from '@mui/icons-material/ExpandMore';
import type { ViewOpacity } from './canvas/curveStyles';
import { CurveEditPanel } from './CurveEditPanel';
import { InvariantEditPanel } from './InvariantEditPanel';
import { ReviewLists } from './ReviewLists';
import { formatPlotTemperature } from './format-plot-temperature';
import { selectedPointReading } from './selected-point-reading';
import type { ReviewSession, SelectedCurve } from './types';
import { ViewOptions } from './ViewOptions';

type Props = {
  session: ReviewSession;
  busy?: boolean;
  /** When false, Analyze / reload / restore / guidance are hidden. */
  isAdmin?: boolean;
  selectedCurve?: SelectedCurve | null;
  /** Discussable ids for the current point or node selection. */
  selectedPointIds?: string[];
  onCurveIndexChange?: (index: number) => void;
  onClearCurve?: () => void;
  /** Delete the whole selected curve. */
  onDeleteCurve?: () => void;
  selectedInvariantId?: string | null;
  onSelectInvariant?: (id: string | null) => void;
  selectedField?: string | null;
  onSelectField?: (name: string | null) => void;
  onSession: (s: ReviewSession) => void;
  onStatus: (msg: string) => void;
  opacity: ViewOpacity;
  onOpacity: (o: ViewOpacity) => void;
  onAnalyze: () => void;
  onClearUnused?: () => void;
  onNormalizePoints?: () => void;
  onRepositionInvariants: () => void;
  onRestoreInvariants: () => void;
  onReload: () => void;
  onGuidance: () => void;
  seedField?: string;
  onSeedField?: (v: string) => void;
  seedTemperatureC?: string;
  onSeedTemperatureC?: (v: string) => void;
  seedingIsotherm?: boolean;
  seedingFreezing?: boolean;
  seedingBoiling?: boolean;
  aqueous?: boolean;
  axisTemperatureC?: string;
  onAxisTemperatureC?: (value: string) => void;
  axisCompositionWt?: string;
  onAxisCompositionWt?: (value: string) => void;
  onCorrectAxis?: () => void;
};

export function ReviewSidePanel({
  session,
  busy,
  isAdmin = false,
  selectedCurve = null,
  selectedPointIds = [],
  onCurveIndexChange,
  onClearCurve,
  onDeleteCurve,
  selectedInvariantId = null,
  onSelectInvariant,
  selectedField = null,
  onSelectField,
  onSession,
  onStatus,
  opacity,
  onOpacity,
  onAnalyze,
  onClearUnused,
  onNormalizePoints,
  onRepositionInvariants,
  onRestoreInvariants,
  onReload,
  onGuidance,
  seedField = '',
  onSeedField,
  seedTemperatureC = '1500',
  onSeedTemperatureC,
  seedingIsotherm = false,
  seedingFreezing = false,
  seedingBoiling = false,
  aqueous = false,
  axisTemperatureC = '0',
  onAxisTemperatureC,
  axisCompositionWt = '0',
  onAxisCompositionWt,
  onCorrectAxis,
}: Props) {
  return (
    <Stack
      spacing={1.25}
      sx={{
        width: { xs: '100%', md: 280 },
        flex: { xs: '0 0 auto', md: '0 0 auto' },
        minHeight: 0,
        maxHeight: { xs: 120, md: '100%' },
        overflow: 'auto',
        pr: 0.5,
      }}
    >
      {selectedPointIds.length > 0 && (
        <Stack spacing={0.25}>
          <Typography variant="caption" color="text.secondary">
            Selected id
          </Typography>
          {selectedPointIds.map((id) => {
            const reading = selectedPointReading(id, session.view);
            return (
              <Stack key={id} spacing={0}>
                <Typography variant="body2" sx={{ userSelect: 'text', fontFamily: 'monospace' }}>
                  {reading.id}
                  {reading.temperature_C != null && Number.isFinite(reading.temperature_C) ? (
                    <Box component="span" sx={{ color: 'text.secondary', ml: 0.5 }}>
                      {formatPlotTemperature(reading.temperature_C)}°C
                    </Box>
                  ) : null}
                </Typography>
                {reading.composition ? (
                  <Typography variant="caption" color="text.secondary" sx={{ userSelect: 'text' }}>
                    {reading.composition}
                  </Typography>
                ) : null}
              </Stack>
            );
          })}
        </Stack>
      )}
      {aqueous && (
        <Stack spacing={0.75} sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1, p: 1 }}>
          <Typography variant="caption" color="text.secondary">
            Axis point
          </Typography>
          <TextField
            size="small"
            label="Tick °C"
            value={axisTemperatureC}
            onChange={(e) => onAxisTemperatureC?.(e.target.value)}
            fullWidth
          />
          <TextField
            size="small"
            label="Axis wt%"
            value={axisCompositionWt}
            onChange={(e) => onAxisCompositionWt?.(e.target.value)}
            fullWidth
          />
          <Button size="small" variant="outlined" onClick={() => onCorrectAxis?.()}>
            Correct tick
          </Button>
          <Typography variant="caption" color="text.secondary">
            Click the printed point on the temperature axis. That click sets both
            the temperature and the composition, and both scales shift with the
            frame lean. 0% is 100% H2O. Use another wt% when the plot does not
            start at pure water. 0 °C also sets L0.0 there; 100 °C sets the
            boiling end on that axis.
          </Typography>
        </Stack>
      )}
      {(selectedInvariantId || selectedCurve) && (
        <Stack spacing={1}>
          {selectedInvariantId && (
            <InvariantEditPanel
              session={session}
              invariantId={selectedInvariantId}
              busy={busy}
              onSession={onSession}
              onStatus={onStatus}
              onInvariantId={(id) => onSelectInvariant?.(id)}
              onCancel={() => onSelectInvariant?.(null)}
            />
          )}
          {selectedCurve && !selectedInvariantId && (
            <CurveEditPanel
              session={session}
              selected={selectedCurve}
              busy={busy}
              onSession={onSession}
              onStatus={onStatus}
              onSelectedIndex={onCurveIndexChange}
              onCancel={() => onClearCurve?.()}
              onDelete={onDeleteCurve}
            />
          )}
          <Divider />
        </Stack>
      )}

      {seedingFreezing && (
        <Stack spacing={0.75} sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1, p: 1 }}>
          <Typography variant="caption" color="text.secondary">
            Seed freezing — solid phase along the SLE line
          </Typography>
          <TextField
            size="small"
            select
            label="Solid phase"
            value={seedField}
            onChange={(e) => onSeedField?.(e.target.value)}
            fullWidth
          >
            {(session.phases || [])
              .filter((p) => p !== 'boiling')
              .map((p) => (
                <MenuItem key={p} value={p}>
                  {p}
                </MenuItem>
              ))}
          </TextField>
        </Stack>
      )}

      {seedingBoiling && (
        <Typography variant="caption" color="text.secondary">
          Seed boiling — liquid–vapour curve of the solution
        </Typography>
      )}

      {seedingIsotherm && (
        <Stack spacing={0.75} sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1, p: 1 }}>
          <Typography variant="caption" color="text.secondary">
            Seed isotherm — field &amp; °C
          </Typography>
          <TextField
            size="small"
            label="Field"
            value={seedField}
            onChange={(e) => onSeedField?.(e.target.value)}
            placeholder={session.phases?.[0] || 'field'}
            fullWidth
          />
          <TextField
            size="small"
            label="Temperature °C"
            type="number"
            value={seedTemperatureC}
            onChange={(e) => onSeedTemperatureC?.(e.target.value)}
            fullWidth
          />
        </Stack>
      )}

      <ReviewLists
        session={session}
        selectedInvariantId={selectedInvariantId}
        onSelectInvariant={(id) => onSelectInvariant?.(id)}
        selectedField={selectedField}
        onSelectField={(name) => onSelectField?.(name ?? null)}
      />

      <Stack direction="row" spacing={1}>
        {isAdmin && (
          <Button
            variant="contained"
            size="small"
            fullWidth
            disabled={busy}
            onClick={onAnalyze}
            title="Re-run full analysis (resets toward pipeline defaults)"
            sx={{ textTransform: 'none' }}
          >
            Analyze
          </Button>
        )}
        <Button
          variant="outlined"
          size="small"
          fullWidth
          disabled={busy || !onClearUnused}
          onClick={onClearUnused}
          title="Remove unused nodes/points off curves"
          sx={{ textTransform: 'none' }}
        >
          Clear unused
        </Button>
      </Stack>

      <Accordion disableGutters elevation={0} sx={{ border: '1px solid', borderColor: 'divider', borderRadius: 1, '&:before': { display: 'none' } }}>
        <AccordionSummary expandIcon={<ExpandMoreIcon />} sx={{ minHeight: 36, '& .MuiAccordionSummary-content': { my: 0.5 } }}>
          <Typography variant="caption" color="text.secondary">
            More actions
          </Typography>
        </AccordionSummary>
        <AccordionDetails sx={{ pt: 0 }}>
          <Stack spacing={0.75}>
            {isAdmin && (
              <>
                <Button size="small" variant="text" disabled={busy} onClick={onReload} sx={{ justifyContent: 'flex-start', textTransform: 'none' }}>
                  Reload draft
                </Button>
                <Button size="small" variant="text" disabled={busy} onClick={onRepositionInvariants} sx={{ justifyContent: 'flex-start', textTransform: 'none' }}>
                  Reposition invariants
                </Button>
                <Button size="small" variant="text" disabled={busy} onClick={onRestoreInvariants} sx={{ justifyContent: 'flex-start', textTransform: 'none' }} title="Reload I#/C# labels and merge missing invariants">
                  Restore invariants
                </Button>
                <Button size="small" variant="text" disabled={busy || !onNormalizePoints} onClick={onNormalizePoints} sx={{ justifyContent: 'flex-start', textTransform: 'none' }} title="Join near-duplicates by priority">
                  Normalize points
                </Button>
                <Button size="small" variant="text" disabled={busy} onClick={onGuidance} sx={{ justifyContent: 'flex-start', textTransform: 'none' }}>
                  Refresh guidance
                </Button>
              </>
            )}
            {!isAdmin && (
              <Typography variant="caption" color="text.secondary">
                Guest mode — log in at /admin to Analyze or Confirm.
              </Typography>
            )}
            {session.diagramKind && (
              <Typography variant="caption" color="text.secondary">
                Kind: {session.diagramKind}
              </Typography>
            )}
            <Divider />
            <ViewOptions opacity={opacity} onOpacity={onOpacity} session={session} />
          </Stack>
        </AccordionDetails>
      </Accordion>
    </Stack>
  );
}
