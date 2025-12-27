<template>
  <div class="modal-backdrop" @click.self="close">
    <div class="modal-box" role="dialog" aria-modal="true">
      <h3 v-if="title" class="title">{{ title }}</h3>

      <!-- ✅ message 스타일이 100% 적용되도록 p로 고정 -->
      <p class="message">
        <slot>{{ message }}</slot>
      </p>

      <button class="confirm-btn" @click="close">
        {{ confirmText }}
      </button>
    </div>
  </div>
</template>

<script setup>
import { onMounted, onBeforeUnmount } from "vue";

defineProps({
  title: String,
  message: String,
  confirmText: { type: String, default: "확인" },
})

const emit = defineEmits(["close"])
const close = () => emit("close")

/* 🔥 Enter 키로 확인 */
const handleKeydown = (e) => {
  if (e.key === "Enter") {
    e.preventDefault()
    close()
  }
}

onMounted(() => {
  window.addEventListener("keydown", handleKeydown)
})

onBeforeUnmount(() => {
  window.removeEventListener("keydown", handleKeydown)
})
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
  padding: 28px 28px 26px;
  text-align: center;
}

/* ✅ 제목 */
.title {
  margin: 0 0 14px;
  font-size: 18px;
  font-weight: 700;
  color: #111;
}

/* ✅ 전역 word-break 강제 무력화 + 한글 단어 단위 줄바꿈 */
.message {
  max-width: 260px;
  margin: 0 auto 26px;
  font-size: 14px;
  line-height: 1.6;
  color: #333;

  word-break: keep-all !important;
  overflow-wrap: normal !important;
  white-space: normal;
}

.confirm-btn {
  width: 100%;
  height: 42px;
  border: none;
  border-radius: 10px;
  background: #555;
  color: #fff;
  font-size: 15px;
  cursor: pointer;
}

.confirm-btn:hover { background: #444; }
.confirm-btn:active { background: #555; }
</style>
