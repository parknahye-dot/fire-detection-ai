<template>
  <div class="join-wrapper">
    <div class="join-card">
      <h1 class="title">회원가입</h1>

      <form @submit.prevent="handleJoin">
        <!-- 아이디 -->
        <div class="form-row">
          <label>아이디</label>
          <div class="id-check-wrap error-wrap">
            <input
              type="text"
              v-model="userId"
              @input="onIdInput"
              :readonly="isIdChecked"
              :class="{ success: isIdChecked, error: isIdError }"
            />
            <button
              type="button"
              class="id-check-btn"
              @click="checkDuplicateId"
              :disabled="!isIdValid"
            >
              중복확인
            </button>
            <span v-if="isIdError" class="field-error">
              영문 소문자와 숫자 4~20자로 입력해주세요.
            </span>
          </div>
        </div>

        <!-- 비밀번호 -->
        <div class="form-row">
          <label>비밀번호</label>
          <div class="password-wrap error-wrap">
            <input
              :type="showPassword ? 'text' : 'password'"
              v-model="password"
              :class="{ error: isPasswordError }"
            />
            <!-- 👁 눈 아이콘 -->
            <span class="eye-btn" @click="togglePassword">
              👁
            </span>

            <span v-if="isPasswordError" class="field-error">
              영문, 숫자, 특수문자를 포함해 8~20자로 입력해주세요.
            </span>
          </div>
        </div>

        <!-- 비밀번호 확인 -->
        <div class="form-row">
          <label>비밀번호 확인</label>
          <div class="error-wrap">
            <input
              type="password"
              v-model="confirmPassword"
              :class="{
                error: isConfirmError,
                success: isConfirmSuccess
              }"
            />
            <span v-if="isConfirmError" class="field-error">
              비밀번호가 일치하지 않습니다.
            </span>
          </div>
        </div>

        <!-- 전화번호 -->
        <div class="form-row">
          <label>연락처</label>
          <div class="id-check-wrap error-wrap">
            <input
              type="tel"
              v-model="phoneNumber"
              placeholder="010-1234-5678"
              @input="onPhoneInput"
              :readonly="isPhoneChecked"
              :class="{ success: isPhoneChecked, error: isPhoneError }"
            />
            <button
              type="button"
              class="id-check-btn"
              @click="checkDuplicatePhone"
              :disabled="!isPhoneValid"
            >
              중복확인
            </button>
          </div>
        </div>

        <!-- 회사명 -->
        <div class="form-row">
          <label>회사명</label>
          <input type="text" v-model="company" />
        </div>

        <!-- 부서명 -->
        <div class="form-row">
          <label>부서명</label>
          <input type="text" v-model="department" />
        </div>

        <!-- 버튼 -->
        <div class="button-row">
          <button type="button" class="btn cancel" @click="cancelJoin">
            취소
          </button>
          <button
            type="submit"
            class="btn submit"
            :disabled="!canSubmit"
          >
            가입
          </button>
        </div>
      </form>
    </div>

    <AlertModal
      v-if="isModalOpen"
      :title="modalTitle"
      :message="modalMessage"
      @close="handleModalClose"
    />
  </div>
</template>

<script setup>
import { ref, computed } from "vue";

/* 상태값 */
const userId = ref("");
const phoneNumber = ref("");
const password = ref("");
const confirmPassword = ref("");
const company = ref("");
const department = ref("");

const isIdChecked = ref(false);
const isPhoneChecked = ref(false);

const isIdError = ref(false);
const isPhoneError = ref(false);

const showPassword = ref(false);
let passwordTimer = null;

const isModalOpen = ref(false);
const modalTitle = ref("");
const modalMessage = ref("");

