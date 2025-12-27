<template>
  <div class="login-page">
    <div class="login-card">
      <!-- 타이틀 -->
      <div class="login-header">
        <h1>로그인</h1>
      </div>

      <!-- 로그인 폼 -->
      <!-- 🔥 div → form, submit 이벤트 추가 -->
      <form class="login-form" @submit.prevent="handleLogin">
        <!-- 라벨 + 입력 -->
        <div class="fields">
          <!-- 아이디 -->
          <div class="row">
            <span class="label">아이디</span>
            <div class="input-wrap">
              <input type="text" v-model="userId" />
              <p class="field-error" v-if="idError">{{ idError }}</p>
            </div>
          </div>

          <!-- 비밀번호 -->
          <div class="row">
            <span class="label">비밀번호</span>
            <div class="input-wrap">
              <input type="password" v-model="password" />
              <p class="field-error" v-if="passwordError">{{ passwordError }}</p>
            </div>
          </div>
        </div>

        <!-- 로그인 버튼 -->
        <div class="login-button">
          <!-- 🔥 click 제거, submit으로 변경 -->
          <button type="submit">로그인</button>
        </div>
      </form>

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
  name: "Login",

  data() {
    return {
      userId: "",
      password: "",
      idError: "",
      passwordError: "",
    };
  },

  methods: {
    handleLogin() {
      // 1️⃣ 에러 초기화
      this.idError = "";
      this.passwordError = "";

      const userId = this.userId.trim();
      const password = this.password.trim();

      // 2️⃣ 입력값 검증
      if (!userId) {
        this.idError = "아이디를 입력해주세요.";
      }

      if (!password) {
        this.passwordError = "비밀번호를 입력해주세요.";
      }

      if (this.idError || this.passwordError) return;

      // 3️⃣ 임시 로그인 검증 (나중에 API로 교체)
      const savedId = "admin";
      const savedPassword = "1234";

      if (userId !== savedId) {
        this.idError = "아이디가 올바르지 않습니다.";
        return;
      }

      if (password !== savedPassword) {
        this.passwordError = "비밀번호가 올바르지 않습니다.";
        return;
      }

      // 4️⃣ 로그인 성공 → 프로그램 진입
      // 👉 /app → router에서 자동으로 /app/cctv로 redirect됨
      this.$router.push({ path: "/app" });
      // 또는 this.$router.push({ name: "cctv" });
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
  top: -9px;   /* 🔥 여기 숫자만 조절 */
}


/* =========================
   input 영역 (🔥 핵심)
========================= */
.input-wrap {
  position: relative;      /* 에러 absolute 기준 */
  display: flex;
  flex-direction: column;
  padding-bottom: 18px;    /* 🔥 에러 자리 미리 확보 */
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

/* ❗ 에러 메시지 (레이아웃 계산 제외) */
.field-error {
  position: absolute;
  top: 30px;               /* input 바로 아래 */
  left: 0;
  font-size: 12px;
  color: red;
  white-space: nowrap;
}

/* =========================
   로그인 버튼
========================= */
.login-button {
  grid-column: 3;
  grid-row: 1 / span 2;    /* 두 input 세로 중앙 */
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

/* =========================
   링크
========================= */
.login-links{
  margin-top: 18px;
  text-align: center;
  font-size: 13px;
}

.login-links {
  display: flex;
  justify-content: center;
  gap: 8px;
}

.login-links a{
  color: #555;
  text-decoration: none;
}

.login-links a:hover{
  text-decoration: underline;
}

.divider {
  color: #aaa;
}
</style>
