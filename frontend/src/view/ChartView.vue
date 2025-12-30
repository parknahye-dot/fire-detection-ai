<template>
  <div class="chart-page">
    <!-- 상단 필터 영역 (원본 UI 유지) -->
    <div class="filter-section">
      <div class="filter-row">
        <div class="filter-group">
          <label>기간:</label>
          <input type="date" v-model="filters.dateStart" class="date-input" />
          <span>~</span>
          <input type="date" v-model="filters.dateEnd" class="date-input" />
          <button class="btn-filter" @click="applyDateFilter('today'); searchEvents();">오늘</button>
          <button class="btn-filter" @click="applyDateFilter('1day'); searchEvents();">1일간</button>
          <button class="btn-filter" @click="applyDateFilter('24hours'); searchEvents();">24시간</button>
        </div>

        <div class="filter-group">
          <label>카메라 번호:</label>
          <select v-model="filters.cctvId">
            <option value="">전체</option>
            <option v-for="cam in cameraList" :key="cam.id" :value="String(cam.id)">
              {{ cam.displayName }}
            </option>
          </select>
        </div>
      </div>

      <div class="filter-row">
        <div class="filter-group">
          <label>이벤트 타입:</label>
          <label class="checkbox-label">
            <input type="checkbox" v-model="filters.typeFire" /> FIRE
          </label>
          <label class="checkbox-label">
            <input type="checkbox" v-model="filters.typeSmoke" /> SMOKE
          </label>
        </div>

        <div class="filter-group">
          <label>심각도:</label>
          <label class="checkbox-label">
            <input type="checkbox" v-model="filters.level1" /> 경고
          </label>
          <label class="checkbox-label">
            <input type="checkbox" v-model="filters.level2" /> 화재
          </label>
        </div>

        <button class="btn-search" @click="searchEvents">검색</button>
      </div>
    </div>

    <!-- 메인 컨텐츠 영역 -->
    <div class="main-content">
      <!-- 왼쪽: 이벤트 목록 -->
      <div class="event-list-section" :style="{ width: leftWidth + 'px' }">
        <table class="event-table">
          <thead>
            <tr>
              <th width="50">체크</th>
              <th width="180">시간(detected_at)</th>
              <th width="120">카메라</th>
              <th width="100">유형</th>
              <th width="100">심각도</th>
              <th width="100">이미지</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="event in eventList"
              :key="event.id"
              :class="['event-row', selectedEventId === String(event.id) && 'selected']"
              @click="selectEvent(event)"
            >
              <td>
                <input
                  type="radio"
                  name="event-select"
                  :checked="selectedEventId === String(event.id)"
                  @click.stop="selectEvent(event)"
                />
              </td>
              <td>{{ formatDateTime(event.detected_at) }}</td>
              <td>{{ event.cctvName }}</td>
              <td>{{ event.event_type }}</td>
              <td>{{ getLevelText(event.level) }}</td>
              <td>
                <div class="thumbnail" v-if="event.id">
                  <img :src="snapshotUrl(event.id)" alt="thumbnail" @error="onThumbError" />
                </div>
              </td>
            </tr>

            <tr v-if="eventList.length === 0">
              <td colspan="6" class="empty-row">검색 결과가 없습니다.</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="resizer" @mousedown="startResize"></div>

      <!-- 오른쪽: 상세 정보 -->
      <div class="detail-section" v-if="selectedDetail" :style="{ width: rightWidth + 'px' }">
        <div class="detail-header">
          <div class="detail-info">
            <p><strong>이벤트 ID:</strong> EVT-{{ pad3(selectedDetail.event?.id) }}</p>
            <p><strong>시간:</strong> {{ formatDateTime(selectedDetail.event?.detected_at) }}</p>
            <p><strong>카메라:</strong> {{ camLabel(selectedDetail.cctv) }}</p>
            <p>
              <strong>유형:</strong> {{ selectedDetail.event?.event_type }} |
              <strong>심각도:</strong> {{ getLevelText(selectedDetail.event?.level) }}
            </p>
          </div>

          <div class="action-log">
            <div v-if="logLines.length === 0" class="log-empty">로그가 없습니다.</div>
            <p v-for="(line, idx) in logLines" :key="idx">{{ line }}</p>
          </div>
        </div>

        <!-- ✅ 단일 미디어 영역(스냅샷 + 클립을 한 칸으로 통합) -->
        <div class="media-area">
          <!-- 클립이 있으면: video 1개만 (poster로 스냅샷 사용) -->
          <video
            v-if="clipOk && selectedEventId"
            class="media-video"
            controls
            :poster="snapshotUrl(Number(selectedEventId))"
            :src="clipUrl(Number(selectedEventId))"
            @error="onClipError"
          />

          <!-- 클립이 없으면: 스냅샷 img 1개만 -->
          <img
            v-else-if="selectedEventId"
            :src="snapshotUrl(Number(selectedEventId))"
            class="media-image"
            @error="onDetailSnapshotError"
          />

          <div v-else class="media-empty">미디어를 불러올 수 없습니다.</div>
        </div>
      </div>

      <div class="detail-section detail-empty" v-else :style="{ width: rightWidth + 'px' }">
        <div class="empty-message">이벤트를 선택해주세요</div>
      </div>
    </div>

    <!-- 세로 리사이저(원본 유지) -->
    <div class="v-resizer" @mousedown="startVerticalResize"></div>

    <!-- 하단 템플릿 영역(원본 UI 유지) -->
    <div class="template-section" :style="{ height: templateHeight + 'px' }">
      <div class="template-header">
        <div class="tabs">
          <button :class="{ active: activeTab === 'warning' }" @click="activeTab = 'warning'">
            경고 템플릿
          </button>
          <button :class="{ active: activeTab === 'fire' }" @click="activeTab = 'fire'">
            화재 템플릿
          </button>
        </div>

        <div class="action-buttons">
          <button class="btn-approve" @click="startEdit">수정</button>
          <button class="btn-false" :disabled="!isEditing" @click="saveEdit">저장</button>
        </div>
      </div>

      <div class="template-area">
        <div class="template-main">
          <label>제목</label>
          <input v-model="editableTemplate.title" :disabled="!isEditing" />

          <label>본문</label>
          <textarea v-model="editableTemplate.body" :disabled="!isEditing"></textarea>
        </div>

        <div class="template-vars card">
          <h4>사용 가능한 변수</h4>
          <ul>
            <li><span class="var">{location}</span><span>카메라 위치</span></li>
            <li><span class="var">{time}</span><span>첫 감지 시간</span></li>
            <li><span class="var">{severity}</span><span>경고 단계(경고/화재)</span></li>
            <li><span class="var">{cctv_name}</span><span>카메라 이름</span></li>
          </ul>
        </div>
      </div>
    </div>

    <AlertModal v-if="showAlert" :message="alertMessage" @close="showAlert = false" />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from "vue";
