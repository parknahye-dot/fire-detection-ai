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

## Docs
- `docs/frontend/AI_PROJECT_FE_FUNCTIONAL_SPEC.md` : FE 기능 명세(개념 고정)
- `docs/frontend/AI_PROJECT_FE_SPEC.md` : FE 진행 기록(누적)
- `docs/frontend/AI_PROJECT_FE_COMMANDS.md` : 검증된 명령어(누적)
