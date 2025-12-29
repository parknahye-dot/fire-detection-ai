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
         CCTV 그리드 (Mosaic 1연결)
         - 화면은 4x3 모자이크 1장으로 표시
         - 클릭 영역만 12칸 오버레이로 나눔
    =============================== -->
    <div class="cctv-grid mosaic-grid">
      <div class="mosaic-wrap">
        <img
          class="mosaic-img"
          :src="mosaicSrc"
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
            <!-- ✅ slot별 location/표시명은 BE(/api/cctv) 기준 -->
            <div class="cell-location">{{ slotLocation(slot) }}</div>
            <div class="cell-name">{{ slotLabel(slot) }}</div>

            <!-- (선택) 여기서 active가 있으면 작은 뱃지 표시 정도는 가능
                 단, 디자인은 지금 단계에서 최소로 유지 -->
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
    =============================== -->
    <div v-if="isModalOpen" class="modal-overlay" @click.self="closeModal">
      <div class="modal-box">
        <div class="modal-header">
          <span>{{ modalTitle }}</span>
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
            <div class="value-card">{{ modalCctvIdText }}</div>
          </div>

          <div class="info-item">
            <div class="label">위치</div>
            <div class="value-card">{{ modalLocationText }}</div>
          </div>

          <div class="info-item">
            <div class="label">상태</div>
            <div class="value-card">{{ modalStatusText }}</div>
          </div>

          <div class="info-item">
            <div class="label">유형</div>
            <div class="value-card">{{ modalEventTypeText }}</div>
          </div>

          <div class="info-item">
            <div class="label">단계</div>
            <div class="value-card">{{ modalLevelText }}</div>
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
import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from "vue";

/**
 * 선택1 목표(지금 단계)
 * - mosaic 1연결 + 오버레이 12칸
 * - slot 라벨/위치는 BE(/api/cctv)에서 GET하여 표시
 * - 모달의 유형/단계는 BE(/api/events/active/list)에서 GET하여 표시(현재 active 기준)
 * - 추가: WS(/api/ws/events) 수신 시 해당 slot 모달 자동 오픈
 *
 * ✅ 감지 박스(바운딩 박스)는 "AI가 영상에 직접 그려서 스트림으로 송출"이 목표이면
 *   FE는 별도 구현 없이 스트림만 잘 보여주면 됩니다.
 */

const SLOTS_PER_GROUP = 12;

const selectedGroup = ref(1);

const selectedIndex = ref(null);
const isModalOpen = ref(false);

// ✅ 그리드(모자이크) 상태
const mosaicStatus = ref("connecting"); // connecting|online|offline

// ✅ 모달(개별 스트림) 상태
const modalStatus = ref("connecting"); // connecting|online|offline

// ✅ 모달 src를 직접 관리해서, 닫을 때 스트림을 확실히 끊음
const modalSrc = ref("");

// ✅ 강제 재생성용 key
const modalKey = ref(0);

// ✅ group 변경 시 mosaic 캐시 방지용
const mosaicKey = ref(0);

// ✅ /api 상대경로 고정
const mosaicUrl = (group) => `/api/streams/${group}/mosaic.mjpg`;
const streamUrl = (group, slot) => `/api/streams/${group}/${slot}.mjpg`;

// =========================
// ✅ CCTV 메타(/api/cctv) 로드 결과
// - slotMeta[slot] = { id(cctv_id), location }
// =========================
const slotMeta = ref({}); // { [slot:number]: { id:number, location:string|null } }

// =========================
// ✅ Active 이벤트(/api/events/active/list) 로드 결과
// - activeBySlot[slot] = { event_id, level, event_type, status }
// =========================
const activeBySlot = ref({}); // { [slot:number]: { event_id:number, level:number, event_type:string, status:string } }

// =========================
// Mosaic src (group 변경 시 즉시 재연결)
// =========================
const mosaicSrc = computed(() => {
  const g = selectedGroup.value;
  return `${mosaicUrl(g)}?ts=${mosaicKey.value}`;
});

// =========================
// UI helpers: 슬롯 표시
// =========================
function slotLocation(slot) {
  const meta = slotMeta.value[slot];
  const loc = meta?.location;
  return loc && String(loc).trim() ? String(loc) : "(미등록)";
}

function slotLabel(slot) {
  return `CCTV ${slot}`;
}

function modalMeta() {
  if (!selectedIndex.value) return null;
  return slotMeta.value[selectedIndex.value] || null;
}

function modalActive() {
  if (!selectedIndex.value) return null;
  return activeBySlot.value[selectedIndex.value] || null;
}

const modalTitle = computed(() => {
  if (!selectedIndex.value) return "CCTV";
  const meta = modalMeta();
  const loc = meta?.location && String(meta.location).trim() ? ` · ${meta.location}` : "";
  return `CCTV ${selectedGroup.value}-${selectedIndex.value}${loc}`;
});

const modalCctvIdText = computed(() => {
  const meta = modalMeta();
  return meta?.id ? String(meta.id) : "-";
});

const modalLocationText = computed(() => {
  const meta = modalMeta();
  const loc = meta?.location;
  return loc && String(loc).trim() ? String(loc) : "-";
});

const modalEventTypeText = computed(() => {
  const a = modalActive();
  return a?.event_type ? String(a.event_type) : "-";
});

const modalLevelText = computed(() => {
  const a = modalActive();
  if (a?.level === 0 || a?.level === 1 || a?.level === 2) {
    return `${a.level}단계`;
  }
  return "-";
});

