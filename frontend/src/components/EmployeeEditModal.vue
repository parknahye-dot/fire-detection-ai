<template>
  <div class="modal-backdrop" @click.self="handleClose">
    <div class="modal-box" @click.stop>
      <h3 class="title">직원 정보 수정</h3>

      <div class="form">
        <div class="form-row">
          <label>이름</label>
          <input v-model="form.name" />
        </div>

        <div class="form-row">
          <label>부서</label>
          <input v-model="form.department" />
        </div>

        <div class="form-row">
          <label>직급</label>
          <input v-model="form.position" />
        </div>

        <!-- 🔥 연락처 -->
        <div class="form-row phone-row">
          <label>연락처</label>

          <div class="id-check-wrap">
            <div class="input-wrap">
              <input
                type="tel"
                v-model="form.phone"
                placeholder="010-1234-5678"
                @input="onPhoneInput"
                @keydown.enter.prevent="onPhoneEnter"
                :class="{ success: isPhoneChecked }"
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

          <!-- ✅ 에러 공간 고정 -->
          <p class="phone-error">
            {{ errors.phone }}
          </p>
        </div>
      </div>

      <p v-if="error" class="error">
        {{ error }}
      </p>

      <div class="actions">
        <button class="btn-cancel" @click="handleClose">취소</button>
        <button class="btn-save" @click="handleSave">저장</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { reactive, ref, watch, computed, onMounted, onBeforeUnmount } from "vue";

const props = defineProps({
  employee: {
    type: Object,
    required: true,
  },
});

const emit = defineEmits(["save", "close"]);

/* 🔥 임시 중복 데이터 */
const existingPhones = ["010-1111-2222", "010-3333-4444"];
const phoneRegex = /^01[0-9]-\d{3,4}-\d{4}$/;

const form = reactive({
  id: null,
  name: "",
  department: "",
  position: "",
  phone: "",
});

const error = ref("");
const errors = reactive({ phone: "" });
const isPhoneChecked = ref(false);
const originalPhone = ref("");
const phoneCheckedByEnter = ref(false); // 🔥 핵심 상태

/* ================= 초기 동기화 ================= */
watch(
  () => props.employee,
  (emp) => {
    if (!emp) return;

    Object.assign(form, emp);
    originalPhone.value = emp.phone || "";

    isPhoneChecked.value = true;          // 기존 번호는 통과
    phoneCheckedByEnter.value = false;   // 엔터 흐름 초기화
    errors.phone = "";
    error.value = "";
  },
  { immediate: true }
);

/* ================= 전화번호 ================= */
const isPhoneValid = computed(() => phoneRegex.test(form.phone));

const formatPhoneNumber = (v) => {
  const n = v.replace(/\D/g, "").slice(0, 11);
  if (n.length <= 3) return n;
  if (n.length <= 6) return `${n.slice(0, 3)}-${n.slice(3)}`;
  if (n.length <= 10)
    return `${n.slice(0, 3)}-${n.slice(3, 6)}-${n.slice(6)}`;
  return `${n.slice(0, 3)}-${n.slice(3, 7)}-${n.slice(7)}`;
};

const onPhoneInput = (e) => {
  form.phone = formatPhoneNumber(e.target.value);

  // 번호 바뀌면 다시 확인 필요
  isPhoneChecked.value = form.phone === originalPhone.value;
  phoneCheckedByEnter.value = false;
  errors.phone = "";
};

/* ================= 연락처 input에서 Enter ================= */
const onPhoneEnter = () => {
  // ✅ 이미 한번 통과했으면 → 저장
  if (phoneCheckedByEnter.value) {
    handleSave();
    return;
  }

  if (!form.phone) {
    errors.phone = "연락처를 입력하세요.";
    return;
  }

  if (!isPhoneValid.value) {
    errors.phone = "전화번호 형식이 올바르지 않습니다.";
    return;
  }

  checkDuplicatePhone();
};

/* ================= 중복확인 ================= */
const checkDuplicatePhone = () => {
  if (
    form.phone !== originalPhone.value &&
    existingPhones.includes(form.phone)
  ) {
    errors.phone = "이미 등록된 연락처입니다.";
    isPhoneChecked.value = false;
    phoneCheckedByEnter.value = false;
    return;
  }

  // ✅ 성공
  isPhoneChecked.value = true;
  phoneCheckedByEnter.value = true;
  errors.phone = "";
};

/* ================= 저장 ================= */
const handleSave = () => {
  if (!form.name.trim()) {
    error.value = "이름을 입력하세요.";
    return;
  }

  if (!isPhoneChecked.value) {
    errors.phone = "연락처 중복확인을 해주세요.";
    return;
  }

  emit("save", { ...form });
};

const handleClose = () => emit("close");

/* ================= 전역 Enter / Esc ================= */
const handleKeydown = (e) => {
  if (e.key === "Escape") {
    handleClose();
    return;
  }

  // 🔥 연락처 input이면 여기서 저장 금지
  if (e.key === "Enter" && e.target?.type === "tel") return;

  if (e.key === "Enter") {
    e.preventDefault();
    handleSave();
  }
};

onMounted(() => window.addEventListener("keydown", handleKeydown));
onBeforeUnmount(() =>
  window.removeEventListener("keydown", handleKeydown)
);
</script>


<style scoped>
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 1100;
}

.modal-box {
  width: 420px;
  background: #ffffff;
  border-radius: 12px;
  padding: 24px;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
}

.title {
  margin: 0 0 16px;
  font-size: 18px;
  font-weight: 700;
}

.form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.form-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-row label {
  font-size: 13px;
  color: #374151;
}

.form-row input {
  height: 36px;
  padding: 0 10px;
  border: 1px solid #d1d5db;
  border-radius: 6px;
}

.error {
  margin-top: 10px;
  font-size: 13px;
  color: #ef4444;
  text-align: right;
}

.actions {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.btn-save {
  background: #2563eb;
  color: #fff;
  padding: 0 28px;
  height: 34px;
  border-radius: 6px;
  border: none;
}

.btn-cancel {
  background: #9ca3af;
  color: #fff;
  padding: 0 28px;
  height: 34px;
  border-radius: 6px;
  border: none;
}

.id-check-wrap {
  display: flex;
  gap: 8px;
  align-items: center;
}

.input-wrap {
  position: relative;
  flex: 1;
}

.input-wrap input {
  width: 100%;
  box-sizing: border-box;
  padding-right: 36px;
}

.input-wrap input.success {
  border-color: #22c55e;
}

.check-icon {
  position: absolute;
  right: 12px;
  top: 50%;
  transform: translateY(-50%);
  color: #22c55e;
  font-size: 16px;
  font-weight: 700;
  pointer-events: none;
}

.id-check-btn {
  height: 36px;
  padding: 0 14px;
  background: #2563eb;
  color: #fff;
  border-radius: 6px;
  border: none;
}

.id-check-btn:disabled {
  opacity: 0.4;
}
.phone-error {
  min-height: 14px;          /* ⭐ 레이아웃 고정 */
  margin-top: 4px;
  font-size: 12px;
  color: #ef4444;
}
</style>
