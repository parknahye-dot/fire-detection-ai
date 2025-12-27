# AI Project – Frontend (Vue)

이 디렉토리는 **지능형 CCTV 화재 감지 시스템**의 Frontend(FE) 프로젝트입니다.  
Vue 기반 UI로 구성되며, 개발 단계에서는 **Vite dev server + proxy**로 Backend와 연동합니다.

---

## Tech Stack
- Vue 3
- Vite
- vue-router

---

## Dev Server
```bash
cd frontend
npm install
npm run dev
```
- 기본 접속: `http://localhost:5173/`

---

## API 연동 원칙
- FE는 **상대경로만 사용**합니다.
- Vite proxy를 통해 `/api/*` 요청을 backend로 전달합니다.
  - 예: `/api/streams/{group}/mosaic.mjpg`
  - 예: `/api/streams/{group}/{slot}.mjpg`

---

## CCTV 스트림(시연) 구성
- 그리드 화면: **모자이크 1연결**
  - `/api/streams/{group}/mosaic.mjpg`
- 상세 모달: **개별 스트림 1연결**
  - `/api/streams/{group}/{slot}.mjpg`

---

## ManageView (CCTV 관리)
- 그룹(1~16) × 슬롯(1~12) 구조로 CCTV를 관리합니다.
- CCTV 번호는 `{group}-{slot}`로 고정(표시 전용)입니다.

### 저장(수정)
- 기존 등록된 CCTV에 대해 **CCTV 위치(location)** 만 수정합니다.
- **CCTV 연동 코드(device_id)** 는 등록 후 수정하지 않습니다(읽기 전용).

### 추가
- 상단 [추가] 버튼 → “CCTV 추가” 모달로 입력 후 등록합니다.
- 시연 환경에서는 **연동 코드(device_id)** 에 영상 파일명(`test.mp4`, `test1.mp4`, `test2.mp4` 등)을 입력하면 해당 영상으로 스트림이 연결됩니다.
- 이미 등록된 슬롯에는 추가할 수 없습니다(삭제 후 추가).

### 삭제
- [삭제] 버튼 클릭 시 “정말로 삭제하시겠습니까?” 확인 모달을 거칩니다.
- 삭제는 DB에서 해당 CCTV를 DELETE하여 슬롯을 빈 상태로 만듭니다.

---

## Docs
- `docs/frontend/AI_PROJECT_FE_FUNCTIONAL_SPEC.md` : FE 기능 명세(개념 고정)
- `docs/frontend/AI_PROJECT_FE_SPEC.md` : FE 진행 기록(누적)
- `docs/frontend/AI_PROJECT_FE_COMMANDS.md` : 검증된 명령어(누적)
