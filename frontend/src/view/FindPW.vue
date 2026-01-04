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
          :disabled="isSubmitting"
        />
      </div>

      <!-- 회사명 -->
      <div class="form-row">
        <label>회사명</label>
        <input
          type="text"
          v-model="company"
          placeholder="회사명을 입력하세요"
          :disabled="isSubmitting"
          @keydown.enter.prevent="verifyUser"
        />
      </div>

      <!-- 확인 버튼 -->
      <button
        class="find-btn"
        :disabled="!isValid || isSubmitting"
        @click="verifyUser"
      >
        {{ isSubmitting ? '확인 중...' : '확인' }}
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

/* 상태 */
const errorMessage = ref('')
const isSubmitting = ref(false)

/* ✅ 유효성 검사 (아이디 + 회사명) */
const isValid = computed(() => {
  return userId.value.trim() !== '' && company.value.trim() !== ''
})

/* ✅ 서버 응답을 안전하게 파싱 */
async function safeJson(res) {
  try {
    return await res.json()
  } catch (e) {
    return null
  }
}

/*
  ✅ 핵심 변경:
  - 기존: 입력만 하면 /resetpw 이동
  - 변경: POST /api/users/verify 로 "아이디+회사명" 서버 검증 성공 시에만 이동
  - 실패 시: errorMessage 표시 + 이동 금지
*/
const verifyUser = async () => {
  if (isSubmitting.value) return
  errorMessage.value = ''

  const uid = userId.value.trim()
  const comp = company.value.trim()

  if (!uid || !comp) {
    errorMessage.value = '아이디와 회사명을 입력해주세요.'
    return
  }

  isSubmitting.value = true
  try {
    const res = await fetch(`/api/users/verify?_ts=${Date.now()}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      // ✅ BE(users_auth.py) 기준: payload.userId, payload.company_name
      body: JSON.stringify({ userId: uid, company_name: comp }),
    })

    const json = await safeJson(res)

    // ✅ 성공 조건: HTTP 200 + { ok: true }
    if (res.ok && json?.ok === true) {
      // resetpw 쪽에서 userId가 필요하면 유지 (기존 동작 유지)
      // (query 대신 sessionStorage도 가능하지만 지금은 기존 방식 유지)
      router.push({
        path: '/resetpw',
        query: { userId: uid },
      })
      return
    }

    // ❌ 실패: 이동 금지
    errorMessage.value =
      json?.error?.message ||
      json?.message ||
      '아이디 또는 회사명이 일치하지 않습니다.'
  } catch (e) {
    errorMessage.value = '서버 통신에 실패했습니다. 잠시 후 다시 시도해주세요.'
  } finally {
    isSubmitting.value = false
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
