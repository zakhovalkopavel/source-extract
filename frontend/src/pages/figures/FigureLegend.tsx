import { Box, Stack, Typography } from '@mui/material';
import { useEffect, useState } from 'react';
import { seClient } from '../../shared/api/se-client';
import { FigureMarkIcon } from './FigureMarkIcon';
import { FIGURE_SERIES_COLORS, type FigureSeries } from './figure-types';

type Props = {
  series: FigureSeries[];
  activeId: string;
  highlightId: string | null;
  onPick: (seriesId: string) => void;
  onShowAll: () => void;
};

export function FigureLegend({ series, activeId, highlightId, onPick, onShowAll }: Props) {
  return (
    <Box sx={{ width: 220, overflow: 'auto', borderLeft: '1px solid #ddd', px: 1, py: 1 }}>
      <Typography variant="subtitle2" sx={{ mb: 1 }}>
        Legend
      </Typography>
      <Stack spacing={1}>
        <Box
          onClick={onShowAll}
          sx={{
            p: 0.5,
            cursor: 'pointer',
            border: highlightId ? '1px solid #ddd' : '2px solid #333',
            bgcolor: highlightId ? '#fff' : '#f4f1ea',
          }}
        >
          <Typography variant="caption">All series</Typography>
        </Box>
        {series.map((item, index) => (
          <LegendRow
            key={item.id}
            series={item}
            color={FIGURE_SERIES_COLORS[index % FIGURE_SERIES_COLORS.length]}
            active={item.id === (highlightId || activeId)}
            onPick={onPick}
          />
        ))}
      </Stack>
    </Box>
  );
}

function LegendRow({
  series,
  color,
  active,
  onPick,
}: {
  series: FigureSeries;
  color: string;
  active: boolean;
  onPick: (seriesId: string) => void;
}) {
  const [src, setSrc] = useState('');
  useEffect(() => {
    if (!series.legendUrl) return;
    let objectUrl = '';
    let cancelled = false;
    const path = series.legendUrl.replace(/^\/api\/v1\//, '');
    void seClient.get(path, { responseType: 'blob' }).then((res) => {
      if (cancelled) return;
      objectUrl = URL.createObjectURL(res.data as Blob);
      setSrc(objectUrl);
    });
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [series.legendUrl]);

  return (
    <Box
      onClick={() => onPick(series.id)}
      sx={{
        display: 'flex',
        alignItems: 'center',
        gap: 1,
        p: 0.5,
        cursor: 'pointer',
        border: active ? '2px solid #333' : '1px solid #ddd',
        bgcolor: active ? '#f4f1ea' : '#fff',
      }}
    >
      {src ? (
        <Box component="img" src={src} alt="" sx={{ width: 36, height: 36, objectFit: 'contain' }} />
      ) : (
        <Box sx={{ width: 36, height: 36, bgcolor: '#eee' }} />
      )}
      <FigureMarkIcon shape={series.shape} color={color} />
      <Typography variant="caption">
        {series.id} · {series.shape}
      </Typography>
    </Box>
  );
}
