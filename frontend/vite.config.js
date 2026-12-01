import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// While you develop (npm run dev, http://localhost:5173) every /api/... call
// is forwarded to the Python backend on port 8000.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
})