import AlertModal from "@/components/AlertModal.vue";

/**
 * ✅ 실제 BE 기준(상대경로 /api)
 * - events:
 *   - GET /api/events/?limit&offset&cctv_id&level
 *   - GET /api/events/{event_id}?log_limit=50
 *   - GET /api/events/{event_id}/snapshot
 *   - GET /api/events/{event_id}/clip
 * - cctv:
 *   - GET /api/cctv?limit&offset
 * - sms templates:
 *   - GET/POST /api/sms/templates
 *   - PATCH /api/sms/templates/{template_id}
 *   - template_no: 1=경고, 2=화재
 */

const showAlert = ref(false);
const alertMessage = ref("");

// ===== 필터(원본 구조 유지) =====
const filters = ref({
  dateStart: "",
  dateEnd: "",
  cctvId: "",
  typeFire: true,
  typeSmoke: true,
  level1: true,
  level2: true,
});

// 카메라 목록(표시용)
const cameraList = ref([]);

// 이벤트 목록(좌측 표)
const eventList = ref([]);

// 선택된 이벤트
const selectedEventId = ref(""); // string
const selectedDetail = ref(null); // {cctv,event,action_logs}

// 클립 존재 여부
const clipOk = ref(false);

// ===== 템플릿(원본 UI 유지: title/body) =====
const activeTab = ref("warning"); // warning | fire
const isEditing = ref(false);

