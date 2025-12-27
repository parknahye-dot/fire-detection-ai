<template>
  <div class="chart-page">
    <!-- 상단 필터 영역 -->
    <div class="filter-section">
      <div class="filter-row">
        <div class="filter-group">
          <label>기간:</label>
          <input type="date" v-model="filters.dateStart" class="date-input" />
          <span>~</span>
          <input type="date" v-model="filters.dateEnd" class="date-input" />
          <button class="btn-filter" @click="applyDateFilter('today')">
            오늘
          </button>
          <button class="btn-filter" @click="applyDateFilter('1day')">
            1일간
          </button>
          <button class="btn-filter" @click="applyDateFilter('24hours')">
            24시간
          </button>
        </div>

        <div class="filter-group">
          <label>카메라 번호:</label>
          <select v-model="filters.cctvId">
            <option value="">선택 ▼</option>
            <option v-for="cam in cameraList" :key="cam.id" :value="cam.id">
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

      <div class="filter-row">
        <div class="filter-group">
          <label>상태(Status):</label>
          <label class="checkbox-label">
            <input type="checkbox" v-model="filters.statusNew" /> NEW
          </label>
          <label class="checkbox-label">
            <input type="checkbox" v-model="filters.statusConfirmed" />
            CONFIRMED
          </label>
          <label class="checkbox-label">
            <input type="checkbox" v-model="filters.statusFalse" /> FALSE
          </label>
          <label class="checkbox-label">
            <input type="checkbox" v-model="filters.statusResolved" /> RESOLVED
          </label>
        </div>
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
              <th width="180">시간(event_at)</th>
              <th width="120">카메라</th>
              <th width="100">유형</th>
              <th width="100">심각도</th>
              <th width="100">상태</th>
              <th width="100">이미지</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="event in eventList"
              :key="event.id"
              :class="[
                'event-row',
                selectedEvent?.id === event.id && 'selected',
              ]"
              @click="selectEvent(event)"
            >
              <td>
                <input
                  type="radio"
                  name="event-select"
                  :checked="selectedEvent?.id === event.id"
                  @click.stop="selectEvent(event)"
                />
              </td>
              <td>{{ formatDateTime(event.detected_at) }}</td>
              <td>{{ event.cctvName }}</td>
              <td>{{ event.event_type }}</td>
              <td>{{ getLevelText(event.level) }}</td>
              <td>{{ event.status }}</td>
              <td>
                <div class="thumbnail" v-if="event.thumbnailUrl">
                  <img :src="event.thumbnailUrl" alt="thumbnail" />
                </div>
              </td>
            </tr>
            <tr v-if="eventList.length === 0">
              <td colspan="7" class="empty-row">검색 결과가 없습니다.</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="resizer" @mousedown="startResize"></div>

      <!-- 오른쪽: 상세 정보 -->
      <div
        class="detail-section"
        v-if="selectedEvent"
        :style="{ width: rightWidth + 'px' }"
      >
        <div class="detail-header">
          <div class="detail-info">
            <p><strong>이벤트 ID:</strong> {{ selectedEvent.event_code }}</p>
            <p>
              <strong>시간:</strong>
              {{ formatDateTime(selectedEvent.detected_at) }}
            </p>
            <p><strong>카메라:</strong> {{ selectedEvent.cctvName }}</p>
            <p>
              <strong>유형:</strong> {{ selectedEvent.event_type }} |
              <strong>심각도:</strong> {{ getLevelText(selectedEvent.level) }}
            </p>
          </div>

          <div class="action-log">
            <div v-if="eventLogs.length === 0" class="log-empty">
              로그가 없습니다.
            </div>
            <p v-for="log in eventLogs" :key="log.id">
              {{ formatDateTime(log.created_at) }} {{ log.action_type }}
              {{ log.detail || "" }}
            </p>
          </div>
        </div>

        <div class="image-area">
          <img
            v-if="eventImages.boxedImage"
            :src="eventImages.boxedImage"
            class="detection-image"
          />
          <div v-else class="no-image">이미지를 불러올 수 없습니다.</div>
        </div>
      </div>

      <div
        class="detail-section detail-empty"
        v-else
        :style="{ width: rightWidth + 'px' }"
      >
        <div class="empty-message">이벤트를 선택해주세요</div>
      </div>
    </div>

    <!-- 하단 템플릿 영역 -->
    <div class="template-section">
      <div class="template-header">
        <div class="tabs">
          <button
            :class="{ active: activeTab === 'warning' }"
            @click="activeTab = 'warning'"
          >
            경고 템플릿
          </button>
          <button
            :class="{ active: activeTab === 'fire' }"
            @click="activeTab = 'fire'"
          >
            화재 템플릿
          </button>
        </div>

        <div class="action-buttons">
          <button class="btn-approve" @click="startEdit">수정</button>
          <button class="btn-false" @click="saveEdit">저장</button>
        </div>
      </div>

      <div class="template-area">
        <div class="template-main">
          <label>제목</label>
          <input
            v-model="editableTemplate.title"
            :disabled="!isEditing"
            :class="{ editing: isEditing }"
          />

          <label>본문</label>
          <textarea
            v-model="editableTemplate.body"
            :disabled="!isEditing"
            :class="{ editing: isEditing }"
          ></textarea>
        </div>

        <div class="template-vars card">
          <h4>사용 가능한 변수</h4>
          <ul>
            <li>
              <span class="var">{cctv_name}</span><span>카메라 이름</span>
            </li>
            <li><span class="var">{location}</span><span>카메라 위치</span></li>
            <li><span class="var">{time}</span><span>감지 시간</span></li>
            <li><span class="var">{severity}</span><span>경고 단계</span></li>
          </ul>
        </div>
      </div>
    </div>
      <AlertModal
        v-if="showAlert"
        :message="alertMessage"
        @close="showAlert = false"
      />
    </div>
