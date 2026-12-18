import { createTheme } from '@mui/material/styles';

// TELUS purple. The page follows the OS light/dark setting (see main.jsx).
const base = {
  shape: { borderRadius: 12 },
  typography: {
    fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif",
    button: { textTransform: 'none', fontWeight: 600 },
  },
};

export const themes = {
  light: createTheme({ ...base, palette: { mode: 'light', primary: { main: '#4b286d' }, background: { default: '#f5f4f7', paper: '#ffffff' } } }),
  dark: createTheme({ ...base, palette: { mode: 'dark', primary: { main: '#9b72cf' }, background: { default: '#17141c', paper: '#221e29' } } }),
};
