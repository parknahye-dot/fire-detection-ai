<template>
  <div class="layout">
    <div class="global-top-bar">
      <h2 class="global-title">메인 {{ page }} 관리</h2>
      <button class="add-btn" @click="openAddModal">추가</button>
    </div>

    <aside class="page-list">
      <div
        v-for="p in 16"
        :key="p"
        class="page-item"
        :class="{ active: page === p }"
        @click="page = p"
      >
        {{ p }}
      </div>
    </aside>

    <main class="main">
      <div class="cctv-grid">
        <div
          v-for="n in SLOTS_PER_GROUP"
          :key="n"
          class="cctv-cell"
          :class="{ active: selected === n }"
          @click="selected = n"
        >
          {{ displayName(page, n) }}
        </div>
      </div>

      <div class="config">
        <div class="config-header">
          <h3>CCTV {{ page }}-{{ selected }}</h3>

          <div class="btn-group">
            <button class="delete-btn" @click="openDeleteModal">삭제</button>
            <button class="save-btn" @click="onSave">저장</button>
          </div>
        </div>

        <div class="config-body">
          <div class="form">
            <div class="row">
              <label>CCTV 번호</label>
              <input :value="`${page}-${selected}`" readonly />
            </div>

            <div class="row">
              <label>CCTV 위치</label>
              <!-- ✅ DB cctv.location (등록 후에도 수정 가능) -->
              <input v-model="locationInput" placeholder="예: 출입구" />
            </div>

            <div class="row">
              <label>CCTV 연동 코드</label>
              <!-- ✅ 정책: 연동 코드는 “추가 모달”에서만 입력 / 상세영역에서는 수정/입력 불가 -->
              <input
                :value="currentItem?.device_id ?? ''"
                readonly
                class="readonly"
                placeholder="(미등록) 상단 [추가]에서 입력"
              />
              <div class="mini-hint">
                시연에서는 파일명(test.mp4/test1.mp4/test2.mp4 등)을 넣으면 해당 영상으로 연결됩니다.
              </div>
            </div>
          </div>

          <div class="preview-wrap">
            <div class="preview-frame">
              <img
                v-if="!previewOffline"
                :key="streamKey"
                class="preview"
                :src="streamSrc"
                @error="onPreviewError"
              />
              <div v-else class="no-signal">NO SIGNAL</div>
            </div>
          </div>
        </div>

        <div class="foot-hint">
          <span v-if="busy">처리 중...</span>
          <span v-else-if="hint">{{ hint }}</span>
        </div>
      </div>
    </main>

    <!-- =========================
         ✅ 추가 모달
    ========================= -->
    <div v-if="addOpen" class="modal-overlay" @click.self="closeAddModal">
      <div class="modal">
        <div class="modal-title">CCTV 추가</div>

        <div class="modal-form">
          <div class="mrow">
            <label>CCTV 번호</label>
            <input :value="`${page}-${selected}`" readonly />
          </div>
          <div class="mrow">
            <label>CCTV 위치</label>
            <input v-model="addLocation" placeholder="예: 출입구" />
          </div>
          <div class="mrow">
            <label>CCTV 연동 코드</label>
            <input v-model="addDeviceId" placeholder="예: test.mp4" />
          </div>
        </div>

        <div class="modal-actions">
          <button class="btn-cancel" @click="closeAddModal">취소</button>
          <button class="btn-primary" :disabled="addBlocked" @click="confirmAdd">추가</button>
        </div>

        <div class="modal-foot">
          <span v-if="addBlocked">이미 등록된 CCTV입니다. 삭제 후 추가하세요.</span>
          <span v-else-if="addError">{{ addError }}</span>
        </div>
      </div>
    </div>

    <!-- =========================
         ✅ 삭제 확인 모달
    ========================= -->
    <div v-if="deleteOpen" class="modal-overlay" @click.self="closeDeleteModal">
      <div class="confirm">
        <div class="confirm-title">정말로 삭제하시겠습니까?</div>
        <div class="confirm-sub">(CCTV {{ page }}-{{ selected }})</div>

        <div class="confirm-actions">
          <button class="btn-cancel" @click="closeDeleteModal">취소</button>
          <button class="btn-danger" :disabled="!isRegistered(currentItem)" @click="confirmDelete">삭제</button>
        </div>

        <div class="modal-foot" v-if="!isRegistered(currentItem)">
          삭제 대상이 DB에 없습니다.
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'

