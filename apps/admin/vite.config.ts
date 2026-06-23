import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
import { fileURLToPath, URL } from 'node:url'

export default defineConfig(({ mode }) => {
  const rootEnv = loadEnv(mode, '../../config', '')
  const apiPort = rootEnv.API_PORT || process.env.API_PORT || '8088'
  const apiTarget = `http://127.0.0.1:${apiPort}`
  const proxy = {
    '/api': { target: apiTarget, changeOrigin: true },
    '/health': { target: apiTarget, changeOrigin: true },
  }
  return {
    plugins: [vue()],
    resolve: {
      alias: { '@': fileURLToPath(new URL('./src', import.meta.url)) },
    },
    server: { port: 5173, proxy },
    preview: { port: 5173, proxy },
  }
})
