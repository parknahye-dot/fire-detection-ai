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

---

## 2025-12-30 – 운영/검증 메모 누적 (Storage/SMS/FE)

### Backend Storage (이벤트 파일 저장 경로 및 현재 동작 확인)

Backend 컨테이너 내부에서 이벤트 파일 경로는 아래 규칙으로 산출됩니다.

- 대표 이미지(스냅샷): `/data/events/{event_id}/snapshot.jpg`
- 대표 클립: `/data/events/{event_id}/clip.mp4`
- 메타 파일:
  - `/data/events/{event_id}/snapshot.meta.json`
  - `/data/events/{event_id}/clip.meta.json`

예시(event_id=59):

```bash
docker compose exec -T backend python -c "from app.services.storage import get_snapshot_path, get_clip_path; print('snapshot=', get_snapshot_path(59)); print('clip=', get_clip_path(59))"
# snapshot= /data/events/59/snapshot.jpg
# clip= /data/events/59/clip.mp4
```

현재 확인된 상태는 아래와 같습니다.

- `/data/events/59/` 폴더는 존재하지만 `snapshot.jpg`, `clip.mp4`는 없고,
  `snapshot.meta.json`, `clip.meta.json`만 존재합니다.
- 메타 내용은 “placeholder_only” 상태를 명시하고 있으며,
  실제 이미지/클립 입력(저장) 로직이 연결되기 전까지는 메타만 생성되는 흐름이 존재합니다.

```bash
docker compose exec -T backend sh -lc "ls -la /data/events/59 || true; find /data/events/59 -maxdepth 2 -type f -print || true"
docker compose exec -T backend sh -lc "echo '--- snapshot.meta.json'; cat /data/events/59/snapshot.meta.json; echo; echo '--- clip.meta.json'; cat /data/events/59/clip.meta.json; echo"
```

샘플로 일부 이벤트에는 파일이 존재하는 것이 확인되었습니다.

- 예: `/data/events/26/` 에 `snapshot.jpg`, `clip.mp4` 존재
- 예: `/data/events/1/` 에 `clip.mp4` 존재

```bash
docker compose exec -T backend sh -lc "find /data/events -maxdepth 3 -type f \( -name snapshot.jpg -o -name clip.mp4 \) | tail -n 30"
```

프로젝트 루트 기준으로 데이터 폴더 후보를 확인한 결과(호스트):

- `./data` 디렉토리가 존재합니다.
- 컨테이너 내부 `/data`는 이 호스트 `./data`와 볼륨 마운트로 연결되어야 “재부팅 이후에도 파일이 남는 구조”가 됩니다.
  (볼륨/마운트가 맞지 않으면 컨테이너 재생성 시 파일이 사라질 수 있습니다.)

```bash
cd ~/Projects/fire-project
ls -la
find . -maxdepth 4 -type d \( -iname "*data*" -o -iname "*storage*" -o -iname "*snap*" -o -iname "*clip*" \) -print
```

### Backend OpenAPI (현재 노출 경로 확인)

현재 백엔드에서 노출되는 경로는 `openapi.json` 기준으로 아래가 확인됩니다.

```bash
curl -s http://localhost:8000/openapi.json | python -c "import json,sys; d=json.load(sys.stdin); print('\n'.join(sorted(d.get('paths', {}).keys())[:80]))"
```

(예시 출력에 포함된 주요 경로)
- `/api/ai/detections`
- `/api/cctv`, `/api/cctv/{cctv_id}`
- `/api/events/`, `/api/events/{event_id}`, `/api/events/{event_id}/snapshot`, `/api/events/{event_id}/clip`
- `/api/sms/send`, `/api/sms/templates`, `/api/sms/templates/{template_id}`
- `/api/streams/{group_no}/mosaic.mjpg`, `/api/streams/{group_no}/{slot_no}.mjpg`
- `/api/ws/test-broadcast`

### Backend 빌드/반영 규칙 (이미지 COPY 구조)

현재 backend 컨테이너는 “소스 바인드 마운트”가 아니라 “이미지에 COPY” 구조이므로,
`backend/app` 코드 변경을 컨테이너에 반영하려면 빌드가 필요합니다.

```bash
docker compose up -d --build backend backend-dev
```

컨테이너가 실제로 새 코드를 사용 중인지 확인할 때는,
컨테이너 내부에서 모듈 파일 경로/소스 일부를 출력해서 확인합니다.

