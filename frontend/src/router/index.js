import { createRouter, createWebHashHistory } from 'vue-router'

import LoginPage from '../view/LoginPage.vue'
import JoinPage from '../view/JoinPage.vue'
import FindIDPage from '../view/FindID.vue'
import FindPWPage from '../view/FindPW.vue'
import ResetPWPage from '../view/ResetPW.vue'
import Main from '../view/Main.vue'

import CCTVView from '../view/CCTVView.vue'
import ManageView from '../view/ManageView.vue'
import ChartView from '../view/ChartView.vue'
import ProfileView from '../view/ProfileView.vue'

const routes = [
  /* 로그인 & 계정 */
  { path: '/', name: 'Login', component: LoginPage },
  { path: '/join', name: 'Join', component: JoinPage },
  { path: '/findid', name: 'FindID', component: FindIDPage },
  { path: '/findpw', name: 'FindPW', component: FindPWPage },
  { path: '/resetpw', name: 'ResetPW', component: ResetPWPage },

  /* 🔥 프로그램 프레임 */
  {
    path: '/app',
    component: Main,
    children: [
      { path: '', redirect: { name: 'cctv' } },
      { path: 'cctv', name: 'cctv', component: CCTVView },
      { path: 'manage', name: 'manage', component: ManageView },
      { path: 'chart', name: 'chart', component: ChartView },
      { path: 'profile', name: 'profile', component: ProfileView },
    ]
  }
]

const router = createRouter({
  history: createWebHashHistory(),
  routes
})

export default router
