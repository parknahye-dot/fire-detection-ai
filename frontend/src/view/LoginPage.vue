<template>
  <div class="login-page">
    <div class="login-card">
      <!-- 타이틀 -->
      <div class="login-header">
        <h1>로그인</h1>
      </div>

      <!-- 로그인 폼 -->
      <form class="login-form" @submit.prevent="handleLogin">
        <div class="fields">
          <!-- 아이디 -->
          <div class="row">
            <span class="label">아이디</span>
            <div class="input-wrap">
              <input type="text" v-model="userId" :disabled="submitting" />
              <p class="field-error" v-if="idError">{{ idError }}</p>
            </div>
          </div>

          <!-- 비밀번호 -->
          <div class="row">
            <span class="label">비밀번호</span>
            <div class="input-wrap">
              <input type="password" v-model="password" :disabled="submitting" />
              <p class="field-error" v-if="passwordError">{{ passwordError }}</p>
            </div>
          </div>
        </div>

        <!-- 로그인 버튼 -->
        <div class="login-button">
          <button type="submit" :disabled="submitting">
            {{ submitting ? '로그인 중...' : '로그인' }}
          </button>
        </div>
      </form>

      <!-- 서버 에러(공통) -->
      <p v-if="serverError" class="server-error">
        {{ serverError }}
      </p>

      <!-- 링크 -->
      <div class="login-links">
        <router-link to="/findid">ID 찾기</router-link>
        <span class="divider">|</span>
        <router-link to="/findpw">PW 찾기</router-link>
      </div>
    </div>
  </div>
</template>

<script>
export default {
  name: "LoginPage",

  data() {
    return {
      userId: "",
      password: "",
      idError: "",
      passwordError: "",
      serverError: "",
      submitting: false,
    };
  },

  methods: {
    async handleLogin() {
      // 1) 에러 초기화
      this.idError = "";
      this.passwordError = "";
      this.serverError = "";

      const userId = this.userId.trim();
      const password = this.password.trim();

      // 2) 입력값 검증
      if (!userId) this.idError = "아이디를 입력해주세요.";
      if (!password) this.passwordError = "비밀번호를 입력해주세요.";
      if (this.idError || this.passwordError) return;

      // 3) API 로그인
      if (this.submitting) return;
      this.submitting = true;

      try {
        const res = await fetch(`/api/users/login?_ts=${Date.now()}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ userId, password }),
        });

        const text = await res.text();
        let json = null;
        try { json = JSON.parse(text); } catch (_) {}

        if (!res.ok || json?.ok !== true) {
          const msg = json?.error?.message || `로그인 실패 (HTTP ${res.status})`;
          // 기존 UX에 맞춰 필드 에러로 넣고 싶으면 여기서 분기해도 됨
          this.serverError = msg;
          return;
        }

        // 4) 로그인 성공 → 프로그램 진입
        this.$router.push({ path: "/app" });
      } catch (e) {
        this.serverError = "네트워크 오류로 로그인에 실패했습니다.";
      } finally {
        this.submitting = false;
      }
    },
  },
};
</script>

<style scoped>
/* =========================
   페이지 배경
========================= */
.login-page {
  min-height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background: #f5f5f5;
}

/* =========================
   카드
========================= */
.login-card {
  width: 600px;
  background: #ffffff;
  padding: 40px 60px;
  border-radius: 8px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.08);
}

/* =========================
   타이틀
========================= */
.login-header h1 {
  margin: 0 0 36px;
  text-align: center;
  font-size: 28px;
  font-weight: 500;
  color: #111;
}

/* =========================
   폼 레이아웃
   [라벨 | 입력 | 버튼]
========================= */
.login-form {
  display: grid;
  grid-template-columns: 80px 1fr 110px;
  column-gap: 24px;
  align-items: start;
}

/* 라벨 + 입력 영역 */
.fields {
  grid-column: 1 / 3;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

/* 한 줄 */
.row {
  display: grid;
  grid-template-columns: 80px 1fr;
  column-gap: 16px;
  align-items: center;
}

.label {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  font-size: 14px;
  color: #555;
  position: relative;
  top: -9px;
}

/* input 영역 */
.input-wrap {
  position: relative;
  display: flex;
  flex-direction: column;
  padding-bottom: 18px;
}

.input-wrap input {
  height: 36px;
  padding: 0 12px;
  border: 1px solid #999;
  border-radius: 6px;
  font-size: 14px;
}

.input-wrap input:focus {
  outline: none;
  border-color: #4e4e4e;
  border-width: 2px;
}

/* 에러 메시지 */
.field-error {
  position: absolute;
  top: 30px;
  left: 0;
  font-size: 12px;
  color: red;
  white-space: nowrap;
}

/* 로그인 버튼 */
.login-button {
  grid-column: 3;
  grid-row: 1 / span 2;
  display: flex;
  align-items: center;
}

.login-button button {
  width: 100%;
  height: 96px;
  border-radius: 10px;
  border: 1px solid #999;
  background: #f5f5f5;
  font-size: 15px;
  cursor: pointer;
}

.login-button button:hover {
  background: #e5e5e5;
}

.login-button button:disabled {
  cursor: not-allowed;
  opacity: 0.7;
}

/* 서버 에러 */
.server-error {
  margin-top: 6px;
  text-align: center;
  font-size: 13px;
  color: #d32f2f;
}

/* 링크 */
.login-links {
  margin-top: 18px;
  text-align: center;
  font-size: 13px;
  display: flex;
  justify-content: center;
  gap: 8px;
}

.login-links a {
  color: #555;
  text-decoration: none;
}

.login-links a:hover {
  text-decoration: underline;
}

.divider {
  color: #aaa;
}
</style>
