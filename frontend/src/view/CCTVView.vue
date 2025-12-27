<template>
  <div class="cctv-page">
    <!-- ===============================
         상단 컨트롤 바
    =============================== -->
    <div class="cctv-toolbar">
      <select class="group-select" v-model.number="selectedGroup">
        <option v-for="g in 16" :key="g" :value="g">페이지 {{ g }}</option>
      </select>

      <!-- 상태 표시 (그리드=모자이크 연결 기준 요약) -->
      <div class="status" :class="statusClass">
        <span class="dot"></span>
        {{ statusText }}
      </div>
    </div>

    <!-- ===============================
         CCTV 그리드 (권장: Mosaic 1연결)
         - 화면은 4x3 모자이크 1장으로 표시
         - 클릭 영역만 12칸 오버레이로 나눔
         - ✅ 반응형: mosaic img와 overlay grid를 완전히 같은 영역(inset:0)으로 겹침
    =============================== -->
    <div class="cctv-grid mosaic-grid">
      <div class="mosaic-wrap">
        <img
          class="mosaic-img"
          :src="mosaicUrl(selectedGroup)"
          alt="mosaic"
          @load="onMosaicOk"
          @error="onMosaicError"
        />

        <!-- 클릭/라벨 오버레이 (12칸) -->
        <div class="mosaic-overlay">
          <div
            v-for="slot in 12"
            :key="slot"
            class="mosaic-cell"
            :class="{ selected: selectedIndex === slot }"
            @click="openModal(slot)"
          >
            <div class="cell-location">1층 정문 정면</div>
            <div class="cell-name">CCTV {{ slot }}</div>
          </div>
        </div>

        <!-- 모자이크 자체가 죽었을 때만 표시 -->
        <div v-if="mosaicStatus !== 'online'" class="mosaic-fallback">
          <div class="fallback-title">NO SIGNAL</div>
          <div class="fallback-sub">(mosaic.mjpg 연결 실패 또는 아직 로딩 전)</div>
        </div>
      </div>
    </div>

    <!-- ===============================
         CCTV 상세 모달 (개별 스트림 1개만 연결)
         ✅ 닫을 때 modalSrc를 비워서 스트림 연결을 확실히 끊음
    =============================== -->
    <div v-if="isModalOpen" class="modal-overlay" @click.self="closeModal">
      <div class="modal-box">
        <div class="modal-header">
          <span>CCTV {{ selectedIndex }}</span>
          <button class="modal-close" @click="closeModal">✕</button>
        </div>

        <div class="modal-video">
          <img
            v-if="modalSrc"
            :key="modalKey"
            class="mjpg modal-mjpg"
            :src="modalSrc"
            :alt="`CCTV ${selectedGroup}-${selectedIndex}`"
            @load="onModalOk"
            @error="onModalError"
          />
          <span v-if="modalStatus !== 'online'" class="placeholder">
            NO SIGNAL
          </span>
        </div>

        <div class="modal-info">
          <div class="info-item">
            <div class="label">CCTV 번호</div>
            <div class="value-card">{{ selectedIndex }}</div>
          </div>

          <div class="info-item">
            <div class="label">위치</div>
            <div class="value-card">1층 정문 정면</div>
          </div>

          <div class="info-item">
            <div class="label">상태</div>
            <div class="value-card">{{ modalStatusText }}</div>
          </div>

          <div class="info-item">
            <div class="label">유형</div>
            <div class="value-card">fire</div>
          </div>

          <div class="info-item">
            <div class="label">단계</div>
            <div class="value-card">2단계</div>
          </div>

          <div class="info-item">
            <div class="label">경고 알림</div>
            <button
              class="alert-send-btn"
              :class="sendState"
              :disabled="sendState === 'loading'"
              @click="sendAlert"
            >
              <span v-if="sendState === 'idle'">전송버튼</span>
              <span v-else-if="sendState === 'loading'">전송 중...</span>
              <span v-else-if="sendState === 'success'">전송 완료</span>
              <span v-else-if="sendState === 'error'">전송 실패</span>
            </button>
          </div>
        </div>

      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onBeforeUnmount } from "vue";

