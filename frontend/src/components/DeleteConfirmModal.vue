<template>
  <div class="modal-backdrop" @click.self="cancel">
    <div
      class="modal-box"
      role="dialog"
      aria-modal="true"
      tabindex="0"
      ref="dialogRef"
    >
      <h3 v-if="title" class="title">{{ title }}</h3>

      <p class="message">
        <slot>{{ message }}</slot>
      </p>

      <!-- 버튼 영역 -->
      <div class="button-row">
        <button class="cancel-btn" @click="cancel">
          취소
        </button>
        <button class="delete-btn" @click="confirm">
          삭제
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount } from "vue";

defineProps({
  title: String,
  message: String,
});

const emit = defineEmits(["confirm", "cancel"]);

const dialogRef = ref(null);

const confirm = () => emit("confirm");
const cancel = () => emit("cancel");

/* 🔥 키보드 제어 */
const handleKeydown = (e) => {
  if (e.key === "Escape") {
    e.preventDefault();
    cancel();
  }

  if (e.key === "Enter") {
    e.preventDefault();
    confirm();
  }
};

onMounted(() => {
  window.addEventListener("keydown", handleKeydown);
  dialogRef.value?.focus(); // 🔥 포커스 강제
});

onBeforeUnmount(() => {
  window.removeEventListener("keydown", handleKeydown);
});
</script>

<style scoped>
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  justify-content: center;
  align-items: center;
  z-index: 999;
}

.modal-box {
  width: 320px;
  background: #fff;
  border-radius: 12px;
  padding: 28px 28px 22px;
  text-align: center;
  outline: none; /* 🔥 포커스 테두리 제거 */
}

/* 제목 */
.title {
  margin: 0 0 14px;
  font-size: 18px;
  font-weight: 700;
  color: #111;
}

/* 메시지 */
.message {
  max-width: 260px;
  margin: 0 auto 24px;
  font-size: 14px;
  line-height: 1.6;
  color: #333;

  word-break: keep-all !important;
  overflow-wrap: normal !important;
  white-space: normal;
}

/* 버튼 영역 */
.button-row {
  display: flex;
  gap: 10px;
}

.button-row button {
  flex: 1;
  height: 42px;
  border: none;
  border-radius: 10px;
  font-size: 15px;
  cursor: pointer;
}

/* 취소 */
.cancel-btn {
  background: #e5e7eb;
  color: #111;
}
.cancel-btn:hover { background: #d1d5db; }
.cancel-btn:active { background: #cbd5e1; }

/* 삭제 */
.delete-btn {
  background: #555;
  color: #fff;
}
.delete-btn:hover { background: #444; }
.delete-btn:active { background: #555; }
</style>
