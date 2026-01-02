<template>
  <div class="page">
    <div class="frame">
      <!-- ================= 정보 수정 ================= -->
      <section class="card info-card">
        <div class="info-layout">
          <div class="info-title">정보 수정</div>

          <div class="info-form">
            <div class="form-row">
              <label>아이디 (수정 불가)</label>
              <input v-model="user.id" disabled />
            </div>

            <div
              class="form-row"
              :class="{ error: passwordErrors.password }"
              :data-error="passwordErrors.password"
            >
              <label>새 비밀번호</label>
              <input
                type="password"
                v-model="user.password"
                @input="validatePassword"
              />
            </div>

            <div
              class="form-row"
              :class="{ error: passwordErrors.confirm }"
              :data-error="passwordErrors.confirm"
            >
              <label>새 비밀번호 확인</label>
              <input
                type="password"
                v-model="user.passwordConfirm"
                @input="validatePasswordConfirm"
              />
            </div>

            <div
              class="form-row"
              :class="{ error: userPhoneError }"
              :data-error="userPhoneError"
            >
              <label>대표 연락처</label>
              <input
                v-model="user.phone"
                placeholder="010-1234-5678"
                @input="onUserPhoneInput"
              />
            </div>

            <div class="form-row">
              <label>회사명</label>
              <input v-model="user.company" />
            </div>

            <div class="form-row">
              <label>부서명</label>
              <input v-model="user.department" />
            </div>
          </div>

          <div class="info-actions">
            <button class="info-btn-save" @click="handleSaveUser">
              저장
            </button>
          </div>
        </div>
      </section>

      <!-- ================= 직원 목록 ================= -->
      <section class="card table-card">
        <div class="table-header">
          <h3>직원 경고 발송 목록</h3>
          <div class="table-top-actions">
            <button class="table-top-btn-search" @click="openSearchEmployee">
              검색
            </button>
            <button class="table-top-btn-add" @click="openAddEmployee">
              직원 추가
            </button>
            <button class="table-top-btn-delete" @click="confirmDelete">
              삭제
            </button>
          </div>
        </div>

        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>체크</th>
                <th>직원명</th>
                <th>부서</th>
                <th>직급</th>
                <th>연락처</th>
                <th>발송 여부</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="emp in employees" :key="emp.id">
                <td><input type="checkbox" v-model="emp.checked" /></td>
                <td>{{ emp.name }}</td>
                <td>{{ emp.department }}</td>
                <td>{{ emp.position }}</td>
                <td>{{ emp.phone }}</td>
                <td>
                  <label class="switch disabled">
  <input type="checkbox" :checked="emp.enabled" disabled />
  <span class="slider"></span>
</label>

                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>
  </div>

  <!-- ================= 검색 모달 ================= -->
  <SearchEmployeeModal
    v-if="showSearchEmployee"
    :employees="employees"
    @close="showSearchEmployee = false"
    @edit="openEditEmployee"
    @delete="confirmDelete"
  />

  <!-- ================= 직원 추가 ================= -->
  <AddEmployeeModal
    v-if="showAddEmployee"
    @close="closeAddEmployee"
    @submit="handleAddEmployee"
  />

  <!-- ================= 삭제 확인 ================= -->
  <DeleteConfirmModal
    v-if="showDeleteConfirm"
    title="직원 삭제"
    message="선택한 직원을 삭제하시겠습니까?"
    @confirm="deleteCheckedEmployees"
    @cancel="showDeleteConfirm = false"
  />

  <!-- ================= 직원 수정 ================= -->
  <EditEmployeeModal
    v-if="showEditEmployee"
    :employee="selectedEmployee"
    @save="applyUpdate"
    @close="showEditEmployee = false"
  />

  <!-- ================= Alert ================= -->
  <AlertModal
    v-if="showSelectError"
    title="삭제 불가"
    message="삭제할 직원을 선택하세요."
    confirmText="확인"
    @close="showSelectError = false"
  />
  <AlertModal
    v-if="showDeleteDone"
    title="삭제 완료"
    message="선택한 직원이 삭제되었습니다."
    confirmText="확인"
    @close="showDeleteDone = false"
  />
  <AlertModal
    v-if="showAddDone"
    title="직원 추가 완료"
    message="직원이 정상적으로 추가되었습니다."
    confirmText="확인"
    @close="showAddDone = false"
  />

  <!-- ✅ 정보 수정 완료 Alert -->
  <AlertModal
    v-if="showUserUpdateDone"
    title="정보 수정 완료"
    message="정보가 정상적으로 수정되었습니다."
    confirmText="확인"
    @close="showUserUpdateDone = false"
  />