const selectedGroup = ref(1);

const selectedIndex = ref(null);
const isModalOpen = ref(false);

// ✅ 그리드(모자이크) 상태
const mosaicStatus = ref("connecting");

// ✅ 모달(개별 스트림) 상태
const modalStatus = ref("connecting");

// ✅ 모달 src를 직접 관리해서, 닫을 때 스트림을 확실히 끊음
const modalSrc = ref("");

// ✅ 강제 재생성용 key
const modalKey = ref(0);

// ✅ /api 상대경로 고정
const mosaicUrl = (group) => `/api/streams/${group}/mosaic.mjpg`;
const streamUrl = (group, slot) => `/api/streams/${group}/${slot}.mjpg`;

const openModal = (slot) => {
  selectedIndex.value = slot;
  modalStatus.value = "connecting";
  isModalOpen.value = true;

  // ✅ 브라우저가 기존 연결을 재활용/유지하는 케이스 방지
  modalKey.value += 1;
  const base = streamUrl(selectedGroup.value, slot);
  modalSrc.value = `${base}?t=${Date.now()}`;
};

const closeModal = async () => {
  // ✅ 1) 먼저 src 끊기
  modalSrc.value = "";

  // ✅ 2) 모달 닫기
  isModalOpen.value = false;

  // ✅ 3) DOM 반영 후 선택값 해제
  await nextTick();
  selectedIndex.value = null;
  modalStatus.value = "connecting";
};

const onMosaicOk = () => {
  mosaicStatus.value = "online";
};
const onMosaicError = () => {
  mosaicStatus.value = "offline";
};

const onModalOk = () => {
  modalStatus.value = "online";
};
const onModalError = () => {
  modalStatus.value = "offline";
};

// 상단 상태표시는 mosaic 기준
const statusText = computed(() => {
  if (mosaicStatus.value === "online") return "연동됨";
  if (mosaicStatus.value === "connecting") return "연동 중";
  return "연동 끊김";
});

const statusClass = computed(() => ({
  online: mosaicStatus.value === "online",
  connecting: mosaicStatus.value === "connecting",
  offline: mosaicStatus.value === "offline",
}));

const modalStatusText = computed(() => {
  if (modalStatus.value === "online") return "연동됨";
  if (modalStatus.value === "connecting") return "연동 중";
  return "연동 끊김";
});

const sendState = ref("idle"); // idle | loading | success | error

const sendAlert = () => {
  if (sendState.value === "loading") return;

  sendState.value = "loading";

  setTimeout(() => {
    const isSuccess = Math.random() > 0.3;
    sendState.value = isSuccess ? "success" : "error";

    setTimeout(() => {
      sendState.value = "idle";
    }, 2000);
  }, 1500);
};

// ✅ 페이지 이동/언마운트에서도 스트림 끊기(안전)
onBeforeUnmount(() => {
  modalSrc.value = "";
});
</script>


<style scoped>
.cctv-page {
  padding: 6px;
  height: 100%;
  background: #f5f5f5;
}

.cctv-toolbar {
  display: flex;
  align-items: center;
  gap: 6px;
  height: 36px;
  margin-bottom: 6px;
  margin-left: 10px;
}

.group-select {
  height: 28px;
  padding: 0 12px;
  border: 1px solid #ccc;
  background: #fff;
  border-radius: 4px;
}