</template>

<script setup>
import { ref, computed, watch, onMounted } from "vue";
import AlertModal from "@/components/AlertModal.vue";

const showAlert = ref(false);
const alertMessage = ref("");

// API 기본 URL
const API_BASE_URL = "http://localhost:3000/api";

// 필터 상태
const filters = ref({
  dateStart: "",
  dateEnd: "",
  cctvId: "",
  typeFire: false,
  typeSmoke: false,
  level1: false,
  level2: false,
  statusNew: false,
  statusConfirmed: false,
  statusFalse: false,
  statusResolved: false,
});

// 카메라 목록
const cameraList = ref([]);

// 이벤트 목록
const eventList = ref([]);

// 선택된 이벤트
const selectedEvent = ref(null);

// 이벤트 로그
const eventLogs = ref([]);

// 이벤트 이미지
const eventImages = ref({
  rawImage: null,
  boxedImage: null,
});

// 템플릿 탭 상태
const activeTab = ref("warning");

// 템플릿 데이터
const templates = {
  warning: {
    title: "[경고] 카메라 감지",
    body: `🔥 화재 경고 발생 카메라:
{location}
[감지 시간]
{time}
[경고 단계]
{severity}
관리자 확인이 필요합니다.`,
  },
  fire: {
    title: "[화재] 긴급 알림",
    body: `🔥 화재 감지
{location}
{time}
{confidence}
즉시 조치 바랍니다.`,
  },
};

// 현재 선택된 탭의 원본 템플릿
const template = computed(() => templates[activeTab.value]);

// 수정 모드 여부
const isEditing = ref(false);

// 수정용 템플릿
const editableTemplate = ref({
  title: "",
  body: "",
});

// 탭 변경 시 수정용 템플릿 갱신
watch(
  template,
  (newTemplate) => {
    editableTemplate.value = {
      title: newTemplate.title,
      body: newTemplate.body,
    };
  },
  { immediate: true }
);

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

    // 최소폭 제한(원하는대로 조절 가능)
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

// === 유틸리티 함수 ===

// 날짜 포맷팅
const formatDateTime = (datetime) => {
  if (!datetime) return "-";
  const date = new Date(datetime);
  return date
    .toLocaleString("ko-KR", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
    })
    .replace(/\. /g, "-")
    .replace(".", "");
};

// 심각도 텍스트
const getLevelText = (level) => {
  return level === 1 ? "경고" : level === 2 ? "화재" : "-";
};

