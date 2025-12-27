<template>
  <div class="find-id-page">
    <div class="find-id-card">
      <h1 class="title">비밀번호 재설정</h1>

      <!-- 새 비밀번호 -->
      <div class="form-row">
        <label>새 비밀번호</label>
        <input
          type="password"
          v-model="password"
          placeholder="8~20자 / 영문, 숫자, 특수문자 포함"
          autocomplete="new-password"
        />
      </div>

      <!-- 비밀번호 확인 -->
      <div class="form-row">
        <label>비밀번호 확인</label>
        <input
          type="password"
          v-model="confirmPassword"
          placeholder="비밀번호를 다시 입력하세요"
        />
      </div>

      <!-- 확인 버튼 -->
      <button
        class="find-btn"
        :disabled="!isValid"
        @click="resetPassword"
      >
        확인
      </button>

      <!-- 에러 메시지 -->
      <p v-if="errorMessage" class="result error">
        {{ errorMessage }}
      </p>
    </div>

    <!-- 성공 모달 -->
    <div v-if="isSuccessModalOpen" class="modal-overlay">
      <div class="modal-box" @click.stop>
        <h2>비밀번호 변경 완료</h2>
        <p>비밀번호가 성공적으로 변경되었습니다.</p>
        <button class="modal-btn" @click="goToLogin">
          로그인 하러가기
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'

const router = useRouter()
const route = useRoute()

/* ID */
const userId = ref(route.query.userId || '')

/* 비밀번호 */
const password = ref('')
const confirmPassword = ref('')

/* 상태 */
const errorMessage = ref('')
const isSuccessModalOpen = ref(false)

/* 🔐 비밀번호 정규식
   - 8~20자
   - 영문 포함
   - 숫자 1개 이상
   - 특수문자 1개 이상
*/
const passwordRegex =
  /^(?=.*[a-zA-Z])(?=.*\d)(?=.*[!@#$%^&*()_+{}\[\]:;<>,.?~\-=/]).{8,20}$/

/* 유효성 검사 */
const isValid = computed(() => {
  return (
    passwordRegex.test(password.value) &&
    password.value === confirmPassword.value
  )
})

/* 비밀번호 재설정 */
const resetPassword = () => {
  errorMessage.value = ''

  if (!passwordRegex.test(password.value)) {
    errorMessage.value =
      '비밀번호는 8~20자이며 영문, 숫자, 특수문자를 각각 1개 이상 포함해야 합니다.'
    return
  }

  if (password.value !== confirmPassword.value) {
    errorMessage.value = '비밀번호가 일치하지 않습니다.'
    return
  }

  // ✅ API 연동 예정
  // POST /api/users/reset-password
  // { userId, password }

  isSuccessModalOpen.value = true
}

/* 로그인 이동 */
const goToLogin = () => {
  isSuccessModalOpen.value = false
  router.push('/')
}
</script>

<style scoped>
.find-id-page {
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background: #f0f0f0;
}

.find-id-card {
  width: 360px;
  background: #ffffff;
  padding: 32px;
  border-radius: 12px;
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.08);
}

.title {
  text-align: center;
  font-size: 22px;
  font-weight: 600;
  margin-bottom: 24px;
}

.form-row {
  display: flex;
  flex-direction: column;
  margin-bottom: 16px;
}

.form-row label {
  font-size: 13px;
  color: #555;
  margin-bottom: 6px;
}

.form-row input {
  height: 40px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid #ccc;
  font-size: 14px;
}

.form-row input:focus {
  outline: none;
  border-color: #4e4e4e;
}

.find-btn {
  width: 100%;
  height: 44px;
  margin-top: 12px;
  border-radius: 8px;
  border: none;
  background: #666;
  color: #fff;
  font-size: 15px;
  cursor: pointer;
}

.find-btn:disabled {
  background: #bbb;
  cursor: not-allowed;
}

.result {
  margin-top: 16px;
  font-size: 14px;
  text-align: center;
}

.result.error {
  color: #d32f2f;
}

/* 모달 */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.4);
  display: flex;
  justify-content: center;
  align-items: center;
}

.modal-box {
  width: 300px;
  background: #fff;
  border-radius: 12px;
  padding: 24px;
  text-align: center;
}

.modal-btn {
  width: 100%;
  height: 40px;
  border-radius: 8px;
  border: none;
  background: #666;
  color: #fff;
  cursor: pointer;
}
</style>