const SLOTS_PER_GROUP = 12

const page = ref(1)
const selected = ref(1)

const busy = ref(false)
const hint = ref('')

/**
 * slotMap: { "1-1": {id, group_no, cctv_index, device_id, location, ...}, ... }
 */
const slotMap = ref({})

function keyOf(group, slot) {
  return `${group}-${slot}`
}

function isRegistered(it) {
  const d = it?.device_id
  return !!(d && String(d).trim())
}

function displayName(group, slot) {
  const k = keyOf(group, slot)
  const item = slotMap.value[k]
  const loc = item?.location
  return loc && String(loc).trim() ? loc : k
}

const currentKey = computed(() => keyOf(page.value, selected.value))
const currentItem = computed(() => slotMap.value[currentKey.value] || null)

const locationInput = ref('')

watch(
  currentItem,
  (it) => {
    locationInput.value = it?.location ?? ''
  },
  { immediate: true }
)

/** Preview(MJPEG) */
const streamKey = ref(0)
const streamSrc = ref('')
const previewOffline = ref(false)

function rebuildStream() {
  previewOffline.value = false
  streamKey.value += 1
  streamSrc.value = `/api/streams/${page.value}/${selected.value}.mjpg?ts=${Date.now()}`
}
function onPreviewError() {
  previewOffline.value = true
  streamSrc.value = ''
}
watch([page, selected], rebuildStream, { immediate: true }),

/** 그룹 변경 시 목록 로드 */
watch(
  page,
  async () => {
    if (selected.value > SLOTS_PER_GROUP) selected.value = 1
    await loadGroup(page.value)
  },
  { immediate: true }
)

async function loadGroup(groupNo) {
  try {
    hint.value = ''
    const res = await fetch(`/api/cctv?group_no=${groupNo}&limit=200&offset=0&_ts=${Date.now()}`, {
      cache: 'no-store',
    })
    const json = await res.json()
    if (!res.ok || !json?.ok) {
      throw new Error(json?.error?.message || json?.detail || 'failed to load cctv list')
    }

    // 해당 그룹 키만 싹 비우고 다시 채우기
    const next = { ...slotMap.value }
    for (let i = 1; i <= SLOTS_PER_GROUP; i++) delete next[keyOf(groupNo, i)]

    for (const it of json.data.items || []) {
      if (it.cctv_index >= 1 && it.cctv_index <= SLOTS_PER_GROUP) {
        next[keyOf(it.group_no, it.cctv_index)] = it
      }
    }
    slotMap.value = next
  } catch (e) {
    hint.value = `목록 로드 실패: ${String(e.message || e)}`
  }
}

/**
 * ✅ 저장: 존재하는 CCTV만 PATCH
 * - device_id는 “수정 불가” 정책
 * - 빈 슬롯은 “추가”로만 등록
 */
