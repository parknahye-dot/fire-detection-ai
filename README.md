# Fire Project (AI CCTV Fire Detection System)

이 저장소는 **지능형 CCTV 화재 감지 시스템**의 통합 프로젝트입니다.  
로컬 환경에서 Backend(FastAPI) + DB(MySQL) + Frontend(Vue) + AI(추론) 구성요소를 연결하여  
**시연 및 기능 검증**이 가능하도록 구성합니다.

---

## Project Structure

- `backend/` : FastAPI 기반 Backend API
- `frontend/` : Vue 기반 Frontend UI
- `docs/backend/` : Backend 문서(기준/누적/명령/README)
- `docs/frontend/` : Frontend 문서(기준/누적/명령)
- `videos/` : 시연용 영상(컨테이너에 마운트)
- `weights/` : AI 모델 파일

---

## Run (Docker Compose)

> 프로젝트는 Docker Compose 기반으로 실행됩니다.

```bash
cd ~/Projects/fire-project
docker compose up -d --build
docker compose ps
```

---

## Backend

- API base: `http://localhost:8000`
- Backend 문서: `docs/backend/README.md`

### 주요 기능 (시연/검증 관점)

- CCTV 관리 API
  - 목록: `GET /api/cctv?group_no={1..16}&limit=200&offset=0`
  - 등록: `POST /api/cctv`
  - 수정: `PATCH /api/cctv/{id}`
  - 삭제: `DELETE /api/cctv/{id}`

- 스트림 API (MJPEG)
  - 모자이크: `GET /api/streams/{group}/mosaic.mjpg`
  - 개별: `GET /api/streams/{group}/{slot}.mjpg`

### 삭제 정책 (중요)

- CCTV 삭제 시 event가 참조하는 FK 때문에 삭제가 막히는 케이스가 있어  
  DB FK를 `ON DELETE SET NULL`로 구성합니다.
- 삭제된 CCTV를 참조하던 event는 `cctv_id = NULL`로 유지됩니다.

---

## Frontend

- Dev server: `http://localhost:5173`
- Frontend 기능 기준 문서: `docs/frontend/AI_PROJECT_FE_FUNCTIONAL_SPEC.md`
- Frontend README: `frontend/README.md`

### 스트림 UI 정책 (확정)

- 그리드 화면: **모자이크 1연결**
  - `/api/streams/{group}/mosaic.mjpg`
- 상세 모달: **개별 스트림 1연결**
  - `/api/streams/{group}/{slot}.mjpg`

### ManageView 정책 (확정)

- 그룹(1~16) × 슬롯(1~12) 구조
- CCTV 번호: `{group}-{slot}` 고정 (표시 전용)
- CCTV 위치(location): 수정 가능
- CCTV 연동 코드(device_id): 등록 후 수정하지 않음 (읽기 전용)
  - 시연 환경에서는 `device_id`에 영상 파일명(`test.mp4`, `test1.mp4`, `test2.mp4`)을 입력
- 추가: 모달(추가/취소)로 등록
- 삭제: 확인 모달(삭제/취소) 후 실제 DELETE

---

## Docs

### Backend
- `docs/backend/README.md`
- `docs/backend/AI_PROJECT_SPEC.md`
- `docs/backend/AI_PROJECT_FUNCTIONAL_SPEC.md`
- `docs/backend/AI_PROJECT_COMMANDS.md`

### Frontend
- `docs/frontend/README.md`
- `docs/frontend/AI_PROJECT_FE_FUNCTIONAL_SPEC.md`
- `docs/frontend/AI_PROJECT_FE_SPEC.md`
- `docs/frontend/AI_PROJECT_FE_COMMANDS.md`

---

이 README는 **프로젝트 루트(통합 진입점)** 문서입니다.  
세부 정책과 구현 기준은 각 Backend / Frontend 문서를 기준으로 합니다.


---

## 2025-12-29 – 최근 변경 사항 반영 (Backend/Frontend/Docs)

### Backend
- `POST /api/ai/detections` 인입 → `event_session` 기반 세션 유지 + overlay cache 갱신
- `GET /api/streams/{group}/mosaic.mjpg` (12칸 1연결) + overlay 렌더링
- `GET /api/streams/{group}/{slot}.mjpg` (단일 슬롯) + overlay 렌더링
- `GET /api/debug/overlay/{group}/{slot}` (서버 overlay cache 확인)

### Docs
- Backend/Frontend 문서에 Overlay/Streams/Debug 관련 내용을 누적 반영

### (참고) 변경된/추가된 주요 경로
- `backend/app/routers/streams.py`
- `backend/app/routers/ai_detections.py`
- `backend/app/services/event_session.py`
- `backend/app/routers/ws_events.py`
- `backend/app/services/ws_events.py`
- `scripts/ai_send_event.py`
- `docs/backend/*`
- `docs/frontend/*`