const templatesLocal = {
  warning: {
    title: "[경고] 카메라 감지",
    body: `🔥 화재 경고 발생 카메라:
{location}
[감지 시간]
{time}
[경고 단계]
{severity}
확인이 필요합니다.`,
  },
  fire: {
    title: "[화재] 화재 감지",
    body: `🔥 화재 감지
{location}
{time}
{cctv_name}
즉시 조치 바랍니다.`,
  }
};

const editableTemplate = ref({ title: "", body: "" });

const currentTemplate = computed(() => templatesLocal[activeTab.value]);

watch(
  currentTemplate,
  (t) => {
    editableTemplate.value = { title: t.title, body: t.body };
  },
  { immediate: true }
);

// ===== 리사이즈(원본 유지) =====
const leftWidth = ref(900);
const rightWidth = ref(500);
let isResizing = false;

const startResize = (e) => {
  e.preventDefault();
  isResizing = true;

  const startX = e.clientX;
  const startLeft = leftWidth.value;
  const startRight = rightWidth.value;

  document.body.style.cursor = "col-resize";
  document.body.style.userSelect = "none";

  const onMouseMove = (ev) => {
    if (!isResizing) return;
    const dx = ev.clientX - startX;
    const newLeft = startLeft + dx;
    const newRight = startRight - dx;

    if (newLeft < 420) return;
    if (newRight < 360) return;

    leftWidth.value = newLeft;
    rightWidth.value = newRight;
  };

  const onMouseUp = () => {
    isResizing = false;
    document.body.style.cursor = "";
    document.body.style.userSelect = "";
    window.removeEventListener("mousemove", onMouseMove);
    window.removeEventListener("mouseup", onMouseUp);
  };

  window.addEventListener("mousemove", onMouseMove);
  window.addEventListener("mouseup", onMouseUp);
};

const templateHeight = ref(260);

const startVerticalResize = (e) => {
  e.preventDefault();

  const startY = e.clientY;
  const startHeight = templateHeight.value;

  document.body.style.cursor = "row-resize";
  document.body.style.userSelect = "none";

  const onMouseMove = (ev) => {
    const dy = startY - ev.clientY;
    const newHeight = startHeight + dy;
    if (newHeight < 180) return;
    if (newHeight > window.innerHeight * 0.6) return;
    templateHeight.value = newHeight;
  };

  const onMouseUp = () => {
    document.body.style.cursor = "";
    document.body.style.userSelect = "";
    window.removeEventListener("mousemove", onMouseMove);
    window.removeEventListener("mouseup", onMouseUp);
  };

  window.addEventListener("mousemove", onMouseMove);
  window.addEventListener("mouseup", onMouseUp);
};

// ===== 유틸 =====
const pad3 = (n) => String(n ?? "").padStart(3, "0");

const formatDateTime = (datetime) => {
  if (!datetime) return "-";
  const iso = String(datetime).replace(" ", "T");
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return String(datetime);

  const yyyy = d.getFullYear();
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  const dd = String(d.getDate()).padStart(2, "0");
  const hh = String(d.getHours()).padStart(2, "0");
  const mi = String(d.getMinutes()).padStart(2, "0");
  const ss = String(d.getSeconds()).padStart(2, "0");
  return `${yyyy}-${mm}-${dd} ${hh}:${mi}:${ss}`;
};

const getLevelText = (level) =>
  Number(level) === 1 ? "경고" : Number(level) === 2 ? "화재" : "-";

const camLabel = (cctv) => {
  if (!cctv) return "";
  if (cctv.location && String(cctv.location).trim()) return String(cctv.location);
  const g = cctv.group_no ?? "?";
  const idx = cctv.cctv_index ?? "?";
  return `CAM ${g}-${idx}`;
};

const snapshotUrl = (eventId) => `/api/events/${eventId}/snapshot`;
const clipUrl = (eventId) => `/api/events/${eventId}/clip`;

async function apiGet(url) {
  const res = await fetch(url);
  const j = await res.json().catch(() => null);
  if (!res.ok) {
    const msg = j?.error?.message || j?.detail || `HTTP ${res.status}`;
    throw new Error(msg);
  }
  return j;
}

