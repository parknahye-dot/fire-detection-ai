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
                  <!-- ✅ 목록 토글은 “표시만(disabled)” 고정 -->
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
    @delete="confirmDeleteFromSearch"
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
    @confirm="deleteEmployeesConfirmed"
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

  <!-- ✅ 정보 수정 실패/입력 오류 Alert -->
  <AlertModal
    v-if="showUserValidationError"
    title="입력 오류"
    :message="userValidationMessage"
    confirmText="확인"
    @close="showUserValidationError = false"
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
   ✅ 공용: 안전 응답 파서
   - 204/빈 body에서 res.json() 호출 금지
   - text 먼저 읽고, JSON이면 파싱
========================= */
const fetchTextThenJson = async (url, options = {}) => {
  const res = await fetch(url, options);
  const contentType = (res.headers.get("content-type") || "").toLowerCase();

  if (res.status === 204) {
    return { res, text: "", json: null };
  }

  const text = await res.text().catch(() => "");
  if (!text) {
    return { res, text: "", json: null };
  }

  if (contentType.includes("application/json")) {
    try {
      return { res, text, json: JSON.parse(text) };
    } catch {
      return { res, text, json: null };
    }
  }

  return { res, text, json: null };
};

/* =========================
   ✅ 사용자 API (BE 기준: /api/users/*)
   - GET  /api/users/me
   - PATCH /api/users/me
========================= */
const apiGetMe = async () => {
  const { res, json, text } = await fetchTextThenJson("/api/users/me");
  if (!res.ok) throw new Error(text || `failed to fetch me (${res.status})`);
  if (!json?.ok) throw new Error(json?.error?.message || "failed to fetch me");
  return json.data; // null 가능
};

