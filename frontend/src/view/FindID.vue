<template>
  <div class="find-id-page">
    <div class="find-id-card">
      <h1 class="title">ID 찾기</h1>

      <!-- 회사명 -->
      <div class="form-row">
        <label>회사명</label>
        <input
          type="text"
          v-model="company"
          placeholder="회사명을 입력하세요"
        />
      </div>

      <!-- 찾기 버튼 -->
      <button
        class="find-btn"
        :disabled="!isValid"
        @click="findId"
      >
        ID 찾기
      </button>

      <!-- 에러 -->
      <p v-if="errorMessage" class="result error">
        {{ errorMessage }}
      </p>
    </div>

    <!-- ✅ 성공 모달 -->
    <div v-if="showModal" class="modal-overlay">
      <div class="modal-box" @click.stop>
        <h2>ID 찾기 완료</h2>
        <p>
          회원님의 아이디는<br />
          <strong>{{ foundId }}</strong>
        </p>

        <div class="modal-actions">
          <button class="modal-btn secondary" @click="goLogin">
            로그인
          </button>
          <button class="modal-btn primary" @click="goFindPw">
            비밀번호 찾기
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()

/* 입력값 */
const company = ref('')

/* 결과 */
const foundId = ref('')
const errorMessage = ref('')
const showModal = ref(false)

/* ✅ 회사명만 있으면 활성화 */
const isValid = computed(() => {
  return company.value.trim() !== ''
})

/* 🔧 더미 DB (API 연동 전) */
const dummyCompanyDB = [
  { company: 'test', userId: 'admin' },
  { company: '핑핑컴퍼니', userId: 'pingping' },
  { company: '헬스케어', userId: 'health01' },
]

/* ID 찾기 */
const findId = () => {
  errorMessage.value = ''
  foundId.value = ''
  showModal.value = false

  const target = dummyCompanyDB.find(
    item => item.company === company.value.trim()
  )

  if (target) {
    foundId.value = target.userId
    showModal.value = true
  } else {
    errorMessage.value = '일치하는 회사 정보를 찾을 수 없습니다.'
  }
}

/* 이동 */
const goLogin = () => {
  router.push('/')
}

const goFindPw = () => {
  router.push('/findpw')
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
  margin-bottom: 20px;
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
  margin-top: 4px;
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

.result.error {
  margin-top: 16px;
  font-size: 14px;
  text-align: center;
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
  padding: 24px;
  border-radius: 12px;
  text-align: center;
}

.modal-actions {
  display: flex;
  gap: 10px;
  margin-top: 16px;
}

.modal-btn {
  flex: 1;
  height: 40px;
  border-radius: 8px;
  border: none;
  font-size: 14px;
  cursor: pointer;
}

.modal-btn.primary {
  background: #8b8b8b;
  color: #fff;
}

.modal-btn.secondary {
  background: #e0e0e0;
  color: #333;
}
</style>
