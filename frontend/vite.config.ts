import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { config as loadDotenv } from 'dotenv'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { defineConfig } from 'vite'

const __dirname = path.dirname(fileURLToPath(import.meta.url))
const rootEnv = path.resolve(__dirname, '../.env.local')

// Shared monorepo env — same file pydantic-settings reads in the backend
loadDotenv({ path: rootEnv })

const apiBase = process.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8000'
const backendPort = process.env.BACKEND_PORT ?? '8000'
const backendHost = process.env.BACKEND_HOST ?? '127.0.0.1'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  envDir: path.resolve(__dirname, '..'),
  envPrefix: ['VITE_'],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: `http://${backendHost}:${backendPort}`,
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ''),
      },
    },
  },
  define: {
    'import.meta.env.VITE_API_BASE_URL': JSON.stringify(apiBase),
    'import.meta.env.APP_NAME': JSON.stringify(
      process.env.APP_NAME ?? 'Veltrix Appliances Analyst',
    ),
  },
})
