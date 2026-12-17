import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// The chat screen talks to server.py, so /api is forwarded to it.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': process.env.API_URL || 'http://127.0.0.1:8000' } },
});