const apiPatchMe = async (payload) => {
  const { res, json, text } = await fetchTextThenJson("/api/users/me", {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok) throw new Error(text || `failed to patch me (${res.status})`);
  if (!json?.ok) throw new Error(json?.error?.message || "failed to patch me");
  return json.data; // me payload or null
};

/* ================= 사용자 ================= */
const user = reactive({
  // ✅ 화면에 표시되는 값: username(수정 불가)
  id: "admin",

  // ✅ B 정책: 정보수정탭에서도 비번 변경 허용 (new_password로 전송)
  password: "",
  passwordConfirm: "",

  // ✅ BE snake_case ↔ FE camelCase 매핑 대상
  phone: "",
  company: "",
  department: "",
});

/* ✅ 입력 오류 모달 */
const showUserValidationError = ref(false);
const userValidationMessage = ref("");
const openUserValidationError = (msg) => {
  userValidationMessage.value = msg;
  showUserValidationError.value = true;
};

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

/* =========================
   ✅ 사용자 로드/저장
========================= */
const showUserUpdateDone = ref(false);

const loadMe = async () => {
  const data = await apiGetMe();

  // users 테이블이 비어있을 수도 있으니 null 처리
  if (!data) return;

  // ✅ BE 응답 스키마(확정): username/company_name/department_name/phone_number
  user.id = data.username ?? user.id;
  user.company = data.company_name ?? "";
  user.department = data.department_name ?? "";
  user.phone = data.phone_number ? fmtPhone(data.phone_number) : "";

  // 비번 입력칸은 항상 비워둠(보안/UX)
  user.password = "";
  user.passwordConfirm = "";
  passwordErrors.password = "";
  passwordErrors.confirm = "";
  userPhoneError.value = "";
};

const handleSaveUser = async () => {
  // 프론트 유효성
  validatePassword();
  validatePasswordConfirm();

  // ✅ 전화번호 형식 안내
  if (userPhoneError.value) {
    openUserValidationError("대표 연락처 형식이 올바르지 않습니다.\n예) 010-1234-5678");
    return;
  }

  // ✅ B 정책: 정보수정 탭에서도 new_password로 비번 변경 허용
  const pw = (user.password || "").trim();
  const pwc = (user.passwordConfirm || "").trim();

  if (pw || pwc) {
    if (!passwordRegex.test(pw)) {
      openUserValidationError(
        "비밀번호 형식이 올바르지 않습니다.\n\n- 8~20자\n- 영문 포함\n- 숫자 포함\n- 특수문자 포함"
      );
      return;
    }
    if (pw !== pwc) {
      openUserValidationError("비밀번호 확인이 일치하지 않습니다.");
      return;
    }
  } else {
    // 비번 미변경이면 비번 관련 에러 제거
    passwordErrors.password = "";
    passwordErrors.confirm = "";
  }

  const company = (user.company || "").trim();
  const department = (user.department || "").trim();

  // 원하시면 이 두 개는 허용으로 풀어도 됩니다.
  if (!company) {
    openUserValidationError("회사명을 입력해 주세요.");
    return;
  }
  if (!department) {
    openUserValidationError("부서명을 입력해 주세요.");
    return;
  }

  // ✅ PATCH payload: 반드시 snake_case
  const payload = {
    company_name: company,
    department_name: department,
    phone_number: (user.phone || "").trim(),
  };
  if (pw) payload.new_password = pw;

  try {
    // 1) 저장
    await apiPatchMe(payload);
    // 2) 재조회로 화면 확정(새로고침해도 유지되는지 확인 용이)
    await loadMe();
    // 3) 완료 알림
    showUserUpdateDone.value = true;
  } catch (e) {
    console.error(e);
    openUserValidationError(e?.message || "정보 수정 실패");
  }
};

/* =========================
   직원 API (BE 기준)  ✅ 그대로 유지
========================= */
const apiGetEmployees = async () => {
  const { res, json, text } = await fetchTextThenJson("/api/employees");

  if (!res.ok) {
    throw new Error(text || `failed to fetch employees (${res.status})`);
  }

  if (!json?.ok) {
    return [];
  }
  return json.data?.items || [];
};

const apiPatchEmployee = async (id, payload) => {
  const { res, json, text } = await fetchTextThenJson(`/api/employees/${id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    throw new Error(text || `failed to patch employee (${res.status})`);
  }
  if (!json?.ok) throw new Error(json?.detail || "failed to patch employee");
  return json.data?.item;
};

const apiPostEmployee = async (payload) => {
  const { res, json, text } = await fetchTextThenJson("/api/employees", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!res.ok) {
    throw new Error(text || `failed to create employee (${res.status})`);
  }
  if (!json?.ok) throw new Error(json?.detail || "failed to create employee");
  return json.data?.item;
};

const apiDeleteEmployee = async (id) => {
  const { res, json, text } = await fetchTextThenJson(`/api/employees/${id}`, {
    method: "DELETE",
  });

  if (res.status === 204) return true;

  if (!res.ok) {
    throw new Error(text || `failed to delete employee (${res.status})`);
  }
  if (json && json.ok === true) return true;
  if (res.ok && !json) return true;

  throw new Error(json?.detail || "failed to delete employee");
};

/* ================= 직원(서버 연동) ================= */
const employees = reactive([]);

const hydrateEmployees = (items) => {
  employees.splice(
    0,
    employees.length,
    ...items.map((e) => ({
      id: e.employee_id,
      name: e.name,
      department: e.department ?? "",
      position: e.position ?? "",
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
  // ✅ 사용자 정보 먼저 로드(새로고침 원복 문제 해결 핵심)
  loadMe().catch((e) => console.error(e));

  // 직원 목록은 기존 그대로
  reloadEmployees().catch((e) => console.error(e));
});

/* ================= 직원 관리(모달/알림) ================= */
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

const handleAddEmployee = async (emp) => {
  try {
    const name = (emp?.name || "").trim();
    const phoneDigits = toDigits(emp?.phone || emp?.phone_number || "");
    const department = (emp?.department ?? "").toString().trim();
    const position = (emp?.position ?? "").toString().trim();

    if (!name) throw new Error("이름이 비었습니다.");
    if (!phoneDigits) throw new Error("연락처가 비었습니다.");

    const payload = {
      name,
      phone_number: phoneDigits,
      sms_enabled: true,
      department: department || null,
      position: position || null,
    };

    await apiPostEmployee(payload);

    await reloadEmployees();
    closeAddEmployee();
    showAddDone.value = true;
  } catch (e) {
    console.error(e);
    alert(e?.message || "직원 추가 실패");
  }
};

const confirmDelete = () => {
  if (!employees.some((e) => e.checked)) {
    showSelectError.value = true;
    return;
  }
  showDeleteConfirm.value = true;
};

const pendingDeleteIds = ref([]);

const confirmDeleteFromSearch = (ids) => {
  if (!Array.isArray(ids) || ids.length === 0) {
    showSelectError.value = true;
    return;
  }
  pendingDeleteIds.value = ids;
  showDeleteConfirm.value = true;
};

const deleteEmployeesConfirmed = async () => {
  if (pendingDeleteIds.value.length > 0) {
    await deleteEmployeesByIds(pendingDeleteIds.value);
    pendingDeleteIds.value = [];
    return;
  }
  await deleteCheckedEmployees();
};

const deleteEmployeesByIds = async (ids) => {
  try {
    for (const id of ids) {
      await apiDeleteEmployee(id);
    }
    await reloadEmployees();
    showDeleteConfirm.value = false;
    showDeleteDone.value = true;
    showSearchEmployee.value = false;
  } catch (e) {
    console.error(e);
    alert(e?.message || "직원 삭제 실패");
  }
};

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

const openEditEmployee = (emp) => {
  Object.assign(selectedEmployee, emp);
  showSearchEmployee.value = false;
  showEditEmployee.value = true;
};

const applyUpdate = async (updated) => {
  try {
    const id = updated?.id;
    const name = (updated?.name || "").trim();
    const phoneDigits = toDigits(updated?.phone);
    const department = (updated?.department ?? "").toString().trim();
    const position = (updated?.position ?? "").toString().trim();

    if (!id) throw new Error("id가 없습니다.");
    if (!name) throw new Error("이름이 비었습니다.");
    if (!phoneDigits) throw new Error("연락처가 비었습니다.");

    const payload = {
      name,
      phone_number: phoneDigits,
      sms_enabled: !!updated.enabled,
      department: department || null,
      position: position || null,
    };

    const item = await apiPatchEmployee(id, payload);

    const target = employees.find((e) => e.id === id);
    if (target) {
      target.name = item.name;
      target.phone = fmtPhone(item.phone_number);
      target.enabled = !!item.sms_enabled;
      target.department = item.department ?? "";
      target.position = item.position ?? "";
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
  overflow: hidden;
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
  white-space: nowrap;
}
.info-layout {
  padding: 16px 28px;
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
  padding: 0px 30px;
}

.info-btn-save {
  background: #2563eb;
  color: #fff;
  padding: 0px 30px;
}

.info-btn-delete1 {
  background: #ef4444;
  color: #fff;
  padding: 0px 30px;
}
.info-btn-cancel {
  background: #ef4444;
  color: #fff;
  padding: 0px 30px;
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
  background: #2563eb;
  color: #fff;
}

.table-top-btn-delete {
  background: #ef4444;
  color: #fff;
  padding: 0px 30px;
}
.table-top-btn-search {
  background: #6b7280;
  color: #fff;
  padding: 0px 30px;
}

/* ================= TABLE ================= */
.table-wrap {
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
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

.switch.disabled {
  pointer-events: none;
  opacity: 0.5;
}
</style>