// =========================
// API loaders
// =========================
async function loadCctvMeta(groupNo) {
  try {
    const res = await fetch(`/api/cctv?group_no=${groupNo}&limit=200&offset=0&_ts=${Date.now()}`, {
      cache: "no-store",
    });
    const json = await res.json();
    if (!res.ok || !json?.ok) throw new Error(json?.error?.message || json?.detail || "failed to load cctv list");

    const next = {};
    for (const it of json.data?.items || []) {
      const slot = Number(it.cctv_index);
      if (slot >= 1 && slot <= SLOTS_PER_GROUP) {
        next[slot] = {
          id: Number(it.id),
          location: it.location ?? null,
        };
      }
    }
    slotMeta.value = next;
  } catch (e) {
    slotMeta.value = {};
  }
}

async function loadActiveEvents(groupNo) {
  try {
    const res = await fetch(`/api/events/active/list?group_no=${groupNo}&_ts=${Date.now()}`, {
      cache: "no-store",
    });
    const json = await res.json();
    if (!res.ok || !json?.ok) throw new Error(json?.error?.message || json?.detail || "failed to load active events");

    const next = {};
    for (const row of json.data?.items || []) {
      const slot = Number(row?.cctv?.cctv_index);
      if (slot >= 1 && slot <= SLOTS_PER_GROUP) {
        const ae = row?.active_event;
        // active_event가 null이면 next에 안 넣음
        if (ae) {
          next[slot] = {
            event_id: Number(ae?.id),
            level: Number(ae?.level),
            event_type: ae?.event_type ?? null,
            status: ae?.status ?? null,
          };
        }
      }
    }
    activeBySlot.value = next;
  } catch (e) {
    activeBySlot.value = {};
  }
}

async function refreshGroupData(groupNo) {
  await loadCctvMeta(groupNo);
  await loadActiveEvents(groupNo);
}

// =========================
// Modal open/close
// =========================
const openModal = async (slot) => {
  selectedIndex.value = slot;
  modalStatus.value = "connecting";
  isModalOpen.value = true;

  // 모달 열 때 active 최신화(가볍게)
  await loadActiveEvents(selectedGroup.value);

  modalKey.value += 1;
  const base = streamUrl(selectedGroup.value, slot);
  modalSrc.value = `${base}?t=${Date.now()}`;
};

const closeModal = async () => {
  modalSrc.value = "";
  isModalOpen.value = false;
  await nextTick();
  selectedIndex.value = null;
  modalStatus.value = "connecting";
};

// =========================
// Mosaic/Modal handlers
// =========================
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

// =========================
// Group 변경 시: 즉시 재연결 + 데이터 재조회
// =========================
watch(
  selectedGroup,
  async (g) => {
    mosaicStatus.value = "connecting";
    mosaicKey.value = Date.now();

    if (isModalOpen.value) {
      await closeModal();
    }

    await refreshGroupData(g);
  },
  { immediate: true }
);

// =========================
// ✅ WS: 이벤트 수신 시 자동 모달 오픈
// - backend/app/routers/ws_events.py : /api/ws/events
// - payload 예상(코드 기준):
//   { type, group_no, slot_no, cctv_id, event_id, level, status, event_type, ... }
// =========================
let ws = null;
function connectWs() {
  try {
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    ws = new WebSocket(`${proto}://${window.location.host}/api/ws/events`);

    ws.onopen = () => {
      // 연결만 유지(서버에서 receive_text 기다리므로 ping용으로 주기적으로 보내도 되지만, 지금은 최소)
    };

    ws.onmessage = async (ev) => {
      let msg;
      try {
        msg = JSON.parse(ev.data);
      } catch {
        return;
      }

      // group 필터
      if (Number(msg?.group_no) !== Number(selectedGroup.value)) return;

      const slot = Number(msg?.slot_no);
      if (!(slot >= 1 && slot <= SLOTS_PER_GROUP)) return;

      // active 최신화(서버 기준으로 맞추기)
      // NOTE: 이벤트가 RESOLVED면 active가 사라질 수 있음
      await loadActiveEvents(selectedGroup.value);

      // ✅ 서버는 EVENT_CREATED/EVENT_PROMOTED/EVENT_RESOLVED 형태가 올 수 있으므로 호환 처리
      const raw = String(msg?.type || "").toUpperCase();
      const t = raw.startsWith("EVENT_")
        ? raw.slice("EVENT_".length)
        : raw;

      if (t === "CREATED" || t === "PROMOTED") {
        await openModal(slot);
      } else if (t === "RESOLVED") {
        // 기존 로직 유지
      }
    };

    ws.onclose = () => {
      // 재연결(간단)
      ws = null;
      setTimeout(connectWs, 1000);
    };

    ws.onerror = () => {
      // 에러 시 close로 넘어가게 둠
    };
  } catch {
    // WS 실패는 기능 저하일 뿐, 화면은 유지
  }
}

onMounted(() => {
  connectWs();
});

onBeforeUnmount(() => {
  try {
    ws?.close();
  } catch {}
  modalSrc.value = "";
});

// =========================
// SMS 전송 버튼(현재는 더미 유지)
// - 실제 연동(선택3로 넘어갈 때) 전에 당신에게 확인 받고 진행
// =========================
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

.mosaic-img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  display: block;
  object-fit: cover;
}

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
  outline: 1px solid rgba(255,255,255,0.10);
  outline-offset: -1px;
  background: rgba(0,0,0,0.00);
}

.mosaic-cell.selected {
  outline: 4px solid #0957ff;
  outline-offset: -4px;
}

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
