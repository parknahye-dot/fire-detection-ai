import { createApp } from 'vue'
import App from './App.vue'
import router from './router'

/* 🌐 전역 스타일 (프로그램 UI 기준) */
import './style.css'

/* 🎨 아이콘 */
import 'bootstrap-icons/font/bootstrap-icons.css'

createApp(App)
  .use(router)
  .mount('#app')