</template>

<script setup>
import { reactive, ref, onMounted } from "vue";
import AlertModal from "@/components/AlertModal.vue";
import DeleteConfirmModal from "@/components/DeleteConfirmModal.vue";
import AddEmployeeModal from "@/components/AddEmployeeModal.vue";
import SearchEmployeeModal from "@/components/SearchEmployeeModal.vue";
import EditEmployeeModal from "@/components/EmployeeEditModal.vue";

/* =========================
   공용: phone format helpers
========================= */
const toDigits = (v) => String(v || "").replace(/\D/g, "");
const fmtPhone = (digits) => {
  const n = toDigits(digits);
  if (n.length === 11) return `${n.slice(0, 3)}-${n.slice(3, 7)}-${n.slice(7)}`;
  if (n.length === 10) return `${n.slice(0, 3)}-${n.slice(3, 6)}-${n.slice(6)}`;
  return String(digits || "");
};

/* =========================
   직원 API (BE 기준)
   - GET  /api/employees
   - POST /api/employees
   - PATCH /api/employees/{id}  { sms_enabled: boolean, ... }
   - DELETE /api/employees/{id}
   ※ POST/DELETE는 프로젝트에 이미 있을 확률이 높지만,
     만약 404면 BE 라우터가 아직 없는 겁니다(확실).
========================= */
const apiGetEmployees = async () => {
  const res = await fetch("/api/employees");
  const json = await res.json();
  if (!json?.ok) throw new Error(json?.detail || "failed to fetch employees");
  return json.data?.items || [];
};

