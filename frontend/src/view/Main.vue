<template>
  <!-- 프로그램 프레임 -->
  <TopBar :isLoggedIn="true" />

  <!-- 화면 영역 -->
  <div class="app-body">
    <router-view />
  </div>
</template>

<script setup>
import TopBar from '../components/TopBar.vue'
</script>

<style scoped>
.app-body {
  padding-top: 35px;   /* TopBar 높이 */
  height: 100vh;
  overflow: auto;
}
</style>