select.group-select {
  appearance: none;
  padding-right: 36px;
  background-image: url("data:image/svg+xml,%3Csvg width='10' height='6' viewBox='0 0 10 6' xmlns='http://www.w3.org/2000/svg'%3E%3Cpath d='M1 1l4 4 4-4' stroke='%23333' stroke-width='1.5' fill='none'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 12px center;
}

.status {
  margin-left: auto;
  display: flex;
  gap: 6px;
  font-size: 13px;
}

.status .dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.status.online .dot { background: #22c55e; }
.status.connecting .dot { background: #facc15; }
.status.offline .dot { background: #ef4444; }

/* ====== Mosaic Grid ====== */
.cctv-grid.mosaic-grid {
  height: calc(100% - 38px);
}

.mosaic-wrap {
  position: relative;
  width: 100%;
  height: 100%;
  background: #000;
  overflow: hidden;
  border-radius: 6px;
}

/* ✅ 모자이크 영상은 “전체 영역”에 정확히 붙게 */
.mosaic-img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
  object-fit: cover; /* 화면 꽉 채움 */
}

/*
  ✅ 오버레이도 “같은 전체 영역(inset:0)”에 정확히 겹침
  - 기존 gap/padding 때문에 영상과 칸이 따로 놀았던 문제를 제거
  - 칸 경계선은 outline/border로 표현
*/
.mosaic-overlay {
  position: absolute;
  inset: 0;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  grid-template-rows: repeat(3, 1fr);
  gap: 0;
  padding: 0;
  pointer-events: none;
}

.mosaic-cell {
  position: relative;
  cursor: pointer;
  pointer-events: auto;

  /* 셀 경계(12칸이 보이게) */
  outline: 1px solid rgba(255,255,255,0.10);
  outline-offset: -1px;

  /* 라벨 가독성용 살짝 음영 */
  background: rgba(0,0,0,0.00);
}

.mosaic-cell.selected {
  outline: 4px solid #0957ff;
  outline-offset: -4px;
}

/* 라벨 */
.cell-location {
  position: absolute;
  bottom: 4px;
  left: 6px;
  font-size: 11px;
  color: #eee;
  text-shadow: 0 1px 2px rgba(0,0,0,0.6);
}

.cell-name {
  position: absolute;
  bottom: 4px;
  right: 6px;
  font-size: 11px;
  color: #ccc;
  text-shadow: 0 1px 2px rgba(0,0,0,0.6);
}

/* 모자이크 자체가 죽었을 때만 표시 */
.mosaic-fallback {
  position: absolute;
  inset: 0;
  background: rgba(0,0,0,0.55);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: #fff;
  pointer-events: none;
}

.fallback-title {
  font-size: 16px;
  font-weight: 700;
}

.fallback-sub {
  font-size: 12px;
  opacity: 0.9;
}

/* ====== Modal ====== */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.45);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 50;
}

.modal-box {
  width: 900px;
  height: 640px;
  background: #f5f5f5;
  display: flex;
  flex-direction: column;
  border-radius: 6px;
  overflow: hidden;
}

.modal-header {
  height: 40px;
  background: #e5e5e5;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 14px;
  font-weight: 500;
}

.modal-close {
  border: none;
  background: none;
  font-size: 18px;
  cursor: pointer;
}

.modal-video {
  flex: 1;
  background: #000;
  position: relative;
  min-height: 320px;
}

.mjpg.modal-mjpg {
  width: 100%;
  height: 100%;
  object-fit: contain;
  display: block;
}

.placeholder {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 14px;
  background: rgba(0,0,0,0.35);
}

.modal-info {
  padding: 12px;
  background: #f0f0f0;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 10px 10px;
  max-height: 210px;
  overflow: auto;
}

.info-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.label {
  font-size: 12px;
  color: #555;
  padding-left: 2px;
}

.value-card {
  height: 34px;
  background: #fff;
  border: 1px solid #dcdcdc;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 500;
  color: #111;
}

.alert-send-btn {
  height: 44px;
  border-radius: 6px;
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 0.25s, color 0.25s, border 0.25s;
}

.alert-send-btn.idle {
  background: #facc15;
  border: 1px solid #eab308;
  color: #111;
}

.alert-send-btn.loading {
  background: #fde68a;
  border: 1px solid #facc15;
  color: #555;
  cursor: not-allowed;
}

.alert-send-btn.success {
  background: #22c55e;
  border: 1px solid #16a34a;
  color: #fff;
}

.alert-send-btn.error {
  background: #ef4444;
  border: 1px solid #dc2626;
  color: #fff;
}
</style>