```bash
docker compose exec -T backend python -c "import inspect; import app.services.sms as s; print(s.__file__); print(inspect.getsource(s.send_sms)[:300])"
docker compose exec -T backend-dev python -c "import inspect; import app.services.sms as s; print(s.__file__); print(inspect.getsource(s.send_sms)[:300])"
```

### SMS (로그/멱등/안전 스위치 정책 반영)

Backend의 SMS 발송은 “provider 패턴 + 안전 스위치 + 멱등/쿨다운” 기준을 따릅니다.

- 발송 대상 정책
  - `employees.sms_enabled = 1` 인 직원만 발송 대상으로 사용합니다.
  - 자동/수동 공통 적용입니다.
- Provider 선택 규칙
  - `SMS_PROVIDER=stub|real` (기본 stub)
  - `SMS_REAL_ENABLED=1` 이 아닌 경우 `real`을 지정해도 강제로 stub로 다운그레이드합니다.
- 로그 기록 규칙(시도 1회 = 로그 1회)
  - 실제 발송이든 dry_run이든 “시도(send_sms 호출)” 자체는 로그 1회로 기록됩니다.
  - 단, 수동 발송은 “쿨다운 내 중복 요청”은 routers에서 차단하여 `send_sms()` 자체를 호출하지 않도록 해서 “중복 로그”를 방지합니다.
- detail JSON 저장 규칙
  - `json.dumps(..., separators=(",", ":"))` 로 공백 없는 compact JSON으로 저장하여,
    이후 LIKE 기반 멱등 조건이 “공백 유무”에 흔들리지 않도록 처리합니다.
- AUTO 멱등
  - 동일 event_id에 대해 AUTO SEND_SMS는 1회만 시도되도록 가드합니다.

(해당 변경/검증은 `backend/app/services/sms.py`, `backend/app/routers/sms.py` 기반으로 반영됩니다.)

### Frontend (Chart 탭 관련)

Chart 탭(이벤트 목록/상세/클립/템플릿)은 다음 요구를 동시에 만족해야 합니다.

- 기존 UI/디자인/CSS/리사이즈(좌우, 상하) 동작을 유지
- Backend 실제 API 기준으로 데이터 로딩/표시를 연결
  - 이벤트 목록: `/api/events/`
  - 이벤트 상세 + 로그: `/api/events/{event_id}?log_limit=...`
  - 스냅샷/클립: `/api/events/{event_id}/snapshot`, `/api/events/{event_id}/clip`
  - 템플릿: `/api/sms/templates`, `/api/sms/templates/{template_id}`
- 스냅샷/클립은 “파일 미존재(404)”가 발생할 수 있으므로,
  UI는 “있으면 표시, 없으면 빈 상태”를 정상 케이스로 취급해야 합니다.

(Chart 탭의 “기존 UI 유지 + API 연결”은 Frontend 단에서 파일 1개 단위로 단계적으로 반영합니다.)



---

## [2025-12-30] Frontend ChartView 연동/검증 완료 (단계 종료)

### 확정된 사실(검증 근거)
- Frontend ChartView는 `/api` 상대경로를 사용하며 Vite dev 서버(예: `http://localhost:5173`)에서 BE로 프록시되어 동작합니다.
- 이벤트 조회 및 상세 조회가 정상 동작합니다.
- 스냅샷/클립 API가 정상 응답하며, ChartView는 파일 유무에 따라 UI가 깨지지 않도록 처리합니다.
  - 스냅샷: `/api/events/{event_id}/snapshot`
  - 클립: `/api/events/{event_id}/clip`
- `/data/events/{event_id}` 디렉토리에 `*.meta.json`만 존재하고 실제 파일이 없는(meta-only) 이벤트가 존재하며(placeholder), 이 경우 미디어가 표시되지 않는 것이 정상 동작입니다.

### 검증 커맨드(재현)
```bash
# 이벤트 조회
curl -i http://localhost:5173/api/events/?limit=1&offset=0

# SMS 템플릿 조회
curl -i http://localhost:5173/api/sms/templates

# 클립(실파일 존재 이벤트 기준) 응답 확인
curl -i http://localhost:5173/api/events/1/clip | head
curl -I http://localhost:5173/api/events/1/clip
```

### 다음 작업(분리 진행)
- CCTVView 실시간 화면에서 이벤트 발생 시 객체 박스(overlay) 표시 및 실시간 UI 반영 단계로 진행합니다.
