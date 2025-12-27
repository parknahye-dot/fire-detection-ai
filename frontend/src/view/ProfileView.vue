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
            <button class="info-btn-save">저장</button>
            <button class="info-btn-delete">삭제</button>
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
                <td>
                  <input type="checkbox" v-model="emp.checked" />
                </td>
                <td>{{ emp.name }}</td>
                <td>{{ emp.department }}</td>
                <td>{{ emp.position }}</td>
                <td>{{ emp.phone }}</td>
                <td>
                  <label class="switch">
                    <input type="checkbox" v-model="emp.enabled" />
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

  <!-- ================= 직원 수정 (🔥 교체된 부분) ================= -->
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
</template>

<script setup>
import { reactive, ref } from "vue";
import AlertModal from "@/components/AlertModal.vue";
import DeleteConfirmModal from "@/components/DeleteConfirmModal.vue";
import AddEmployeeModal from "@/components/AddEmployeeModal.vue";
import SearchEmployeeModal from "@/components/SearchEmployeeModal.vue";
import EditEmployeeModal from "@/components/EmployeeEditModal.vue";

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

const formatPhoneNumber = (v) => {
  const n = v.replace(/\D/g, "").slice(0, 11);
  if (n.length <= 3) return n;
  if (n.length <= 6) return `${n.slice(0, 3)}-${n.slice(3)}`;
  if (n.length <= 10)
    return `${n.slice(0, 3)}-${n.slice(3, 6)}-${n.slice(6)}`;
  return `${n.slice(0, 3)}-${n.slice(3, 7)}-${n.slice(7)}`;
};

const userPhoneError = ref("");

const onUserPhoneInput = (e) => {
  user.phone = formatPhoneNumber(e.target.value);
  userPhoneError.value =
    user.phone && !phoneRegex.test(user.phone)
      ? "전화번호 형식이 올바르지 않습니다."
      : "";
};

/* ================= 직원 ================= */
const employees = reactive([
  { id: 1, name: "박나혜", department: "인사팀", position: "회장", phone: "010-1234-5678", enabled: true, checked: false },
  { id: 2, name: "배수현", department: "IT팀", position: "이사", phone: "010-9876-5432", enabled: false, checked: false },
  { id: 3, name: "박주환", department: "관제센터", position: "수습", phone: "010-5555-6666", enabled: true, checked: false },
  { id: 4, name: "데빌비", department: "IT팀", position: "대리", phone: "010-9876-5432", enabled: false, checked: false },
  { id: 5, name: "한지은", department: "관제센터", position: "사원", phone: "010-2222-3333", enabled: true, checked: false },
  { id: 6, name: "오승현", department: "인사팀", position: "대리", phone: "010-4444-5555", enabled: true, checked: false },
  { id: 7, name: "서지훈", department: "관제센터", position: "과장", phone: "010-6666-7777", enabled: false, checked: false },
  { id: 8, name: "강다은", department: "IT팀", position: "사원", phone: "010-8888-9999", enabled: true, checked: false },
]);

/* ================= 검색 ================= */
const showSearchEmployee = ref(false);
const openSearchEmployee = () => {
  showSearchEmployee.value = true;
};

/* ================= 직원 추가 ================= */
const showAddEmployee = ref(false);
const showAddDone = ref(false);

const openAddEmployee = () => {
  showAddEmployee.value = true;
};

const closeAddEmployee = () => {
  showAddEmployee.value = false;
};

const handleAddEmployee = (emp) => {
  employees.push({
    id: Date.now(),
    ...emp,
    enabled: true,
    checked: false,
  });
  closeAddEmployee();
  showAddDone.value = true;
};

/* ================= 삭제 ================= */
const showDeleteConfirm = ref(false);
const showDeleteDone = ref(false);
const showSelectError = ref(false);

const confirmDelete = () => {
  if (!employees.some((e) => e.checked)) {
    showSelectError.value = true;
    return;
  }
  showDeleteConfirm.value = true;
};

const deleteCheckedEmployees = () => {
  for (let i = employees.length - 1; i >= 0; i--) {
    if (employees[i].checked) employees.splice(i, 1);
  }
  showDeleteConfirm.value = false;
  showDeleteDone.value = true;
};

/* ================= 직원 수정 ================= */
const showEditEmployee = ref(false);

const selectedEmployee = reactive({
  id: null,
  name: "",
  department: "",
  position: "",
  phone: "",
  enabled: false,
});

const openEditEmployee = (emp) => {
  selectedEmployee.id = emp.id;
  selectedEmployee.name = emp.name;
  selectedEmployee.department = emp.department;
  selectedEmployee.position = emp.position;
  selectedEmployee.phone = emp.phone;
  selectedEmployee.enabled = emp.enabled;

  showSearchEmployee.value = false;
  showEditEmployee.value = true;
};

const applyUpdate = (updated) => {
  const target = employees.find((e) => e.id === updated.id);
  if (!target) return;

  Object.assign(target, updated);
  showEditEmployee.value = false;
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

.info-btn-delete {
  background: #ef4444;
  color: #fff;
}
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

</style>
