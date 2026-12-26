import { Box, Button, Dialog, DialogActions, DialogContent, DialogTitle, Typography } from '@mui/material';

type Props = {
  open: boolean;
  path: string;
  content: string;
  onClose: () => void;
};

export function FigureDatasetView({ open, path, content, onClose }: Props) {
  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="md">
      <DialogTitle>Dataset file</DialogTitle>
      <DialogContent>
        <Typography variant="body2" sx={{ mb: 1 }}>
          {path}
        </Typography>
        <Box
          component="pre"
          sx={{
            m: 0,
            p: 1,
            maxHeight: 480,
            overflow: 'auto',
            bgcolor: '#f7f7f7',
            fontSize: 12,
            whiteSpace: 'pre-wrap',
          }}
        >
          {content}
        </Box>
      </DialogContent>
      <DialogActions>
        <Button onClick={onClose}>Close</Button>
      </DialogActions>
    </Dialog>
  );
}