// 쿼리스트링 생성
const buildQueryString = () => {
  const params = new URLSearchParams();

  if (filters.value.dateStart)
    params.append("dateStart", filters.value.dateStart);
  if (filters.value.dateEnd) params.append("dateEnd", filters.value.dateEnd);
  if (filters.value.cctvId) params.append("cctvId", filters.value.cctvId);

  const types = [];
  if (filters.value.typeFire) types.push("FIRE");
  if (filters.value.typeSmoke) types.push("SMOKE");
  if (types.length > 0) params.append("eventType", types.join(","));

  const levels = [];
  if (filters.value.level1) levels.push("1");
  if (filters.value.level2) levels.push("2");
  if (levels.length > 0) params.append("level", levels.join(","));

  const statuses = [];
  if (filters.value.statusNew) statuses.push("NEW");
  if (filters.value.statusConfirmed) statuses.push("CONFIRMED");
  if (filters.value.statusFalse) statuses.push("FALSE");
  if (filters.value.statusResolved) statuses.push("RESOLVED");
  if (statuses.length > 0) params.append("status", statuses.join(","));

  return params.toString();
};

/* =================================================
   ✅ 추가: 프론트(더미) 검색 필터 함수
================================================= */
const applyFilters = (list) => {
  const f = filters.value;

  return list.filter((e) => {
    // 날짜 필터 (detect_at 기준)
    if (f.dateStart || f.dateEnd) {
      const d = new Date(e.detected_at);
      if (f.dateStart && d < new Date(f.dateStart)) return false;

      if (f.dateEnd) {
        const end = new Date(f.dateEnd);
        end.setHours(23, 59, 59, 999);
        if (d > end) return false;
      }
    }

    // CCTV
    if (f.cctvId && e.cctv_id !== Number(f.cctvId)) return false;

    // 이벤트 타입
    const types = [];
    if (f.typeFire) types.push("FIRE");
    if (f.typeSmoke) types.push("SMOKE");
    if (types.length && !types.includes(e.event_type)) return false;

    // 심각도
    const levels = [];
    if (f.level1) levels.push(1);
    if (f.level2) levels.push(2);
    if (levels.length && !levels.includes(e.level)) return false;

    // 상태
    const statuses = [];
    if (f.statusNew) statuses.push("NEW");
    if (f.statusConfirmed) statuses.push("CONFIRMED");
    if (f.statusFalse) statuses.push("FALSE");
    if (f.statusResolved) statuses.push("RESOLVED");
    if (statuses.length && !statuses.includes(e.status)) return false;

    return true;
  });
};

// === API 연동 함수 ===

// 카메라 목록 조회
const fetchCameraList = async () => {
  try {
    // TODO: DB 연동 - GET /api/cctv
    const response = await fetch(`${API_BASE_URL}/cctv`);
    const data = await response.json();

    // CCTV 테이블에서 group_no와 cctv_index로 표시용 이름 생성
    cameraList.value = data.map((cam) => ({
      id: cam.id,
      displayName: `CAM ${cam.group_no}-${cam.cctv_index}`,
      location: cam.location,
    }));
  } catch (error) {
    console.error("Failed to fetch camera list:", error);
    // 더미 데이터
    cameraList.value = [
      { id: 1, displayName: "CAM 1-15", location: "1층 로비" },
      { id: 2, displayName: "CAM 4-9", location: "4층 복도" },
      { id: 3, displayName: "CAM 9-3", location: "9층 창고" },
    ];
  }
};

