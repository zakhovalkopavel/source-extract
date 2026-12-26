import {
  AppBar,
  Box,
  Button,
  Container,
  Menu,
  MenuItem,
  Toolbar,
  Typography,
} from '@mui/material';
import { useEffect, useState } from 'react';
import { NavLink, Navigate, Route, Routes } from 'react-router-dom';
import { AdaptersPage } from '../pages/AdaptersPage';
import { CommandsPage } from '../pages/CommandsPage';
import { HistoryPage } from '../pages/HistoryPage';
import { JobsPage } from '../pages/JobsPage';
import { ModelsPage } from '../pages/ModelsPage';
import { OcrPage } from '../pages/OcrPage';
import { FiguresPage } from '../pages/FiguresPage';
import { ReviewPage } from '../pages/ReviewPage';
import { ensureFreshAdminAccessToken } from '../shared/auth/admin-token-refresh';
import { ADMIN_TOKEN_REFRESH } from '../shared/auth/admin-token-refresh.constants';
import { AdminTokenRefreshTick } from '../shared/auth/admin-token-refresh-tick';
import { isAdminAuthenticated } from '../shared/auth/read-admin-token';

/**
 * Host app chrome — URLs point at the main frontend / shared brand assets
 * (nginx `/brand/*`), never vendored into this repo.
 */
const MAIN_APP_URL = import.meta.env.VITE_MAIN_APP_URL ?? '/';
const MAIN_APP_NAME = import.meta.env.VITE_MAIN_APP_NAME ?? 'Thermosolver';
const MAIN_APP_LOGO_URL =
  import.meta.env.VITE_MAIN_APP_LOGO_URL ?? '/brand/app-icon-64.png';
const MAIN_APP_HEADER_BG_URL =
  import.meta.env.VITE_MAIN_APP_HEADER_BG_URL ?? '/brand/mesh-bg.jpg';
const MAIN_APP_FONT_FAMILY =
  import.meta.env.VITE_MAIN_APP_FONT_FAMILY ?? "'Anta', sans-serif";

const PRIMARY_NAV = [
  { to: '/adapters', label: 'Sources' },
  { to: '/review', label: 'Diagrams' },
  { to: '/figures', label: 'Figures' },
] as const;

const ADVANCED_NAV = [
  { to: '/commands', label: 'Commands' },
  { to: '/jobs', label: 'Jobs' },
  { to: '/ocr', label: 'OCR' },
  { to: '/history', label: 'History' },
  { to: '/models', label: 'Models' },
] as const;

