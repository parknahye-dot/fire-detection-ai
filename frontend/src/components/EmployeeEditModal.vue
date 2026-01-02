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

const emit = defineEmits(["save", "close"]);

// ✅ 전화번호는 FE에서 포맷, BE로는 digits-only로 보냄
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
    form.enabled = typeof emp.sms_enabled !== "undefined" ? !!emp.sms_enabled : !!emp.enabled;

    originalPhone.value = form.phone;

    isPhoneChecked.value = true;
    phoneCheckedByEnter.value = false;
    errors.phone = "";
    error.value = "";
  },
  { immediate: true }
);

const onPhoneInput = (e) => {
  form.phone = formatPhoneNumber(e.target.value);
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

  // ✅ 기존 중복확인 UI는 유지하되, 실데이터 기준은 BE(409)로 판단
  isPhoneChecked.value = true;
  phoneCheckedByEnter.value = true;
  errors.phone = "";
};

const handleSave = async () => {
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

  try {
    const res = await fetch(`/api/employees/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: form.name,
        phone_number: digitsOnly(form.phone), // ✅ digits-only
        sms_enabled: !!form.enabled,          // ✅ DB필드에 맞춤
      }),
    });

    const json = await res.json();

    if (!res.ok) {
      const detail = json?.detail;
      if (res.status === 409) {
        errors.phone = "이미 등록된 연락처입니다.";
        return;
      }
      error.value =
        typeof detail === "string"
          ? detail
          : (detail?.message || "저장 실패");
      return;
    }

    const item = json?.data?.item;
    // ✅ 부모(ProfileView)의 applyUpdate가 바로 반영 가능하게 형태 맞춤
    emit("save", {
      id: item?.employee_id ?? id,
      name: item?.name ?? form.name,
      phone: formatPhoneNumber(item?.phone_number ?? form.phone), // 화면은 하이픈 포맷
      enabled: !!(item?.sms_enabled ?? form.enabled),
      department: form.department || "",
      position: form.position || "",
      checked: false,
    });
  } catch (e) {
    error.value = String(e);
  }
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