// 이벤트 목록 조회
const fetchEvents = async () => {
  try {
    // TODO: DB 연동 - GET /api/events?filters=...
    const queryString = buildQueryString();
    const response = await fetch(`${API_BASE_URL}/events?${queryString}`);
    const data = await response.json();

    // event 테이블과 cctv 테이블 JOIN하여 카메라 정보 포함
    eventList.value = data.map((event) => ({
      id: event.id,
      event_code: event.event_code,
      detected_at: event.detected_at,
      cctv_id: event.cctv_id,
      cctvName: event.cctv_name, // JOIN으로 가져온 카메라 이름
      event_type: event.event_type,
      level: event.level,
      status: event.status,
      confidence: event.confidence,
      thumbnailUrl: event.thumbnail_url, // 썸네일 이미지 URL
    }));
  } catch (error) {
    console.error("Failed to fetch events:", error);

    // ✅ 더미 데이터 (여러 개) + 필터 적용
    const dummy = [
      { id: 1, event_code: "EVT-001", detected_at: "2025-12-10T11:21:35", cctv_id: 1, cctvName: "CAM 1-15", event_type: "FIRE", level: 2, status: "NEW", confidence: 0.95, thumbnailUrl: null },
      { id: 2, event_code: "EVT-002", detected_at: "2025-12-10T09:10:20", cctv_id: 2, cctvName: "CAM 4-9", event_type: "SMOKE", level: 1, status: "CONFIRMED", confidence: 0.88, thumbnailUrl: null },
      { id: 3, event_code: "EVT-003", detected_at: "2025-12-09T17:55:00", cctv_id: 3, cctvName: "CAM 9-3", event_type: "FIRE", level: 2, status: "FALSE", confidence: 0.91, thumbnailUrl: null },
      { id: 4, event_code: "EVT-004", detected_at: "2025-12-09T08:15:10", cctv_id: 1, cctvName: "CAM 1-15", event_type: "SMOKE", level: 1, status: "RESOLVED", confidence: 0.73, thumbnailUrl: null },
      { id: 5, event_code: "EVT-005", detected_at: "2025-12-08T23:40:12", cctv_id: 2, cctvName: "CAM 4-9", event_type: "FIRE", level: 2, status: "NEW", confidence: 0.97, thumbnailUrl: null },
      { id: 6, event_code: "EVT-006", detected_at: "2025-12-08T06:02:01", cctv_id: 3, cctvName: "CAM 9-3", event_type: "SMOKE", level: 1, status: "NEW", confidence: 0.81, thumbnailUrl: null },
      { id: 7, event_code: "EVT-007", detected_at: "2025-12-07T14:30:45", cctv_id: 1, cctvName: "CAM 1-15", event_type: "FIRE", level: 2, status: "CONFIRMED", confidence: 0.90, thumbnailUrl: null },
      { id: 8, event_code: "EVT-008", detected_at: "2025-12-07T11:11:11", cctv_id: 2, cctvName: "CAM 4-9", event_type: "SMOKE", level: 1, status: "FALSE", confidence: 0.60, thumbnailUrl: null },
      { id: 9, event_code: "EVT-009", detected_at: "2025-12-06T22:59:59", cctv_id: 3, cctvName: "CAM 9-3", event_type: "FIRE", level: 2, status: "RESOLVED", confidence: 0.85, thumbnailUrl: null },
      { id: 10, event_code: "EVT-010", detected_at: "2025-12-06T10:05:00", cctv_id: 1, cctvName: "CAM 1-15", event_type: "SMOKE", level: 1, status: "CONFIRMED", confidence: 0.79, thumbnailUrl: null },
    ];

    eventList.value = applyFilters(dummy);
  }
};

// 이벤트 상세 정보 조회 (로그 + 이미지)
const fetchEventDetails = async (eventId) => {
  try {
    // TODO: DB 연동 - GET /api/events/:id/logs
    const logsResponse = await fetch(`${API_BASE_URL}/events/${eventId}/logs`);
    const logsData = await logsResponse.json();
    eventLogs.value = logsData;

    // TODO: DB 연동 - GET /api/events/:id/images
    const imagesResponse = await fetch(
      `${API_BASE_URL}/events/${eventId}/images`
    );
    const imagesData = await imagesResponse.json();

    eventImages.value = {
      rawImage:
        imagesData.find((img) => img.image_type === "RAW")?.image_url || null,
      boxedImage:
        imagesData.find((img) => img.image_type === "BOXED")?.image_url || null,
    };
  } catch (error) {
    console.error("Failed to fetch event details:", error);
    // 더미 데이터
    eventLogs.value = [
      {
        id: 1,
        created_at: "2025-12-10T11:21:35",
        action_type: "CREATE",
        detail: "최초 감지",
      },
      {
        id: 2,
        created_at: "2025-12-10T11:21:40",
        action_type: "SEND",
        detail: "카카오톡 발송",
      },
      {
        id: 3,
        created_at: "2025-12-10T11:21:50",
        action_type: "UPDATE_STATUS",
        detail: "담당자 확인",
      },
    ];
    eventImages.value = {
      rawImage: null,
      boxedImage:
        'data:image/svg+xml,%3Csvg xmlns="http://www.w3.org/2000/svg" width="600" height="400"%3E%3Crect width="600" height="400" fill="%23000"/%3E%3Crect x="200" y="100" width="200" height="200" fill="none" stroke="red" stroke-width="3"/%3E%3Ctext x="210" y="90" fill="red" font-size="14"%3EFIRE%3C/text%3E%3C/svg%3E',
    };
  }
};

