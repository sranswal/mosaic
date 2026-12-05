import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// API target for the dev proxy. Local backend by default; set VITE_API_TARGET in frontend/.env.local to point
// at a deployed backend, e.g. VITE_API_TARGET=https://mosaic-a4y1.onrender.com
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const target = env.VITE_API_TARGET || 'http://localhost:8000'
  return {
    plugins: [react()],
    server: { proxy: { '/api': { target, changeOrigin: true, rewrite: p => p.replace(/^\/api/, '') } } },
  }
})
