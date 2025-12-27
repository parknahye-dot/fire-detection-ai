import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

export default defineConfig({
  plugins: [vue()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
  },
  // ✅ FE는 항상 상대경로(/api)만 사용
  // ✅ 개발환경에서는 Vite proxy로 BE(localhost:8000)에 전달
  server: {
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        // ws는 나중(이벤트 푸시 단계) 붙일 때 켜도 되지만
        // 지금 미리 켜둬도 문제 없음
        ws: true,
      },
    },
  },
})
