import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { buildInfo } from './build-info.mjs'

const info = buildInfo(new URL('.', import.meta.url))

export default defineConfig({
  plugins: [react(), tailwindcss(), {
    name: 'pharos-build-info',
    generateBundle() { this.emitFile({ type: 'asset', fileName: 'build-info.json', source: JSON.stringify(info, null, 2) + '\n' }) },
  }],
  define: { __PHAROS_BUILD__: JSON.stringify(info) },
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
  test: { environment: 'jsdom', setupFiles: ['./src/test-setup.ts'], globals: true },
})
