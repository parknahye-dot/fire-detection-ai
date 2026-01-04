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

            <!--
              ✅ 주의(정책 일치)
              - Backend가 단일 기준으로 "중복/유효성"을 최종 판단합니다.
              - 이 버튼은 서버에 중복확인 API가 없는 상태에서 "확정"을 만들지 않도록,
                UX만 유지하고 실제 중복 여부는 저장(PATCH) 결과로만 판단합니다.
            -->
            <button
              type="button"
              class="id-check-btn"
              @click="checkDuplicatePhone"
              :disabled="!isPhoneValid || isPhoneChecked"
            >
              중복확인
            </button>
          </div>

          <p class="phone-error">
            {{ errors.phone }}
          </p>
        </div>

        <!-- ✅ 발송 여부 (수정 가능) -->
        <div class="form-row switch-row">
          <label>경고 메세지 수신 여부</label>
          <label class="switch">
            <input type="checkbox" v-model="form.enabled" />
            <span class="slider"></span>
          </label>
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
import {
  reactive,
  ref,
  watch,
  computed,
  onMounted,
  onBeforeUnmount,
} from "vue";

const props = defineProps({
  employee: {
    type: Object,
    required: true,
  },
});

// ✅ 부모(ProfileView)가 API(PATCH)를 단일 책임으로 처리합니다.
// ✅ 이 모달은 "입력 UI + 검증 + emit(save)"만 수행합니다.
const emit = defineEmits(["save", "close"]);

// ✅ 전화번호는 FE에서 포맷, BE로는 부모가 digits-only로 보냄
const phoneRegex = /^01[0-9]-\d{3,4}-\d{4}$/;

const form = reactive({
  // ✅ id / employee_id 둘 다 흡수 가능하게
  id: null,
  employee_id: null,

  name: "",
  department: "",
  position: "",
  phone: "",
  enabled: false, // UI용 (sms_enabled 매핑)
});

const error = ref("");
const errors = reactive({ phone: "" });
const isPhoneChecked = ref(false);
const originalPhone = ref("");
const phoneCheckedByEnter = ref(false);

const isPhoneValid = computed(() => phoneRegex.test(form.phone));

const digitsOnly = (v) => String(v || "").replace(/\D/g, "");

const formatPhoneNumber = (v) => {
  const n = digitsOnly(v).slice(0, 11);
  if (n.length <= 3) return n;
  if (n.length <= 6) return `${n.slice(0, 3)}-${n.slice(3)}`;
  if (n.length <= 10) return `${n.slice(0, 3)}-${n.slice(3, 6)}-${n.slice(6)}`;
  return `${n.slice(0, 3)}-${n.slice(3, 7)}-${n.slice(7)}`;
};

watch(
  () => props.employee,
  (emp) => {
    if (!emp) return;

    // ✅ 어떤 키로 오든 안전하게 매핑
    form.id = emp.id ?? emp.employee_id ?? null;
    form.employee_id = emp.employee_id ?? emp.id ?? null;

    form.name = emp.name ?? "";
    form.department = emp.department ?? "";
    form.position = emp.position ?? "";

    // emp.phone(010-1234-5678) 또는 emp.phone_number(01012345678) 둘 다 처리
    const p = emp.phone ?? emp.phone_number ?? "";
    form.phone = formatPhoneNumber(p);

    // enabled / sms_enabled 둘 다 흡수
    form.enabled =
      typeof emp.sms_enabled !== "undefined" ? !!emp.sms_enabled : !!emp.enabled;

    originalPhone.value = form.phone;

    // 초기 상태는 기존값이므로 체크된 상태로 표시
    isPhoneChecked.value = true;
    phoneCheckedByEnter.value = false;
    errors.phone = "";
    error.value = "";
  },
  { immediate: true }
);

const onPhoneInput = (e) => {
  form.phone = formatPhoneNumber(e.target.value);
  // 기존 번호와 동일하면 "확인된 상태"로 표시
  isPhoneChecked.value = form.phone === originalPhone.value;
  phoneCheckedByEnter.value = false;
  errors.phone = "";
};

const onPhoneEnter = () => {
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

  // ✅ Enter는 UX 편의를 위한 표시만 처리합니다.
  // 실제 중복 여부는 부모가 PATCH 결과(예: 409)로 확정합니다.
  isPhoneChecked.value = true;
  phoneCheckedByEnter.value = true;
  errors.phone = "";
};

const checkDuplicatePhone = () => {
  // ✅ 서버 중복확인 API가 없는 상태에서 "확정"을 만들지 않기 위한 처리
  if (!form.phone) {
    errors.phone = "연락처를 입력하세요.";
    return;
  }
  if (!isPhoneValid.value) {
    errors.phone = "전화번호 형식이 올바르지 않습니다.";
    return;
  }

  // 단순 안내(확정 아님): 실제 중복 여부는 저장 시 BE에서 판단
  errors.phone = "중복 여부는 저장 시 확인됩니다.";
  isPhoneChecked.value = true;
};

const handleSave = () => {
  error.value = "";

  if (!form.name.trim()) {
    error.value = "이름을 입력하세요.";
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

  const id = form.id ?? form.employee_id;
  if (!id) {
    error.value = "직원 ID가 없습니다. (데이터 매핑 확인 필요)";
    return;
  }

  // ✅ 부모(ProfileView)가 PATCH 수행
  emit("save", {
    id,
    name: form.name,
    phone: form.phone,          // 하이픈 포함(부모가 digits-only로 변환)
    enabled: !!form.enabled,    // 부모가 sms_enabled로 매핑
    department: form.department || "",
    position: form.position || "",
  });
};

const handleClose = () => emit("close");

const handleKeydown = (e) => {
  if (e.key === "Escape") {
    handleClose();
    return;
  }
  if (e.key === "Enter" && e.target?.type === "tel") return;
  if (e.key === "Enter") {
    e.preventDefault();
    handleSave();
  }
};

onMounted(() => window.addEventListener("keydown", handleKeydown));
onBeforeUnmount(() => window.removeEventListener("keydown", handleKeydown));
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
  min-height: 14px;
  margin-top: 4px;
  font-size: 12px;
  color: #ef4444;
}

/* ✅ 여기부터 수정 */
.switch-row {
  display: flex;
  flex-direction: column; /* ← 위 라벨 / 아래 스위치 */
  align-items: flex-start; /* ← 왼쪽 정렬 */
  gap: 6px;
}

.switch {
  position: relative;
  width: 36px;
  height: 18px;
}
/* ✅ 여기까지 수정 */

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

.phone-row {
  margin-bottom: -16px; /* ⭐ 핵심 */
}
</style>
