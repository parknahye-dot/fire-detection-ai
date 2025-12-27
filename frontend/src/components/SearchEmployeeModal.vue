<template>
  <div class="modal-backdrop" @click.self="handleClose">
    <div class="modal-box">
      <h3 class="title">직원 검색</h3>

      <div class="modal-form">
        <!-- 검색 컨트롤 -->
        <div class="search-controls">
          <select v-model="searchDepartment">
            <option value="">전체 부서</option>
            <option v-for="d in departments" :key="d" :value="d">
              {{ d }}
            </option>
          </select>

          <input
            :value="searchName"
            placeholder="직원명 검색"
            @input="onInput"
            @compositionend="onInput"
          />
        </div>

        <!-- 검색 결과 -->
        <ul class="search-result-list">
          <li v-for="emp in filtered" :key="emp.id">
            <label class="search-row">
              <input type="checkbox" v-model="emp.checked" />
              <div class="search-info">
                <strong>{{ emp.name }}</strong>
                <span>{{ emp.department }} / {{ emp.position }}</span>
              </div>
            </label>
          </li>

          <li v-if="filtered.length === 0" class="empty">
            검색 결과가 없습니다.
          </li>
        </ul>
      </div>

      <!-- 에러 메시지 -->
      <p v-if="actionError" class="action-error">
        {{ actionError }}
      </p>

      <!-- 하단 버튼 -->
      <div class="modal-actions">
        <button
          class="info-btn-delete"
          :disabled="checkedEmployees.length === 0"
          @click="handleDelete"
        >
          삭제
        </button>

        <!-- 🔥 수정은 여기서 끝 -->
        <button class="info-btn-update" @click="onEdit">
          수정
        </button>

        <button class="info-btn-save" @click="handleClose">
          닫기
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from "vue";

const props = defineProps({
  employees: {
    type: Array,
    required: true,
  },
});

const emit = defineEmits(["edit", "delete", "close"]);

const searchName = ref("");
const searchDepartment = ref("");
const actionError = ref("");

/* ================= 초기화 ================= */

const resetState = () => {
  props.employees.forEach((e) => (e.checked = false));
  searchName.value = "";
  searchDepartment.value = "";
  actionError.value = "";
};

/* ================= 액션 ================= */

const handleClose = () => {
  resetState();
  emit("close");
};

const handleDelete = () => {
  emit("delete");
};

/* ================= watch ================= */

watch([searchName, searchDepartment], () => {
  props.employees.forEach((e) => (e.checked = false));
  actionError.value = "";
});

watch(
  () => props.employees.map((e) => e.checked),
  () => {
    actionError.value = "";
  }
);

/* ================= 계산 ================= */

const departments = computed(() => [
  ...new Set(props.employees.map((e) => e.department)),
]);

const filtered = computed(() => {
  const name = searchName.value.toLowerCase();

  return props.employees.filter(
    (e) =>
      (!name || e.name.toLowerCase().includes(name)) &&
      (!searchDepartment.value ||
        e.department === searchDepartment.value)
  );
});

const checkedEmployees = computed(() =>
  props.employees.filter((e) => e.checked)
);

/* ================= 입력 ================= */

const onInput = (e) => {
  searchName.value = e.target.value;
};

/* ================= 수정 ================= */

const onEdit = () => {
  if (checkedEmployees.value.length === 0) {
    actionError.value = "수정할 직원을 선택하세요.";
    return;
  }

  if (checkedEmployees.value.length > 1) {
    actionError.value = "수정은 한 명만 선택할 수 있습니다.";
    return;
  }

  emit("edit", checkedEmployees.value[0]);
  resetState(); // 검색 모달은 여기서 역할 끝
};
</script>

<style scoped>
/* ================= SEARCH MODAL BACKDROP ================= */
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
}

/* ================= SEARCH MODAL BOX ================= */
.modal-box {
  width: 520px;
  height: 600px;
  background: #fff;
  border-radius: 12px;
  padding: 24px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
}

.modal-box .title {
  margin: 0 0 16px;
  font-size: 18px;
  font-weight: 700;
}

/* ================= MODAL FORM ================= */
.modal-form {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 14px;
  overflow: hidden;
}

/* ================= SEARCH CONTROLS ================= */
.search-controls {
  display: flex;
  gap: 8px;
  align-items: center;
}

.search-controls select {
  width: 120px;
  height: 36px;
  padding: 0 10px;
  border: 1px solid #dcdcdc;
  border-radius: 6px;
}

.search-controls input {
  flex: 1;
  height: 36px;
  padding: 0 10px;
  border: 1px solid #dcdcdc;
  border-radius: 6px;
}

.search-btn {
  height: 36px;
  padding: 0 25px;
  background: #6b7280;
  color: #fff;
  border-radius: 6px;
  border: none;
  cursor: default;
  opacity: 0.6;
}

/* ================= SEARCH RESULT LIST ================= */
.search-result-list {
  flex: 1;
  overflow-y: auto;
  list-style: none;
  padding: 8px;
  margin: 0;
  background: #fafafa;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  min-height: 400px;
}

.search-row {
  display: flex;
  gap: 10px;
  padding: 10px;
  cursor: pointer;
}

.search-row:hover {
  background: #f3f4f6;
}

.search-info {
  display: flex;
  flex-direction: column;
}

.search-info span {
  font-size: 12px;
  color: #6b7280;
}

.empty {
  padding: 12px;
  text-align: center;
  color: #9ca3af;
}

/* ================= MODAL ACTIONS ================= */
.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 20px;
}

/* ================= BUTTONS ================= */
.info-btn-update {
  background: #2563eb;
  color: #fff;
  padding: 0 30px;
  height: 34px;
  border-radius: 6px;
  border: none;
  cursor: pointer;
}

.info-btn-update:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.info-btn-delete {
  background: #ef4444;
  color: #fff;
  padding: 0 30px;
  height: 34px;
  border-radius: 6px;
  border: none;
  cursor: pointer;
}

.info-btn-save {
  background: #9ca3af;
  color: #fff;
  padding: 0 30px;
  height: 34px;
  border-radius: 6px;
  border: none;
  cursor: pointer;
}

.search-controls select {
  width: 120px;
  height: 36px;
  padding: 0 36px 0 10px; /* ← 오른쪽 패딩 늘림 */
  border: 1px solid #dcdcdc;
  border-radius: 6px;

  appearance: none; /* 기본 화살표 제거 */
  -webkit-appearance: none;
  -moz-appearance: none;

  background-image: url("data:image/svg+xml;utf8,<svg fill='%236b7280' height='20' viewBox='0 0 24 24' width='20' xmlns='http://www.w3.org/2000/svg'><path d='M7 10l5 5 5-5z'/></svg>");
  background-repeat: no-repeat;
  background-position: right 12px center; /* ← 박스랑 여백 생김 */
  background-size: 20px;
}

.action-error {
  margin-top: 8px;
  font-size: 13px;
  color: #ef4444;
  text-align: right;
}

/* ================= DISABLED BUTTON UX ================= */
button:disabled {
  opacity: 0.4; /* 색 흐리게 */
  cursor: not-allowed; /* 클릭 불가 커서 */
}

/* hover 효과 제거 (disabled인데 색 바뀌는 거 방지) */
button:disabled:hover {
  background: inherit;
}
</style>
