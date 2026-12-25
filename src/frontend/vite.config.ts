import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Match the API segment only, so client routes like /apiary use the Vite shell.
const proxy = { '^/api(?:/|\\?|$)': 'http://localhost:5296' }

export default defineConfig({
  server: { proxy },
  preview: { proxy },
  plugins: [react()],
})
