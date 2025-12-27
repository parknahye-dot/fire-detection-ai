<template>
  <div class="modal-backdrop" @click.self="close">
    <div class="modal-box">
      <h3 class="title">직원 추가</h3>

      <div class="modal-form">
        <div class="form-row" :class="{ error: errors.name }" :data-error="errors.name">
          <label>직원명</label>
          <input v-model="employee.name" />
        </div>

        <div class="form-row" :class="{ error: errors.department }" :data-error="errors.department">
          <label>부서</label>
          <input v-model="employee.department" />
        </div>

        <div class="form-row" :class="{ error: errors.position }" :data-error="errors.position">
          <label>직급</label>
          <input v-model="employee.position" />
        </div>

        <!-- 🔥 연락처 + 중복확인 -->
        <div class="form-row" :class="{ error: errors.phone }" :data-error="errors.phone">
          <label>연락처</label>

          <div class="id-check-wrap">
            <div class="input-wrap">
              <input
                type="tel"
                v-model="employee.phone"
                placeholder="010-1234-5678"
                @input="onPhoneInput"
                :readonly="isPhoneChecked"
                :class="{ success: isPhoneChecked, error: errors.phone }"
              />
              <span v-if="isPhoneChecked" class="check-icon">✔</span>
            </div>

            <button
              type="button"
              class="id-check-btn"
              @click="checkDuplicatePhone"
              :disabled="!isPhoneValid || isPhoneChecked"
            >
              중복확인
            </button>
          </div>
        </div>
      </div>

      <!-- 버튼 -->
      <div class="modal-actions">
        <button class="btn-cancel" @click="close">취소</button>
        <button class="btn-primary" @click="submit">추가</button>
      </div>
    </div>
  </div>
</template>


<script setup>
import { reactive, ref, computed, onMounted, onBeforeUnmount } from "vue";

const emit = defineEmits(["close", "submit"]);

const phoneRegex = /^01[0-9]-\d{3,4}-\d{4}$/;

/* 🔥 이미 등록된 직원 연락처 (임시) */
const existingPhones = [
  "010-1111-2222",
  "010-3333-4444",
];

const employee = reactive({
  name: "",
  department: "",
  position: "",
  phone: "",
});

const errors = reactive({
  name: "",
  department: "",
  position: "",
  phone: "",
});

const isPhoneChecked = ref(false);

const isPhoneValid = computed(() => phoneRegex.test(employee.phone));

/* 전화번호 포맷 */
const formatPhoneNumber = (v) => {
  const n = v.replace(/\D/g, "").slice(0, 11);
  if (n.length <= 3) return n;
  if (n.length <= 6) return `${n.slice(0,3)}-${n.slice(3)}`;
  if (n.length <= 10) return `${n.slice(0,3)}-${n.slice(3,6)}-${n.slice(6)}`;
  return `${n.slice(0,3)}-${n.slice(3,7)}-${n.slice(7)}`;
};

const onPhoneInput = (e) => {
  employee.phone = formatPhoneNumber(e.target.value);
  isPhoneChecked.value = false;
  errors.phone = "";
};

/* 🔥 중복확인 */
const checkDuplicatePhone = () => {
  if (!isPhoneValid.value) return;

  if (existingPhones.includes(employee.phone)) {
    errors.phone = "이미 등록된 연락처입니다.";
    isPhoneChecked.value = false;
    return;
  }

  // 성공
  isPhoneChecked.value = true;
  errors.phone = "";
};

const submit = () => {
  errors.name = employee.name ? "" : "직원명을 입력하세요.";
  errors.department = employee.department ? "" : "부서를 입력하세요.";
  errors.position = employee.position ? "" : "직급을 입력하세요.";
  errors.phone = !employee.phone
    ? "연락처를 입력하세요."
    : !isPhoneValid.value
      ? "전화번호 형식이 올바르지 않습니다."
      : !isPhoneChecked.value
        ? "연락처 중복확인을 해주세요."
        : "";

  if (Object.values(errors).some(v => v)) return;

  emit("submit", { ...employee });
};

const close = () => emit("close");

/* ESC / ENTER */
const handleKey = (e) => {
  if (e.key === "Escape") close();
  if (e.key === "Enter") submit();
};

onMounted(() => window.addEventListener("keydown", handleKey));
onBeforeUnmount(() => window.removeEventListener("keydown", handleKey));

</script>

<style scoped>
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
  width: 340px;
  min-height: 520px;
  background: #fff;
  border-radius: 16px;
  padding: 28px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
}

.title {
  margin: 0 0 20px;
  font-size: 18px;
  font-weight: 700;
}

.modal-form {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.form-row {
  position: relative;
  padding-bottom: 20px;
}

.form-row.error::after {
  content: attr(data-error);
  position: absolute;
  left: 0;
  bottom: 0;
  font-size: 12px;
  color: #ef4444;
}

.form-row label {
  display: block;
  margin-bottom: 4px;
  font-size: 14px;
  color: #555;
}

/* 🔥 input 기본 */
.form-row input {
  width: 100%;
  height: 40px;
  padding: 0 14px;
  font-size: 14px;
  border: 1px solid #dcdcdc;
  border-radius: 6px;
}

.form-row input.success {
  border-color: #22c55e;
}

.form-row input.error {
  border-color: #ef4444;
}

.form-row input:focus {
  outline: none;
  border-color: #111;
  box-shadow: 0 0 0 1px rgba(17, 17, 17, 0.15);
}

/* 🔥 중복확인 래퍼 */
.id-check-wrap {
  display: flex;
  gap: 8px;
}
.input-wrap {
  position: relative;
  flex: 1;
}


.input-wrap input {
  width: 100%;
}

.check-icon {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: #22c55e;
  font-size: 14px;
  font-weight: 700;
}

input.success {
  border-color: #22c55e;
}

input.error {
  border-color: #ef4444;
}
.id-check-btn {
  width: 90px;
  height: 40px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 600;
  border: 1px solid #dcdcdc;
  background: #f9fafb;
  cursor: pointer;
}

.id-check-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

/* 🔥 버튼 영역 */
.modal-actions {
  display: flex;
  justify-content: center;
  gap: 12px;
  margin-top: 20px;
}

.modal-actions button {
  min-width: 140px;
  height: 48px;
  border-radius: 12px;
  font-size: 15px;
  font-weight: 600;
  border: none;
  cursor: pointer;
}

.btn-cancel {
  background: #e5e7eb;
  color: #111;
}

.btn-cancel:hover {
  background: #d1d5db;
}

.btn-primary {
  background: #555;
  color: #fff;
}

.btn-primary:hover {
  background: #444;
}
</style>