async function headOk(url) {
  try {
    const res = await fetch(url, { method: "HEAD" });
    return res.ok;
  } catch {
    return false;
  }
}

// ===== 데이터 로드 =====
const applyFilters = (items) => {
  const f = filters.value;

  // 기간
  const start = f.dateStart ? new Date(`${f.dateStart}T00:00:00`) : null;
  const end = f.dateEnd ? new Date(`${f.dateEnd}T23:59:59`) : null;

  // 타입
  const types = [];
  if (f.typeFire) types.push("FIRE");
  if (f.typeSmoke) types.push("SMOKE");

  // 레벨
  const levels = [];
  if (f.level1) levels.push(1);
  if (f.level2) levels.push(2);

  return (items || []).filter((e) => {
    // 날짜
    if (start || end) {
      const iso = String(e.detected_at || "").replace(" ", "T");
      const d = new Date(iso);
      if (Number.isNaN(d.getTime())) return false;
      if (start && d < start) return false;
      if (end && d > end) return false;
    }

    // CCTV
    if (f.cctvId && String(e.cctv_id) !== String(f.cctvId)) return false;

    // 타입
    if (types.length && !types.includes(String(e.event_type))) return false;

    // 레벨
    if (levels.length && !levels.includes(Number(e.level))) return false;

    return true;
  });
};

const fetchCameraList = async () => {
  try {
    const j = await apiGet("/api/cctv?limit=200&offset=0");
    const items = j?.data?.items ?? [];
    cameraList.value = (items || []).map((cam) => ({
      id: cam.id,
      displayName: cam.location
        ? `${cam.location} (id=${cam.id})`
        : `CAM ${cam.group_no}-${cam.cctv_index} (id=${cam.id})`,
    }));
  } catch {
    cameraList.value = [];
  }
};

const fetchEvents = async () => {
  // 서버 필터: cctv_id, level(단일)만 가능하므로,
  // 나머지(기간/복수 레벨/타입)는 FE에서 applyFilters 처리
  const qs = new URLSearchParams();
  qs.set("limit", "200");
  qs.set("offset", "0");
  if (filters.value.cctvId) qs.set("cctv_id", String(filters.value.cctvId));

  // 레벨이 하나만 체크된 경우만 서버로
  const lvChecked = [filters.value.level1, filters.value.level2].filter(Boolean).length;
  if (lvChecked === 1) {
    if (filters.value.level1) qs.set("level", "1");
    if (filters.value.level2) qs.set("level", "2");
  }

  const j = await apiGet(`/api/events/?${qs.toString()}`);
  const rows = j?.data?.items ?? []; // [{cctv,event}]
  const flat = (rows || []).map((r) => {
    const ev = r?.event || {};
    const cctv = r?.cctv || {};
    return {
      id: ev.id,
      detected_at: ev.detected_at,
      cctv_id: ev.cctv_id,
      cctvName: camLabel(cctv),
      event_type: ev.event_type,
      level: ev.level,
    };
  });

  eventList.value = applyFilters(flat);
};

const selectEvent = async (event) => {
  selectedEventId.value = String(event.id);
  selectedDetail.value = null;
  clipOk.value = false;

  try {
    const j = await apiGet(`/api/events/${event.id}?log_limit=50`);
    const item = j?.data?.item ?? null;
    selectedDetail.value = item;
    clipOk.value = await headOk(`/api/events/${event.id}/clip`);
  } catch (e) {
    alertMessage.value = `상세 조회 실패: ${e.message}`;
    showAlert.value = true;
  }
};

// 로그 라인 변환
const logLines = computed(() => {
  const item = selectedDetail.value;
  if (!item || !Array.isArray(item.action_logs)) return [];
  return item.action_logs.map((l) => {
    const t = l?.created_at ? formatDateTime(l.created_at) : "";
    const type = l?.action_type ?? "";
    const by = l?.action_by ?? "";
    const detail = l?.detail ?? "";
    const byPart = by ? ` by=${by}` : "";
    const detailPart = detail ? ` | ${detail}` : "";
    return `${t} ${type}${byPart}${detailPart}`.trim();
  });
});