const apiPatchEmployee = async (id, payload) => {
  const res = await fetch(`/api/employees/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const json = await res.json();
  if (!json?.ok) throw new Error(json?.detail || "failed to patch employee");
  return json.data?.item;
};

const apiPostEmployee = async (payload) => {
  const res = await fetch("/api/employees", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const json = await res.json();
  if (!json?.ok) throw new Error(json?.detail || "failed to create employee");
  return json.data?.item;
};

const apiDeleteEmployee = async (id) => {
  const res = await fetch(`/api/employees/${id}`, { method: "DELETE" });
  const json = await res.json().catch(() => null);

  // 어떤 BE는 {"ok":true} 대신 204를 줄 수 있어서 처리
  if (res.status === 204) return true;
  if (!json?.ok) throw new Error(json?.detail || "failed to delete employee");
  return true;
};

/* ================= 사용자 ================= */
const user = reactive({
  id: "admin",
  password: "",
  passwordConfirm: "",
  phone: "",
  company: "OO테크 주식회사",
  department: "관제센터",
});

/* ================= 비밀번호 ================= */
const passwordErrors = reactive({ password: "", confirm: "" });
const passwordRegex =
  /^(?=.*[a-zA-Z])(?=.*\d)(?=.*[!@#$%^&*()_+{}\[\]:;<>,.?~\-=/]).{8,20}$/;

const validatePassword = () => {
  passwordErrors.password =
    user.password && !passwordRegex.test(user.password)
      ? "영문, 숫자, 특수문자 포함 8~20자"
      : "";
};

const validatePasswordConfirm = () => {
  passwordErrors.confirm =
    user.passwordConfirm && user.password !== user.passwordConfirm
      ? "비밀번호가 일치하지 않습니다."
      : "";
};

/* ================= 전화번호 ================= */
const phoneRegex = /^01[0-9]-\d{3,4}-\d{4}$/;
const userPhoneError = ref("");

const formatPhoneNumber = (v) => {
  const n = String(v || "").replace(/\D/g, "").slice(0, 11);
  if (n.length <= 3) return n;
  if (n.length <= 6) return `${n.slice(0, 3)}-${n.slice(3)}`;
  if (n.length <= 10) return `${n.slice(0, 3)}-${n.slice(3, 6)}-${n.slice(6)}`;
  return `${n.slice(0, 3)}-${n.slice(3, 7)}-${n.slice(7)}`;
};

const onUserPhoneInput = (e) => {
  user.phone = formatPhoneNumber(e.target.value);
  userPhoneError.value =
    user.phone && !phoneRegex.test(user.phone)
      ? "전화번호 형식이 올바르지 않습니다."
      : "";
};

/* ================= 정보 저장 ================= */
const showUserUpdateDone = ref(false);

const handleSaveUser = () => {
  if (passwordErrors.password || passwordErrors.confirm) return;
  if (userPhoneError.value) return;

  // 👉 API 연동 위치 (이번 작업 범위 밖이면 그대로 두셔도 됩니다)
  showUserUpdateDone.value = true;
};

/* ================= 직원 (서버 연동) =================
   화면용 모델:
   { id, name, department, position, phone, enabled, checked }
   서버 모델:
   { employee_id, name, phone_number, sms_enabled }
==================================================== */
const employees = reactive([]); // ✅ 더미 제거

const hydrateEmployees = (items) => {
  employees.splice(
    0,
    employees.length,
    ...items.map((e) => ({
      id: e.employee_id,
      name: e.name,
      department: "", // DB 없음(현재)
      position: "",   // DB 없음(현재)
      phone: fmtPhone(e.phone_number),
      enabled: !!e.sms_enabled,
      checked: false,
    }))
  );
};

const reloadEmployees = async () => {
  const items = await apiGetEmployees();
  hydrateEmployees(items);
};

onMounted(() => {
  reloadEmployees().catch((e) => console.error(e));
});

/* ================= 직원 관리 (모달/알림) ================= */
const showSearchEmployee = ref(false);
const showAddEmployee = ref(false);
const showAddDone = ref(false);
const showDeleteConfirm = ref(false);
const showDeleteDone = ref(false);
const showSelectError = ref(false);
const showEditEmployee = ref(false);

const selectedEmployee = reactive({
  id: null,
  name: "",
  department: "",
  position: "",
  phone: "",
  enabled: false,
});

const openSearchEmployee = () => (showSearchEmployee.value = true);
const openAddEmployee = () => (showAddEmployee.value = true);
const closeAddEmployee = () => (showAddEmployee.value = false);

/* ✅ 직원 추가: POST로 생성 후 목록 갱신 */
const handleAddEmployee = async (emp) => {
  try {
    // AddEmployeeModal에서 emp가 어떤 키로 오든 방어적으로 처리
    const name = (emp?.name || "").trim();
    const phone = fmtPhone(emp?.phone || emp?.phone_number || "");
    const phoneDigits = toDigits(phone);

    if (!name) throw new Error("이름이 비었습니다.");
    if (!phoneDigits) throw new Error("연락처가 비었습니다.");

    // 서버는 phone_number가 digits로 저장되는 상태라 digits로 보냅니다.
    // enabled는 정책상 신규는 true로 시작(원하면 변경 가능)
    const payload = {
      name,
      phone_number: phoneDigits,
      sms_enabled: true,
    };

    await apiPostEmployee(payload);

    await reloadEmployees();
    closeAddEmployee();
    showAddDone.value = true;
  } catch (e) {
    console.error(e);
    // 기존 AlertModal 재활용하고 싶으면 하나 더 띄우셔도 됩니다.
    alert(e?.message || "직원 추가 실패");
  }
};

/* ✅ 삭제 확인: 체크된 게 없으면 막기 */
const confirmDelete = () => {
  if (!employees.some((e) => e.checked)) {
    showSelectError.value = true;
    return;
  }
  showDeleteConfirm.value = true;
};

/* ✅ 직원 삭제: DELETE 호출 후 목록 갱신 */
const deleteCheckedEmployees = async () => {
  try {
    const ids = employees.filter((e) => e.checked).map((e) => e.id);
    for (const id of ids) {
      await apiDeleteEmployee(id);
    }
    await reloadEmployees();
    showDeleteConfirm.value = false;
    showDeleteDone.value = true;
  } catch (e) {
    console.error(e);
    alert(e?.message || "직원 삭제 실패");
  }
};

/* ✅ 검색 모달에서 수정 눌렀을 때: 선택 1명 편집 모달로 */
const openEditEmployee = (emp) => {
  Object.assign(selectedEmployee, emp);
  showSearchEmployee.value = false;
  showEditEmployee.value = true;
};

/* ✅ 직원 수정: 여기서만 토글(enabled) 변경이 발생 (요구사항) */
const applyUpdate = async (updated) => {
  try {
    // updated: { id, name, phone, enabled, ... }
    const id = updated?.id;
    const name = (updated?.name || "").trim();
    const phoneDigits = toDigits(updated?.phone);

    if (!id) throw new Error("id가 없습니다.");
    if (!name) throw new Error("이름이 비었습니다.");
    if (!phoneDigits) throw new Error("연락처가 비었습니다.");

    // 핵심: enabled -> sms_enabled
    const payload = {
      name,
      phone_number: phoneDigits,
      sms_enabled: !!updated.enabled,
    };

    const item = await apiPatchEmployee(id, payload);

    // 로컬 즉시 반영(또는 reloadEmployees로 통일해도 됩니다)
    const target = employees.find((e) => e.id === id);
    if (target) {
      target.name = item.name;
      target.phone = fmtPhone(item.phone_number);
      target.enabled = !!item.sms_enabled;
      target.checked = false;
    }

    showEditEmployee.value = false;
  } catch (e) {
    console.error(e);
    alert(e?.message || "직원 수정 실패");
  }
};
</script>

<style scoped>
/* ================= GLOBAL RESET ================= */
:global(html, body, #app) {
  height: 100%;
  margin: 0;
}

:global(body) {
  overflow: hidden; /* PC 페이지 스크롤 차단 */
}

/* ================= PAGE ================= */
.page {
  height: 100%;
  background: #f5f5f5;
  padding: 16px;
  box-sizing: border-box;
  display: flex;
  min-height: 0;
}

/* ================= FRAME ================= */
.frame {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 14px;
  min-height: 0;
}

/* ================= CARD ================= */
.card {
  background: #ffffff;
  border: 1px solid #d0d0d0;
  border-radius: 8px;
  padding: 22px;
  box-sizing: border-box;
}

/* ================= INFO CARD ================= */
.info-card {
  flex: 0 0 auto;
}

.info-layout {
  display: grid;
  grid-template-columns: 140px 1fr 160px;
  gap: 18px;
  align-items: start;
}

.info-title {
  font-size: 36px;
  font-weight: 700;
  color: #222;
  padding-top: 28px;
  padding-left: 28px;
  padding-right: 28px;
  white-space: nowrap; /* 줄바꿈 금지 */
}
.info-layout {
  padding: 16px 28px; /* ← 여기서 조절 */
}

/* ================= INFO FORM ================= */
.info-form {
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding-left: 180px;
}

.form-row label {
  display: block;
  font-size: 14px;
  color: #555;
  margin-bottom: 4px;
}

.form-row input {
  width: 100%;
  max-width: 920px;
  height: 40px;
  padding: 0 14px;
  font-size: 14px;
  border: 1px solid #dcdcdc;
  border-radius: 6px;
  box-sizing: border-box;
}

.form-row input:disabled {
  background: #f3f3f3;
}

/* ================= BUTTON BASE ================= */
button {
  height: 34px;
  padding: 0 14px;
  font-size: 14px;
  border-radius: 6px;
  border: none;
  cursor: pointer;
}

/* ================= INFO BUTTONS ================= */
.info-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.info-btn-update {
  background: #f59e0b; 
  color: #fff;
  padding : 0px 30px;
}

.info-btn-save {
  background: #2563eb;
  color: #fff;
  padding : 0px 30px;
}
.info

.info-btn-delete1 {
  background: #ef4444;
  color: #fff;
  padding : 0px 30px;
} 
.info-btn-cancel {
  background: #ef4444;
  color: #fff;
  padding : 0px 30px;
}

/* ================= TABLE CARD ================= */
.table-card {
  flex: 1 1 auto;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

/* ================= TABLE HEADER ================= */
.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 10px;
  flex: 0 0 auto;
}

.table-header h3 {
  font-size: 16px;
  font-weight: 600;
  margin: 0;
}

/* ================= TABLE TOP BUTTONS ================= */
.table-top-actions {
  display: flex;
  gap: 8px;
}

.table-top-btn-add {
  background: #2563eb; /* 초록 */
  color: #fff;
}

.table-top-btn-delete {
  background: #ef4444;
  color: #fff;
  padding: 0px 30px;
}
.table-top-btn-search {
  background: #6b7280; /* 회색 */
  color: #fff;
  padding: 0px 30px;
}

/* ================= TABLE ================= */
.table-wrap {
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto; /* 테이블만 스크롤 */
  border-radius: 6px;
}

table {
  width: 100%;
  min-width: 720px;
  border-collapse: collapse;
  font-size: 14px;
}

th,
td {
  padding: 12px;
  border-bottom: 1px solid #e5e7eb;
  text-align: center;
}

th {
  background: #f9fafb;
  font-weight: 600;
}

/* ================= TABLE BOTTOM BUTTON ================= */
.table-bottom-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #e5e7eb;
}

.table-bottom-btn-save {
  background: #2563eb;
  color: #fff;
  padding: 0px 30px;
}

/* ================= SWITCH ================= */
.switch {
  position: relative;
  display: inline-block;
  width: 36px;
  height: 18px;
}

.switch input {
  display: none;
}

.slider {
  position: absolute;
  inset: 0;
  background: #ccc;
  border-radius: 999px;
  transition: background 0.2s;
}

.slider::before {
  content: "";
  position: absolute;
  width: 14px;
  height: 14px;
  top: 2px;
  left: 2px;
  background: #fff;
  border-radius: 50%;
  transition: transform 0.2s;
}

.switch input:checked + .slider {
  background: #22c55e;
}

.switch input:checked + .slider::before {
  transform: translateX(18px);
}

/* ================= RESPONSIVE ================= */
@media (max-width: 900px) {
  :global(body) {
    overflow: auto;
  }

  .page {
    height: auto;
  }

  .frame {
    min-height: auto;
  }

  .info-layout {
    grid-template-columns: 1fr;
  }

  .info-actions {
    flex-direction: row;
    justify-content: flex-end;
  }

  table {
    min-width: 720px;
  }
}

/* ================= ADD EMPLOYEE MODAL ================= */
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1000;
}

.modal-box {
  width: 520px;          /* 가로도 살짝 여유 */
  height: 600px;         /* ✅ 세로 고정 */
  background: #fff;
  border-radius: 12px;
  padding: 24px;
  box-sizing: border-box;

  display: flex;         /* 🔥 내부 레이아웃 제어 */
  flex-direction: column;
}

.modal-box .title {
  margin: 0 0 16px;
  font-size: 18px;
  font-weight: 700;
}

/* modal-form은 버튼 영역 제외한 본문 */
.modal-form {
  flex: 1;               /* 🔥 남는 높이 전부 차지 */
  display: flex;
  flex-direction: column;
  gap: 14px;
  overflow: hidden;      /* 전체 스크롤 차단 */
}



.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 20px;
}

/* ================= INPUT ERROR (공간 고정) ================= */
.input-error {
  min-height: 14px; /* ← 항상 공간 확보 */
  margin-top: 4px;

  font-size: 12px;
  line-height: 14px;
  color: #ef4444;
}

/* 기존 간격 유지용 */
.form-row {
  position: relative;
}

.form-row.error::after {
  content: attr(data-error);
  position: absolute;
  left: 0;
  bottom: -14px;
  font-size: 12px;
  line-height: 12px;
  color: #ef4444;
}

/* 검색 모달 컨트롤 */
.search-controls {
  display: flex;
  gap: 8px;
}

.search-controls input,
.search-controls select {
  height: 36px;
  padding: 0 10px;
  border: 1px solid #dcdcdc;
  border-radius: 6px;
}
/* 검색 결과 리스트만 스크롤 */
.search-result-list {
  flex: 1;
  overflow-y: auto;
  list-style: none;
  padding: 8px;                 /* 🔥 내부 여백 줄임 */
  margin: 0;
  background: #fafafa;
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  min-height: 400px;            /* ✅ 체감 카드 높이 */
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

.search-controls {
  display: flex;
  gap: 8px;
  align-items: center;
}

.search-controls select {
  width: 120px;
  height: 36px;
}

.search-controls input {
  flex: 1;
  height: 36px;
  padding: 0 10px;
}

.search-btn {
  height: 36px;
  padding: 0 16px;
  background: #2563eb;
  white-space: nowrap;
  color: #fff;
  border-radius: 6px;
  border: none;
  cursor: pointer;
}

.switch.disabled {
  pointer-events: none;   /* 클릭 차단 */
  opacity: 0.5;           /* 비활성 느낌 */
}

</style>