/* 정규식 */
const idRegex = /^[a-z0-9]{4,20}$/;
const phoneRegex = /^010-\d{4}-\d{4}$/;
const passwordRegex =
  /^(?=.*[a-zA-Z])(?=.*\d)(?=.*[!@#$%^&*()_+\-={}[\]:;"'<>,.?/~`]).{8,20}$/;

/* 유효성 */
const isIdValid = computed(() => idRegex.test(userId.value));
const isPhoneValid = computed(() => phoneRegex.test(phoneNumber.value));
const isPasswordValid = computed(() =>
  passwordRegex.test(password.value)
);

const isPasswordError = computed(
  () => password.value.length > 0 && !isPasswordValid.value
);

const isConfirmError = computed(
  () =>
    confirmPassword.value.length > 0 &&
    confirmPassword.value !== password.value
);

const isConfirmSuccess = computed(
  () =>
    confirmPassword.value.length > 0 &&
    confirmPassword.value === password.value
);

/* 비밀번호 보기 (4초) */
const togglePassword = () => {
  showPassword.value = true;
  clearTimeout(passwordTimer);
  passwordTimer = setTimeout(() => {
    showPassword.value = false;
  }, 4000);
};

/* 입력 처리 */
const onIdInput = () => {
  let v = userId.value.toLowerCase().replace(/[^a-z0-9]/g, "");
  if (v.length > 20) v = v.slice(0, 20);
  userId.value = v;
  isIdChecked.value = false;
  isIdError.value = v.length > 0 && !isIdValid.value;
};

const onPhoneInput = () => {
  let num = phoneNumber.value.replace(/[^0-9]/g, "");
  if (num.length <= 3) phoneNumber.value = num;
  else if (num.length <= 7)
    phoneNumber.value = `${num.slice(0, 3)}-${num.slice(3)}`;
  else
    phoneNumber.value = `${num.slice(0, 3)}-${num.slice(3, 7)}-${num.slice(7, 11)}`;

  isPhoneChecked.value = false;
  isPhoneError.value =
    phoneNumber.value.length > 0 && !isPhoneValid.value;
};

/* 중복확인 */
const checkDuplicateId = () => {
  if (!isIdValid.value) {
    isIdError.value = true;
    return;
  }
  isIdChecked.value = true;
  modalTitle.value = "아이디 확인";
  modalMessage.value = "사용 가능한 아이디입니다.";
  isModalOpen.value = true;
};

const checkDuplicatePhone = () => {
  if (!isPhoneValid.value) {
    isPhoneError.value = true;
    return;
  }
  isPhoneChecked.value = true;
  modalTitle.value = "전화번호 확인";
  modalMessage.value = "사용 가능한 전화번호입니다.";
  isModalOpen.value = true;
};

const canSubmit = computed(
  () =>
    isIdChecked.value &&
    isPhoneChecked.value &&
    !isPasswordError.value &&
    !isConfirmError.value
);

const handleJoin = () => {
  modalTitle.value = "회원가입";
  modalMessage.value = "회원가입 처리 로직 연결 예정";
  isModalOpen.value = true;
};

const cancelJoin = () => {};
const handleModalClose = () => {
  isModalOpen.value = false;
};
</script>

<style scoped>
/* (CSS는 네가 준 그대로 — 변경 없음) */
.join-wrapper {
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background: #f5f5f5;
  padding: 2rem;
}

.join-card {
  width: 100%;
  max-width: 460px;
  padding: 40px 48px;
  background: #ffffff;
  border-radius: 6px;
  border: none;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
}

.title {
  margin-bottom: 32px;
  text-align: center;
  font-size: 26px;
  font-weight: 500;
  color: #111;
}

.form-row {
  display: grid;
  grid-template-columns: 90px 1fr;
  align-items: center;
  column-gap: 16px;
  margin-bottom: 18px;
}

.form-row label {
  text-align: left;
  font-size: 14px;
  color: #555;
}

.form-row input {
  width: 100%;
  height: 34px;
  padding: 0 10px;
  border: 1px solid #999;
  border-radius: 6px;
  font-size: 14px;
}

.form-row input:focus {
  outline: none;
  border-color: #4e4e4e;
  border-width: 2px;
}

.id-check-wrap {
  position: relative;
}

.id-check-wrap input {
  padding-right: 90px;
}

.id-check-btn {
  position: absolute;
  right: 6px;
  top: 50%;
  transform: translateY(-50%);
  height: 24px;
  padding: 0 10px;
  font-size: 12px;
  border-radius: 6px;
  border: 1px solid #999;
  background: #f5f5f5;
  cursor: pointer;
}

.id-check-btn:hover {
  background: #e5e5e5;
}

.button-row {
  display: flex;
  justify-content: center;
  gap: 20px;
  margin-top: 32px;
}

.btn {
  width: 120px;
  height: 36px;
  border-radius: 8px;
  border: 1px solid #999;
  background: #f9f9f9;
  font-size: 14px;
  cursor: pointer;
}

.btn:hover {
  background: #e5e5e5;
}

.btn.submit {
  font-weight: 500;
  background: #efefef;
}

.btn.submit:hover {
  background: #e5e5e5;
}

@media (max-width: 600px) {
  .form-row {
    grid-template-columns: 1fr;
    row-gap: 6px;
  }

  .form-row label {
    text-align: left;
  }
}


.form-row input.success {
  border: 2px solid #22c55e; /* 성공: 초록 테두리 */
}

.form-row input.error {
  border: 2px solid #ef4444; /* 실패: 빨간 테두리 */
}

.form-row input.success {
  border: 2px solid #22c55e;
}

.form-row input.error {
  border: 2px solid #ef4444;
}

/* 🔑 에러 표시용 */
.error-wrap {
  position: relative;
}

.field-error {
  position: absolute;
  left: 0;
  bottom: -14px;
  font-size: 12px;
  line-height: 12px;
  color: #ef4444;
  white-space: nowrap;
}
.form-row input.success {
  border: 2px solid #22c55e;
}

.form-row input.error {
  border: 2px solid #ef4444;
}

.error-wrap {
  position: relative;
}

.field-error {
  position: absolute;
  left: 0;
  bottom: -14px;
  font-size: 12px;
  line-height: 12px;
  color: #ef4444;
  white-space: nowrap;
}

.form-row input.success {
  border: 2px solid #22c55e;
}

.form-row input.error {
  border: 2px solid #ef4444;
}

.error-wrap {
  position: relative;
}

.field-error {
  position: absolute;
  left: 0;
  bottom: -14px;
  font-size: 12px;
  line-height: 12px;
  color: #ef4444;
  white-space: nowrap;
}

/* 👁 아이콘 */
.password-wrap {
  position: relative;
}

.password-wrap input {
  padding-right: 36px;
}

.eye-btn {
  position: absolute;
  right: 10px;
  top: 50%;
  transform: translateY(-50%);
  cursor: pointer;
  font-size: 16px;
  opacity: 0.6;
}

.eye-btn:hover {
  opacity: 1;
}
</style>
