/// <reference types="vitest/config" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// Dev server proxies API calls to the backend so the browser talks same-origin —
// required for the httpOnly session cookie to work (SameSite=Lax blocks cross-site cookies).
const backendTarget = process.env.VITE_BACKEND_PROXY_TARGET ?? 'http://127.0.0.1:8100'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '127.0.0.1',
    port: 5173,
    proxy: {
      '/api': { target: backendTarget, changeOrigin: true },
      '/health': { target: backendTarget, changeOrigin: true },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false, // do not ship full source maps to production builds
  },
  test: {
    environment: 'jsdom',
    setupFiles: './src/test/setup.ts',
    css: false,
    include: ['src/**/*.test.{ts,tsx}'],
    globals: false,
  },
})
