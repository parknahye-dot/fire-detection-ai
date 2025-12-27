<template>
  <div class="layout">

    <!-- ===== 상단 전체 기준 바 ===== -->
    <div class="global-top-bar">
      <h2 class="global-title">메인 {{ page }} 관리</h2>
      <button class="add-btn">추가</button>
    </div>

    <!-- ===== 왼쪽 페이지 ===== -->
    <aside class="page-list">
      <div
        v-for="p in 16"
        :key="p"
        class="page-item"
        :class="{ active: page === p }"
        @click="page = p"
      >
        {{ p }}
      </div>
    </aside>

    <!-- ===== 메인 ===== -->
    <main class="main">

      <!-- CCTV 그리드 -->
      <div class="cctv-grid">
        <div
          v-for="n in 16"
          :key="n"
          class="cctv-cell"
          :class="{ active: selected === n }"
          @click="selected = n"
        >
          {{ page }}-{{ n }}
        </div>
      </div>

      <!-- 설정 -->
      <div class="config">
        <div class="config-header">
          <h3>CCTV {{ page }}-{{ selected }}</h3>

          <div class="btn-group">
            <button class="delete-btn">삭제</button>
            <button class="save-btn">저장</button>
          </div>
        </div>

        <div class="config-body">
          <!-- 좌측 폼 -->
          <div class="form">
            <div class="row">
              <label>CCTV 위치</label>
              <input />
            </div>

            <div class="row">
              <label>CCTV 연동 코드</label>
              <input />
            </div>
          </div>

          <!-- 우측 영상 -->
          <div class="preview-wrap">
            <div class="preview"></div>
          </div>
        </div>
      </div>

    </main>
  </div>
</template>

<script setup>
import { ref } from 'vue'

const page = ref(1)
const selected = ref(1)
</script>

<style scoped>
/* ===== 전체 ===== */
.layout {
  position: relative;
  display: flex;
  height: 100%;
  overflow: hidden;
  background: #f5f5f5;
}

/* ===== 상단 바 ===== */
.global-top-bar {
  position: absolute;
  top: 8px;
  left: 0;
  width: 100%;
  height: 48px;

  display: flex;
  align-items: center;        /* 🔥 가로선 중앙 정렬 */
  justify-content: center;
}

.global-title {
  font-size: 22px;            /* 🔥 제목 크게 */
  font-weight: 600;
  margin: 0;
}

.add-btn {
  position: absolute;
  right: 24px;
  height: 32px;               /* 제목과 세로선 맞춤 */
  padding: 0 24px;
  background: #4e4e4e;
  color: #fff;
  border: none;
  border-radius: 4px;
  cursor: pointer;
}
.add-btn:hover {
  background: #373737;
}

/* ===== 왼쪽 페이지 ===== */
.page-list {
  width: 180px;
  background: #fff;
  border-right: 1px solid #ddd;
  margin-top: 48px;
}

.page-item {
  height: 48px;
  display: flex;
  justify-content: center;
  align-items: center;
  cursor: pointer;
}

.page-item.active {
  background: #eaf1ff;
  border-left: 4px solid #2563eb;
  font-weight: 600;
}

/* ===== 메인 ===== */
.main {
  flex: 1;
  padding: 56px 24px 24px 24px;   /* 🔥 상단 바 공간 확보 */
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

/* ===== CCTV 그리드 ===== */
.cctv-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(200px, 1fr));
  gap: 8px;
  margin-bottom: 8px;
}

.cctv-cell {
  height: 52px;
  background: #fff;
  border: 1px solid #ddd;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.cctv-cell.active {
  border: 2px solid #2563eb;
  font-weight: 600;
}

/* ===== 설정 ===== */
.config {
  flex: 1;
  background: #fff;
  border: 1px solid #ddd;
    padding: 0px 30px 30px 30px;
  /*   위   오른쪽  아래  왼쪽 */
  overflow: hidden;
}

.config-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

/* 버튼 */
.btn-group {
  display: flex;
  gap: 6px;
  margin-top: 14px; 
}

.save-btn,
.delete-btn {
  height: 36px;               /* 🔥 세로 길이 축소 */
  padding: 0 20px;
  border: none;
  border-radius: 4px;
  font-size: 15px;
  cursor: pointer;
}

.save-btn {
  background: #006FFF;
  color: #fff;
}

.save-btn:hover {
  background: #0056cc;
}

.delete-btn {
  background: #ef4444;
  color: #fff;
}
.delete-btn:hover {
  background: #cc3737;
}

/* ===== 설정 바디 ===== */
.config-body {
  display: flex;
  gap: 30px;
  height: calc(100% - 40px);
}

/* 폼 */
.form {
  width: 360px;
  display: flex;
  flex-direction: column;
  justify-content: center; /* 🔥 세로 중앙 */
}


.row {
  display: flex;
  align-items: center;
  margin-bottom: 16px;
}

.row label {
  width: 120px;
}

.row input {
  flex: 1;
  height: 30px;
  border: 1px solid #ccc;
  padding: 4px 8px;
}

/* ===== 영상 ===== */
.preview-wrap {
  flex: 1;
  padding-bottom: 30px;       /* 🔥 아래 여백 */
}

.preview {
  width: 100%;
  height: 100%;
  background: #000;
}
</style>
