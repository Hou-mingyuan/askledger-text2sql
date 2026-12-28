import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    strictPort: true,
    proxy: {
      '^/(ask|examples|schema|health)$': 'http://127.0.0.1:8000',
    },
  },
})