async function onSave() {
  try {
    busy.value = true
    hint.value = ''

    const exists = currentItem.value
    if (!exists?.id) {
      hint.value = '빈 슬롯은 상단 [추가]로 등록하세요.'
      return
    }

    const location = locationInput.value

    const res = await fetch(`/api/cctv/${exists.id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ location }),
    })
    const json = await res.json()
    if (!res.ok || !json?.ok) throw new Error(json?.error?.message || json?.detail || 'patch failed')

    // ✅ 서버 기준 재동기화(새로고침 없이 바로 반영)
    await loadGroup(page.value)

    hint.value = '저장 완료'
  } catch (e) {
    hint.value = `저장 실패: ${String(e.message || e)}`
  } finally {
    busy.value = false
  }
}

/** =========================
 * ✅ 추가 모달
 * ========================= */
const addOpen = ref(false)
const addLocation = ref('')
const addDeviceId = ref('')
const addError = ref('')

// ✅ soft delete(내용만 비움) 방식 대응: id가 아니라 device_id 존재 여부로 “등록됨” 판단
const addBlocked = computed(() => isRegistered(currentItem.value))

function openAddModal() {
  addError.value = ''
  addOpen.value = true

  // 기본값: 현재 슬롯이 비어 있으면 빈 값, 이미 있으면(차단) 기존값 표시
  addLocation.value = currentItem.value?.location ?? ''
  addDeviceId.value = currentItem.value?.device_id ?? ''
}
function closeAddModal() {
  addOpen.value = false
  addError.value = ''
}

async function confirmAdd() {
  try {
    addError.value = ''
    if (addBlocked.value) return

    const group_no = page.value
    const cctv_index = selected.value
    const location = addLocation.value
    const device_id = addDeviceId.value

    if (!device_id || !String(device_id).trim()) {
      addError.value = '연동 코드는 비워둘 수 없습니다.'
      return
    }

    busy.value = true
    hint.value = ''

    const res = await fetch('/api/cctv', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ group_no, cctv_index, device_id, location, status: 'ONLINE', is_primary: 0 }),
    })
    const json = await res.json()
    if (!res.ok || !json?.ok) throw new Error(json?.error?.message || json?.detail || 'create failed')

    // ✅ 서버 기준 재동기화(새로고침 없이 바로 반영)
    await loadGroup(page.value)

    closeAddModal()
    hint.value = '추가 완료'
  } catch (e) {
    addError.value = String(e.message || e)
  } finally {
    busy.value = false
  }
}

/** =========================
 * ✅ 삭제 확인 모달
 * ========================= */
const deleteOpen = ref(false)

function openDeleteModal() {
  deleteOpen.value = true
}
function closeDeleteModal() {
  deleteOpen.value = false
}

async function confirmDelete() {
  try {
    const exists = currentItem.value
    if (!exists?.id) return

    busy.value = true
    hint.value = ''

    const res = await fetch(`/api/cctv/${exists.id}`, { method: 'DELETE' })
    const json = await res.json()
    if (!res.ok || !json?.ok) throw new Error(json?.error?.message || json?.detail || 'delete failed')

    // ✅ 서버 기준 재동기화(새로고침 없이 바로 반영)
    await loadGroup(page.value)

    // 입력값도 현재 슬롯 기준으로 다시 세팅(선택 유지)
    locationInput.value = (slotMap.value[currentKey.value]?.location ?? '')
    hint.value = '삭제 완료'
    closeDeleteModal()
  } catch (e) {
    hint.value = `삭제 실패: ${String(e.message || e)}`
  } finally {
    busy.value = false
  }
}
</script>

<style scoped>
.layout { position: relative; display: flex; height: 100%; overflow: hidden; background: #f5f5f5; }

.global-top-bar {
  position: absolute; top: 8px; left: 0; width: 100%; height: 48px;
  display: flex; align-items: center; justify-content: center;
}
.global-title { font-size: 22px; font-weight: 600; margin: 0; }

.add-btn {
  position: absolute;
  right: 24px;
  height: 32px;
  padding: 0 24px;
  background: #4e4e4e;
  color: #fff;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  opacity: 1;
}
.add-btn:hover { background: #373737; }

.page-list { width: 180px; background: #fff; border-right: 1px solid #ddd; margin-top: 48px; }
.page-item { height: 48px; display: flex; justify-content: center; align-items: center; cursor: pointer; }
.page-item.active { background: #eaf1ff; border-left: 4px solid #2563eb; font-weight: 600; }

.main { flex: 1; padding: 56px 24px 24px 24px; display: flex; flex-direction: column; overflow: hidden; }

.cctv-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(200px, 1fr));
  gap: 8px;
  margin-bottom: 8px;
}

.cctv-cell {
  height: 52px; background: #fff; border: 1px solid #ddd;
  display: flex; align-items: center; justify-content: center;
  cursor: pointer;
}
.cctv-cell.active { border: 2px solid #2563eb; font-weight: 600; }

.config {
  flex: 1; background: #fff; border: 1px solid #ddd;
  padding: 0px 30px 30px 30px; overflow: hidden;
}
.config-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }

.btn-group { display: flex; gap: 6px; margin-top: 14px; }
.save-btn, .delete-btn {
  height: 36px; padding: 0 20px; border: none; border-radius: 4px;
  font-size: 15px; cursor: pointer;
}
.save-btn { background: #006fff; color: #fff; }
.save-btn:hover { background: #0056cc; }
.delete-btn { background: #ef4444; color: #fff; }
.delete-btn:hover { background: #cc3737; }

.config-body { display: flex; gap: 30px; height: calc(100% - 72px); }

.form { width: 360px; display: flex; flex-direction: column; justify-content: center; }
.row { display: flex; flex-direction: column; margin-bottom: 14px; }
.row label { margin-bottom: 6px; font-weight: 600; }
.row input { height: 34px; border: 1px solid #ccc; padding: 6px 10px; }

.readonly { background: #f3f4f6; color: #666; cursor: not-allowed; }
.mini-hint { margin-top: 6px; font-size: 12px; color: #666; line-height: 1.4; }

.preview-wrap { flex: 1; padding-bottom: 30px; }
.preview-frame { width: 100%; height: 100%; background: #000; position: relative; overflow: hidden; }
.preview { width: 100%; height: 100%; object-fit: cover; display: block; }
.no-signal {
  position: absolute; inset: 0; display: flex; align-items: center; justify-content: center;
  color: #fff; font-weight: 700; letter-spacing: 1px;
}

.foot-hint {
  height: 24px;
  display: flex;
  align-items: center;
  padding-top: 8px;
  color: #444;
  font-size: 13px;
}

/* =========================
   ✅ 모달 공통(두번째 캡쳐 느낌)
========================= */
.modal-overlay {
  position: fixed;
  inset: 0;
  background: rgba(0,0,0,0.28);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 9999;
}

.modal {
  width: min(920px, calc(100% - 80px));
  background: #fff;
  border-radius: 14px;
  padding: 26px 34px 18px 34px;
  box-shadow: 0 18px 40px rgba(0,0,0,0.18);
}

.modal-title {
  font-size: 26px;
  font-weight: 800;
  margin-bottom: 18px;
}

.modal-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding-top: 4px;
}

.mrow {
  display: grid;
  grid-template-columns: 120px 1fr;
  align-items: center;
  gap: 18px;
}

.mrow label {
  font-size: 18px;
  font-weight: 700;
}

.mrow input {
  height: 44px;
  border: 1px solid #cfcfcf;
  padding: 10px 12px;
  font-size: 16px;
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  margin-top: 18px;
}

.btn-cancel {
  height: 40px;
  padding: 0 20px;
  border: none;
  border-radius: 10px;
  background: #e5e7eb;
  color: #111;
  cursor: pointer;
}

.btn-primary {
  height: 40px;
  padding: 0 22px;
  border: none;
  border-radius: 10px;
  background: #0b61ff;
  color: #fff;
  cursor: pointer;
}
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }

.btn-danger {
  height: 40px;
  padding: 0 22px;
  border: none;
  border-radius: 10px;
  background: #ef4444;
  color: #fff;
  cursor: pointer;
}
.btn-danger:disabled { opacity: 0.5; cursor: not-allowed; }

.modal-foot {
  margin-top: 14px;
  color: #666;
  font-size: 14px;
}

/* 삭제 확인 모달은 좀 더 작은 박스로 */
.confirm {
  width: min(520px, calc(100% - 80px));
  background: #fff;
  border-radius: 14px;
  padding: 22px 26px 16px 26px;
  box-shadow: 0 18px 40px rgba(0,0,0,0.18);
}
.confirm-title { font-size: 20px; font-weight: 800; }
.confirm-sub { margin-top: 6px; color: #555; font-size: 14px; }

.confirm-actions {
  margin-top: 18px;
  display: flex;
  justify-content: flex-end;
  gap: 12px;
}
</style>
