/// <reference types="vitest" />
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { resolve } from 'path'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
    },
  },
  test: {
    globals: true,
    environment: 'happy-dom',
    include: ['src/**/*.test.ts'],
  },
  css: {
    preprocessorOptions: {},
  },
  optimizeDeps: {
    include: ['monaco-editor'],
  },
  build: {
    cssMinify: 'esbuild',
    rollupOptions: {
      output: {
        manualChunks(id) {
          if (id.includes('monaco-editor')) return 'monaco'
        },
      },
    },
  },
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:8088',
        changeOrigin: true,
        selfHandleResponse: true,
        configure: (proxy) => {
          proxy.on('proxyRes', (proxyRes, req, res) => {
            const url = req.url || ''
            // SSE streaming: pipe chunk-by-chunk without buffering
            if (url.includes('/negotiate/stream') || url.includes('/pipeline/start-stream') || url.includes('/messages/stream')) {
              res.writeHead(proxyRes.statusCode, {
                'Content-Type': 'text/event-stream',
                'Cache-Control': 'no-cache',
                'Connection': 'keep-alive',
                'X-Accel-Buffering': 'no',
              })
              proxyRes.on('data', (chunk: Buffer) => {
                res.write(chunk)
                if (typeof (res as any).flush === 'function') {
                  (res as any).flush()
                }
              })
              proxyRes.on('end', () => res.end())
              proxyRes.on('error', () => res.end())
            } else {
              // Non-SSE: copy headers and pipe normally
              res.writeHead(proxyRes.statusCode || 502, proxyRes.headers)
              proxyRes.pipe(res)
            }
          })
        },
      },
    },
  },
})
