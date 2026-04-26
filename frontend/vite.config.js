import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/analytics': 'http://localhost:8000',
      '/logs': 'http://localhost:8000',
      '/ingest': 'http://localhost:8000'
    }
  }
})
