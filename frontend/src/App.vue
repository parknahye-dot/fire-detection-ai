<template>
  <div class="app-frame">
    <!-- 🔝 네가 만든 TopBar -->
    <TopBar />

    <!-- 🔽 페이지 내용 -->
    <router-view />
  </div>
</template>

<script setup>
import TopBar from './components/TopBar.vue'
</script>

<style scoped>
.app-frame {
  height: 100vh;
  display: flex;
  flex-direction: column;
}
</style>
