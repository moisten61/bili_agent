import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  base: '/',
  build: {
    outDir: '../dist',
    emptyOutDir: true,
    assetsDir: 'static',
  },
  server: {
    port: 7001,
    proxy: {
      '/agents': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/sessions': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/api/skills': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
});
