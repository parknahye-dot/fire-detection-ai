<template>
  <div class="find-id-page">
    <div class="find-id-card">
      <h1 class="title">비밀번호 찾기</h1>

      <!-- 아이디 -->
      <div class="form-row">
        <label>아이디</label>
        <input
          type="text"
          v-model="userId"
          placeholder="아이디를 입력하세요"
        />
      </div>

      <!-- 회사명 -->
      <div class="form-row">
        <label>회사명</label>
        <input
          type="text"
          v-model="company"
          placeholder="회사명을 입력하세요"
        />
      </div>

      <!-- 확인 버튼 -->
      <button
        class="find-btn"
        :disabled="!isValid"
        @click="verifyUser"
      >
        확인
      </button>

      <!-- 에러 메시지 -->
      <p v-if="errorMessage" class="result error">
        {{ errorMessage }}
      </p>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()

/* 입력값 */
const userId = ref('')
const company = ref('')

/* 에러 */
const errorMessage = ref('')

/* ✅ 유효성 검사 (아이디 + 회사명) */
const isValid = computed(() => {
  return (
    userId.value.trim() !== '' &&
    company.value.trim() !== ''
  )
})

/* 🔧 사용자 확인 (더미 → 나중에 API 연동) */
const verifyUser = () => {
  errorMessage.value = ''

  // ✅ 나중에 API로 교체
  if (
    userId.value === 'admin' &&
    company.value === 'test'
  ) {
    // 비밀번호 재설정 페이지로 이동
    router.push({
      path: '/resetpw',
      query: {
        userId: userId.value
      }
    })
  } else {
    errorMessage.value = '입력한 정보와 일치하는 회원이 없습니다.'
  }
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
</style>