// 썸네일 에러 처리(원본 요구: 없으면 빈칸)
const onThumbError = (ev) => {
  try {
    ev.target.style.display = "none";
  } catch {}
};
const onDetailSnapshotError = (ev) => {
  try {
    ev.target.style.display = "none";
  } catch {}
};
const onClipError = () => {
  clipOk.value = false;
};

// 날짜 필터
const applyDateFilter = (type) => {
  const today = new Date();
  const formatDate = (date) => {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
  };

  if (type === "today") {
    filters.value.dateStart = formatDate(today);
    filters.value.dateEnd = formatDate(today);
  } else if (type === "1day") {
    const yesterday = new Date(today);
    yesterday.setDate(yesterday.getDate() - 1);
    filters.value.dateStart = formatDate(yesterday);
    filters.value.dateEnd = formatDate(today);
  } else if (type === "24hours") {
    filters.value.dateStart = formatDate(today);
    filters.value.dateEnd = formatDate(today);
  }
};

// 검색
const searchEvents = async () => {
  selectedEventId.value = "";
  selectedDetail.value = null;
  clipOk.value = false;
  await fetchEvents();
};

// 템플릿 수정/저장(원본 UI 유지 + BE 반영)
const startEdit = () => {
  isEditing.value = true;
};

async function loadTemplatesFromServer() {
  // 서버에 없으면 로컬 기본값 그대로 사용
  try {
    const j = await apiGet("/api/sms/templates");
    const items = j?.data?.items ?? [];
    for (const t of items) {
      if (Number(t.template_no) === 1) {
        templatesLocal.warning.title = t.title ?? templatesLocal.warning.title;
        templatesLocal.warning.body = t.message_format ?? templatesLocal.warning.body;
      } else if (Number(t.template_no) === 2) {
        templatesLocal.fire.title = t.title ?? templatesLocal.fire.title;
        templatesLocal.fire.body = t.message_format ?? templatesLocal.fire.body;
      }
    }
    // 현재 탭 편집값 재동기화
    editableTemplate.value = { title: currentTemplate.value.title, body: currentTemplate.value.body };
  } catch {}
}

async function ensureTemplateExists(templateNo, title, message_format) {
  // 없으면 생성(POST) 후 template_id 확보
  const j = await apiGet("/api/sms/templates");
  const items = j?.data?.items ?? [];
  const found = (items || []).find((x) => Number(x.template_no) === Number(templateNo));
  if (found?.template_id) return found.template_id;

  const res = await fetch("/api/sms/templates", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      template_no: Number(templateNo),
      title,
      message_format,
      is_auto_send: Number(templateNo) === 2,
      active: true,
    }),
  });

  if (!res.ok) {
    const jj = await res.json().catch(() => null);
    const msg = jj?.error?.message || jj?.detail || `HTTP ${res.status}`;
    throw new Error(msg);
  }
  const jj = await res.json().catch(() => null);
  return jj?.data?.item?.template_id;
}

