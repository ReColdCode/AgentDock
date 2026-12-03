import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// dev 代理到服务器上的 platform；生产由 nginx 同源反代（部署时 /api → 15000）
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': { target: 'http://192.168.6.97:15000', changeOrigin: true },
    },
  },
})
