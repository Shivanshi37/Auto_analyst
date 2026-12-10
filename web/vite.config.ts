import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'node:path'

/**
 * The FastAPI backend mounts every gateway route under `/api/v1`
 * (see app/main.py -> include_router(prefix="/api/v1")).
 *
 * In dev we proxy `/api` to the backend so the browser makes
 * same-origin requests. This keeps cookies/headers simple and
 * removes any dependence on the backend CORS configuration.
 */
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const backend = env.VITE_BACKEND_URL || 'http://127.0.0.1:8000'

  return {
    plugins: [react()],
    resolve: {
      alias: {
        '@': path.resolve(__dirname, './src'),
      },
    },
    server: {
      port: 5173,
      strictPort: false,
      proxy: {
        '/api': {
          target: backend,
          changeOrigin: true,
          // Uploads of large PDFs can exceed the default timeout.
          timeout: 1000 * 60 * 10,
          proxyTimeout: 1000 * 60 * 10,
        },
      },
    },
    build: {
      outDir: 'dist',
      sourcemap: true,
      chunkSizeWarningLimit: 900,
      rollupOptions: {
        output: {
          manualChunks: {
            react: ['react', 'react-dom'],
            markdown: ['react-markdown', 'remark-gfm', 'remark-math', 'rehype-katex', 'rehype-highlight'],
          },
        },
      },
    },
  }
})
