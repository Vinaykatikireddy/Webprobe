import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],

  base: '/webprobe/',

  server: {
    port: 3000,
    proxy: {
      '/webprobe/api': {
        target: 'http://127.0.0.1:7862',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/webprobe\/api/, ''),
      },
    },
  },
  envDir: '../',
  build: {
    outDir: 'dist',
    sourcemap: true,
  },
})