const saveEdit = async () => {
  try {
    const tab = activeTab.value; // warning|fire
    const templateNo = tab === "warning" ? 1 : 2;

    // 로컬 반영(원본 동작)
    templatesLocal[tab].title = editableTemplate.value.title;
    templatesLocal[tab].body = editableTemplate.value.body;

    // 서버 반영
    const templateId = await ensureTemplateExists(
      templateNo,
      templatesLocal[tab].title,
      templatesLocal[tab].body
    );

    const res = await fetch(`/api/sms/templates/${templateId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        title: templatesLocal[tab].title,
        message_format: templatesLocal[tab].body,
        is_auto_send: templateNo === 2,
        active: true,
      }),
    });

    if (!res.ok) {
      const jj = await res.json().catch(() => null);
      const msg = jj?.error?.message || jj?.detail || `HTTP ${res.status}`;
      throw new Error(msg);
    }

    isEditing.value = false;
    await loadTemplatesFromServer();

    alertMessage.value = "저장되었습니다.";
    showAlert.value = true;
  } catch (e) {
    alertMessage.value = `저장 실패: ${e.message}`;
    showAlert.value = true;
  }
};

// 초기 로드
onMounted(async () => {
  // 기본 기간: today
  applyDateFilter("today");
  await fetchCameraList();
  await loadTemplatesFromServer();
  await fetchEvents();
});
</script>

<style scoped>
.chart-page {
  width: 100%;
  height: 100%;
  flex: 1;
  display: flex;
  flex-direction: column;
  background: #f5f5f5;
  overflow: hidden;
}

/* 필터 영역 */
.filter-section {
  background: white;
  padding: 15px 20px;
  border-bottom: 1px solid #ddd;
  flex-shrink: 0;
}

.filter-row {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-bottom: 10px;
}

.filter-row:last-child {
  margin-bottom: 0;
}

.filter-group {
  display: flex;
  align-items: center;
  gap: 10px;
}

.filter-group label {
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
}

.filter-group select,
.date-input {
  padding: 5px 10px;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 13px;
  min-width: 120px;
}

.date-input {
  min-width: 140px;
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 5px;
  font-weight: 400 !important;
  cursor: pointer;
}

.checkbox-label input[type="checkbox"],
.checkbox-label input[type="radio"] {
  cursor: pointer;
}

.btn-filter {
  padding: 5px 15px;
  background: #f0f0f0;
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.2s;
}

.btn-filter:hover {
  background: #e0e0e0;
}

.btn-search {
  padding: 5px 30px;
  background: #2563eb;
  color: white;
  border: none;
  border-radius: 4px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  margin-left: auto;
  transition: background 0.2s;
}

.btn-search:hover {
  background: #1e40af;
}

.main-content {
  display: flex;
  flex: 1;
  min-height: 0;
  padding: 10px;
}

/* 리사이저 */
.resizer {
  width: 10px;
  cursor: col-resize;
  flex-shrink: 0;
  position: relative;
}

/* 이벤트 목록 */
.event-list-section {
  flex: none;
  min-width: 0;
  background: white;
  border-radius: 8px;
  overflow: auto;
  display: flex;
  flex-direction: column;
}

.event-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  table-layout: fixed;
}

.event-table thead {
  background: #f8f8f8;
  position: sticky;
  top: 0;
  z-index: 10;
}

.event-table th {
  padding: 12px 8px;
  text-align: left;
  font-weight: 600;
  border-bottom: 2px solid #ddd;
}

.event-row {
  cursor: pointer;
  transition: background 0.2s;
}

.event-row:hover {
  background: #f9f9f9;
}

.event-row.selected {
  background: #e3f2fd !important;
  border-left: 4px solid #1e90ff;
}

.event-row td {
  padding: 10px 8px;
  border-bottom: 1px solid #eee;
}

.event-row.selected td:first-child {
  padding-left: 4px;
}

.thumbnail {
  width: 80px;
  height: 50px;
  overflow: hidden;
  border-radius: 4px;
  background: #f0f0f0;
}

.thumbnail img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

/* 상세 정보 */
.detail-section {
  width: auto;
  background: white;
  border-radius: 8px;
  padding: 20px;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  flex-shrink: 0;
  flex: 1px;
  min-width: 0;
}

.detail-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 0px;
}

.empty-message {
  text-align: center;
  color: #999;
  font-size: 16px;
}

.detail-header {
  margin-bottom: 20px;
  flex-shrink: 0;
}

.detail-info {
  margin-bottom: 15px;
  padding: 15px;
  background: #f8f8f8;
  border-radius: 6px;
}

.detail-info p {
  margin: 5px 0;
  font-size: 13px;
  line-height: 1.6;
}

.action-log {
  padding: 10px;
  background: #fff9e6;
  border-left: 3px solid #ffc107;
  border-radius: 4px;
  max-height: 120px;
  overflow-y: auto;
}

.action-log p {
  margin: 5px 0;
  font-size: 12px;
  color: #666;
}

.log-empty {
  color: #666;
  font-size: 12px;
}

/* ✅ 단일 미디어 영역(기존 2칸을 1칸으로 통합) */
.media-area {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #000;
  border-radius: 6px;
  min-height: 460px; /* 기존 image(240) + clip(220) 합친 느낌 */
  overflow: hidden;
  position: relative;
}

.media-video,
.media-image {
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.media-empty {
  color: #bbb;
  font-size: 14px;
}

.action-buttons {
  display: flex;
  gap: 10px;
  justify-content: flex-end;
  flex-shrink: 0;
}

.action-buttons button {
  padding: 5px 15px;
  border: none;
  border-radius: 4px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.btn-approve {
  background: #6b7280;
  color: white;
}

.btn-approve:hover {
  background: #4b5563;
}

.btn-false {
  background: #2563eb;
  color: white;
}

.btn-false:hover {
  background: #1e40af;
}
.action-buttons button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

/* ================= TEMPLATE SECTION ================= */
.template-section {
  padding: 10px;
  background: white;
  border-top: 1px solid #ddd;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
}

.template-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

/* 탭 */
.tabs {
  display: flex;
  gap: 12px;
  margin-bottom: 0px;
  padding-top: 0px;
}

.tabs button {
  background: none;
  border: none;
  font-size: 18px;
  font-weight: 600;
  padding-bottom: 4px;
  cursor: pointer;
  color: #666;
  transition: color 0.2s;
}

.tabs button:hover {
  color: #333;
}

.tabs button.active {
  border-bottom: 2px solid #2563eb;
  color: #2563eb;
}

/* 템플릿 레이아웃 */
.template-area {
  display: flex;
  gap: 20px;
  height: 100%;
  flex: 1;
  min-height: 0;
}

/* 본문 */
.template-main {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.template-main label {
  font-size: 13px;
  font-weight: 500;
  margin-top: 5px;
  margin-bottom: 4px;
}

.template-main input {
  font-size: 15px;
  font-weight: 600;
  padding: 8px 10px;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  background: #f9f9f9;
}

.template-main textarea {
  resize: none;
  font-size: 13px;
  line-height: 1.6;
  height: auto;
  padding: 10px;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  background: #f9f9f9;
  flex: 1;
  min-height: 0;
}

/* ================= TEMPLATE VARS ================= */
.card {
  background: #fff;
  border-radius: 10px;
  padding: 5px 20px 30px;
  border: 1px solid #e5e7eb;
}

.template-vars {
  width: 240px;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.template-vars h4 {
  font-size: 14px;
  margin-bottom: 10px;
  color: #333;
}

.template-vars ul {
  list-style: none;
  padding-left: 0;
  margin-left: 0;
  flex: 1;
  overflow-y: auto;
}

.template-vars li span {
  display: block;
  font-size: 12px;
  margin-top: 3px;
  color: #666;
}

.template-vars .var {
  color: #2563eb;
  font-weight: 600;
  font-size: 14px;
  margin-top: 0;
}

/* 반응형 */
@media (max-width: 1440px) {
  .detail-section {
    width: 400px;
  }
}

@media (max-width: 1200px) {
  .main-content {
    flex-direction: column;
  }

  .detail-section {
    width: 100%;
    height: 520px;
  }

  .template-area {
    flex-direction: column;
  }

  .template-vars {
    width: 100%;
  }
}

@media (max-width: 1024px) {
  .filter-row {
    flex-wrap: wrap;
  }

  .btn-search {
    margin-left: 0;
  }
}

/* 세로 리사이저 */
.v-resizer {
  height: 12px;
  cursor: row-resize;
  background: transparent;
  position: relative;
  flex-shrink: 0;
}

.v-resizer::before {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  top: 5px;
  height: 2px;
  background: #d1d5db;
}

.v-resizer:hover::before {
  background: #2563eb;
}

.filter-group select {
  height: 34px;
  padding: 6px 36px 6px 12px;   /* ⬅ 오른쪽 여백은 유지 */
  border: 1px solid #ddd;
  border-radius: 4px;
  font-size: 14px;
  min-width: 110px;            /* ⬅ 가로 길이 줄임 */
  max-width: 120px;

  appearance: none;
  -webkit-appearance: none;
  -moz-appearance: none;

  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='18' height='18' viewBox='0 0 24 24'%3E%3Cpath fill='%23666' d='M7 10l5 6 5-6z'/%3E%3C/svg%3E");
  background-repeat: no-repeat;
  background-position: right 10px center; /* ⬅ 화살표 위치 */
  background-size: 18px;                  /* ⬅ 화살표 크게 */
}
</style>
