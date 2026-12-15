import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,   // fail if 5173 is taken, instead of moving to 5174 (CORS only allows 5173)
  },
})