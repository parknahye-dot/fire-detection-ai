<template>
  <header class="titlebar">
    <div class="titlebar-inner">

      <!-- 좌측 로고 -->
      <div class="left-logo">
        <img :src="FireSystemLogo" alt="Fire System Logo" />
      </div>

      <!-- 중앙 메뉴 아이콘 -->
      <div class="center-menu" v-if="isLoggedIn">
        <button
          :class="{ active: route.name === 'cctv' }"
          @click="go('cctv')"
          title="CCTV"
        >
          <i class="bi bi-camera-video"></i>
        </button>

        <button
          :class="{ active: route.name === 'manage' }"
          @click="go('manage')"
          title="관리"
        >
          <i class="bi bi-gear"></i>
        </button>

        <button
          :class="{ active: route.name === 'chart' }"
          @click="go('chart')"
          title="차트"
        >
          <i class="bi bi-bar-chart"></i>
        </button>

        <button
          :class="{ active: route.name === 'profile' }"
          @click="go('profile')"
          title="내 정보"
        >
          <i class="bi bi-person"></i>
        </button>
      </div>

      <!-- 드래그 영역 (시각용) -->
      <div class="drag-area"></div>

      <!-- 우측 창 제어 -->
      <div class="window-controls">
        <button class="win-btn" @click="emit('minimize')">
          <i class="bi bi-dash min-icon"></i>
        </button>
        <button class="win-btn" @click="emit('maximize')">
          <i class="bi bi-front max-icon"></i>
        </button>
        <button class="win-btn close" @click="emit('close')">
          <i class="bi bi-x close-icon"></i>
        </button>
      </div>

    </div>
  </header>
</template>

<script setup>
import FireSystemLogo from '../assets/FireSystemLogo.png'
import { useRouter, useRoute } from 'vue-router'

/* props */
defineProps({
  isLoggedIn: {
    type: Boolean,
    default: false
  }
})

/* emits */
const emit = defineEmits(['minimize', 'maximize', 'close'])

/* router */
const router = useRouter()
const route = useRoute()

/* 이동 함수 */
const go = (name) => {
  if (route.name !== name) {
    router.push({ name })
  }
}
</script>

<style scoped>
/* ===== TITLE BAR ===== */
.titlebar {
  position: fixed;
  top: 0;
  left: 0;
  width: 100%;
  height: 35px;
  background: #f3f3f3;
  border-bottom: 1px solid #d0d0d0;
  z-index: 9999;
}

.titlebar-inner {
  position: relative;
  height: 100%;
}

/* ===== LEFT LOGO ===== */
.left-logo {
  position: absolute;
  left: 8px;
  top: 0;
  height: 100%;
  display: flex;
  align-items: center;
  pointer-events: none;
}

.left-logo img {
  height: 30px;
}

/* ===== CENTER MENU ===== */
.center-menu {
  position: absolute;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  display: flex;
  gap: 8px;
}

.center-menu button {
  width: 30px;
  height: 30px;
  border: none;
  background: transparent;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.center-menu button:hover {
  background: #e5e5e5;
}

.center-menu button.active {
  background: #ffffff;

    box-shadow:
    0 4px 10px rgba(0, 0, 0, 0.15),
    0 1px 3px rgba(0, 0, 0, 0.1);
}

.center-menu i {
  font-size: 18px;
  color: #111;
}

/* ===== DRAG AREA ===== */
.drag-area {
  height: 100%;
}

/* ===== WINDOW CONTROLS ===== */
.window-controls {
  position: absolute;
  top: 0;
  right: 0;
  height: 100%;
  display: flex;
}

.win-btn {
  width: 46px;
  height: 100%;
  border: none;
  background: transparent;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.win-btn:hover {
  background: #e5e5e5;
}

.win-btn.close:hover {
  background: #e81123;
}

.win-btn.close:hover i {
  color: #fff;
}

.min-icon { font-size: 20px; }
.max-icon { font-size: 15px; }
.close-icon { font-size: 20px; }
</style>