export function App() {
  const isAdmin = isAdminAuthenticated();
  const [advancedAnchor, setAdvancedAnchor] = useState<null | HTMLElement>(null);
  const [showAdvanced, setShowAdvanced] = useState(
    () => isAdmin && localStorage.getItem('se-advanced') === '1',
  );

  useEffect(() => {
    if (!isAdminAuthenticated()) {
      return;
    }
    return AdminTokenRefreshTick.start(async () => {
      await ensureFreshAdminAccessToken();
    }, ADMIN_TOKEN_REFRESH.TICK_INTERVAL_MS);
  }, []);

  return (
    <Box sx={{ height: '100vh', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
      <AppBar
        position="sticky"
        elevation={0}
        sx={{
          backgroundImage: [
            'linear-gradient(rgba(15, 18, 28, 0.3), rgba(15, 18, 28, 0.2))',
            `url(${MAIN_APP_HEADER_BG_URL})`,
          ].join(', '),
          backgroundSize: 'cover',
          backgroundPosition: 'center',
          backgroundRepeat: 'no-repeat',
        }}
      >
        <Toolbar>
          <Box
            component="a"
            href={MAIN_APP_URL}
            aria-label={`${MAIN_APP_NAME} home`}
            sx={{
              display: 'flex',
              alignItems: 'center',
              color: 'inherit',
              textDecoration: 'none',
              mr: 4,
              minWidth: 0,
            }}
          >
            <Box
              component="img"
              src={MAIN_APP_LOGO_URL}
              alt=""
              sx={{
                width: 64,
                height: 64,
                mr: 1.5,
                flexShrink: 0,
                objectFit: 'contain',
                aspectRatio: '1 / 1',
                display: 'block',
              }}
            />
            <Typography
              variant="h6"
              component="span"
              sx={{ fontWeight: 400, fontFamily: MAIN_APP_FONT_FAMILY }}
            >
              {MAIN_APP_NAME}
            </Typography>
          </Box>
          <Typography variant="h6" sx={{ mr: 2, fontWeight: 700, letterSpacing: 0.2 }}>
            Source Extractor
          </Typography>
          {PRIMARY_NAV.map((item) => (
            <Button
              key={item.to}
              component={NavLink}
              to={item.to}
              color="inherit"
              sx={{ '&.active': { bgcolor: 'rgba(255,255,255,0.18)' } }}
            >
              {item.label}
            </Button>
          ))}
          <Box sx={{ flex: 1 }} />
          {isAdmin && showAdvanced ? (
            <>
              <Button
                color="inherit"
                size="small"
                sx={{ textTransform: 'none', opacity: 0.85 }}
                onClick={(e) => setAdvancedAnchor(e.currentTarget)}
              >
                Advanced
              </Button>
              <Menu
                anchorEl={advancedAnchor}
                open={Boolean(advancedAnchor)}
                onClose={() => setAdvancedAnchor(null)}
              >
                {ADVANCED_NAV.map((item) => (
                  <MenuItem
                    key={item.to}
                    component={NavLink}
                    to={item.to}
                    onClick={() => setAdvancedAnchor(null)}
                  >
                    {item.label}
                  </MenuItem>
                ))}
                <MenuItem
                  onClick={() => {
                    localStorage.removeItem('se-advanced');
                    setShowAdvanced(false);
                    setAdvancedAnchor(null);
                  }}
                >
                  Hide advanced
                </MenuItem>
              </Menu>
            </>
          ) : isAdmin ? (
            <Button
              color="inherit"
              size="small"
              sx={{ textTransform: 'none', opacity: 0.55 }}
              onClick={() => {
                localStorage.setItem('se-advanced', '1');
                setShowAdvanced(true);
              }}
              title="Commands, Jobs, OCR, History, Models"
            >
              …
            </Button>
          ) : (
            <Typography variant="caption" sx={{ opacity: 0.7, mr: 1 }}>
              Guest
            </Typography>
          )}
        </Toolbar>
      </AppBar>
      <Container
        maxWidth={false}
        sx={{
          py: 1,
          px: { xs: 1, md: 2 },
          flex: 1,
          minHeight: 0,
          display: 'flex',
          flexDirection: 'column',
        }}
      >
        <Routes>
          <Route path="/" element={<Navigate to="/review" replace />} />
          <Route path="/adapters" element={<AdaptersPage />} />
          <Route path="/review" element={<ReviewPage />} />
          <Route path="/figures" element={<FiguresPage />} />
          <Route
            path="/commands"
            element={isAdmin ? <CommandsPage /> : <Navigate to="/review" replace />}
          />
          <Route
            path="/jobs"
            element={isAdmin ? <JobsPage /> : <Navigate to="/review" replace />}
          />
          <Route
            path="/jobs/:jobId"
            element={isAdmin ? <JobsPage /> : <Navigate to="/review" replace />}
          />
          <Route
            path="/ocr"
            element={isAdmin ? <OcrPage /> : <Navigate to="/review" replace />}
          />
          <Route
            path="/history"
            element={isAdmin ? <HistoryPage /> : <Navigate to="/review" replace />}
          />
          <Route
            path="/models"
            element={isAdmin ? <ModelsPage /> : <Navigate to="/review" replace />}
          />
        </Routes>
      </Container>
    </Box>
  );
}