// 날짜 필터 적용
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

// 검색 실행
const searchEvents = () => {
  selectedEvent.value = null;
  eventLogs.value = [];
  eventImages.value = { rawImage: null, boxedImage: null };
  fetchEvents();
};

// 수정 버튼
const startEdit = () => {
  isEditing.value = true;
};

// 저장 버튼
const saveEdit = () => {
  templates[activeTab.value] = {
    title: editableTemplate.value.title,
    body: editableTemplate.value.body,
  };

  isEditing.value = false;
  alertMessage.value = "저장되었습니다.";
  showAlert.value = true;
};

// 이벤트 선택
const selectEvent = (event) => {
  selectedEvent.value = event;
  fetchEventDetails(event.id);
};

// 이벤트 상태 업데이트
const updateEventStatus = async (newStatus) => {
  if (!selectedEvent.value) return;

  const messages = {
    CONFIRMED: "수정되었습니다.",
    FALSE: "저장되었습니다.",
    RESOLVED: "처리되었습니다.",
  };

  try {
    const response = await fetch(
      `${API_BASE_URL}/events/${selectedEvent.value.id}`,
      {
        method: "PUT",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          status: newStatus,
          action_by: 1,
        }),
      }
    );

    if (response.ok) {
      alertMessage.value = messages[newStatus] || "업데이트되었습니다.";
      showAlert.value = true;
      fetchEvents();
      if (selectedEvent.value) {
        fetchEventDetails(selectedEvent.value.id);
      }
    } else {
      alertMessage.value = "업데이트에 실패했습니다.";
      showAlert.value = true;
    }
  } catch (error) {
    console.error("Failed to update event status:", error);
    alertMessage.value = "업데이트 중 오류가 발생했습니다.";
    showAlert.value = true;
  }
};

// 초기 로드
onMounted(() => {
  fetchCameraList();
  fetchEvents();
});
</script>

<style scoped>
.chart-page {
  width: 100%;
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

/* 메인 컨텐츠 */
.main-content {
  display: flex;
  flex: 1;
  min-width: 0;
  max-height: 440px;
  gap: 0px;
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
  table-layout: fixed; /* ⭐ 이게 핵심 */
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

.event-table tbody {
  /* display: block; */
  overflow-y: auto;
  max-height: calc(100% - 45px);
}

.event-table thead,
.event-table tbody tr {
  /* display: table; */
  width: 100%;
  table-layout: fixed;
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
  min-height: 420px; /* 👈 여기서만 고정 */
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

.image-area {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  background: #000;
  border-radius: 6px;
  margin-bottom: 20px;
  min-height: 300px;
  position: relative;
}

.detection-image {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
}

.no-image {
  color: #666;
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

/* ================= TEMPLATE SECTION ================= */

.template-section {
  padding: 10px;
  flex-shrink: 0;
  background: white;
  border-top: 1px solid #ddd;
}

.template-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px; /* 간격 조절 */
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
}

/* 본문 */
.template-main {
  flex: 1;
  display: flex;
  flex-direction: column;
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
  height: 170px;
  padding: 10px;
  border: 1px solid #d1d5db;
  border-radius: 6px;
  background: #f9f9f9;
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
}

.template-vars h4 {
  font-size: 14px;
  margin-bottom: 10px;
  color: #333;
}

.template-vars ul {
  list-style: none;
  padding-left: 0;   /* ⭐ 핵심 */
  margin-left: 0;    /* 안전하게 같이 */
}

.template-vars li {
  margin-bottom: 8px;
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

/* 수정 모드 */
.template-main input.editing,
.template-main textarea.editing {
  background: #ffffff;
  border: 1px solid #2196f3;
}

/* 읽기 전용 */
.template-main input:disabled,
.template-main textarea:disabled {
  background: #f9f9f9;
  color: #555;
  cursor: not-allowed;
}

.template-main input:focus,
.template-main textarea:focus {
  outline: 2px solid #2196f3;
  outline-offset: 0;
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
    height: 400px;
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
</style>
