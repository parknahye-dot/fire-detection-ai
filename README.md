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

## Quick Start (시연/원클릭 기준: 8000)

> 목표: **docker compose up 한 번 + FE 실행 한 번 + AI 실행 한 번**으로 전체 기능이 동작하는 상태를 만든다.  
> 기준 포트: **backend=8000** (backend-dev=8001은 검증용 옵션)

### 0) 전제
- WSL/Ubuntu 기준 명령입니다.
- DB/BE는 Docker Compose로 기동합니다.
- FE는 Vite dev 서버로 기동합니다. (Electron 패키징 전 단계)

---

### 1) Backend + DB 기동 (8000)
```bash
cd ~/Projects/fire-project
docker compose up -d --build db backend
docker compose ps
curl -s http://localhost:8000/api/health | python3 -m json.tool
```

> 필요 시(개발/검증용): backend-dev(8001)
```bash
# 선택: 개발/검증용
docker compose up -d --build backend-dev
curl -s http://localhost:8001/api/health | python3 -m json.tool
```

---

### 2) Frontend 기동 (proxy → backend:8000)
```bash
cd ~/Projects/fire-project/frontend
npm install
npm run dev
```

- FE는 항상 상대경로(`/api/*`)로 호출합니다.
- `frontend/vite.config.js` proxy target은 `http://localhost:8000`으로 고정합니다.

---

### 3) AI 추론 실행 (events 생성 → FE 실시간 반영)
> WSL 환경에서는 `python` 대신 **python3** 를 사용합니다.

```bash
cd ~/Projects/fire-project
python3 scripts/ai_send_event_normalized.py   --api http://localhost:8000   --source-mode mjpeg   --group-no 1   --slots "8"   --weights weights/fire4.pt   --imgsz 640   --conf 0.20   --every 1   --streak 1   --cooldown-sec 0   --fire-score-min 0.50   --smoke-score-min 0.50   --poll-sleep 0.05   --debug
```

---

### 4) 기능 빠른 점검 체크
```bash
# CCTV 목록
curl -s "http://localhost:8000/api/cctv?group_no=1&limit=200&offset=0" | python3 -m json.tool

# 활성 이벤트(그룹)
curl -s "http://localhost:8000/api/events/active/list?group_no=1" | python3 -m json.tool

# 사용자 검증(비밀번호 찾기 게이트)
curl -s -X POST "http://localhost:8000/api/users/verify"   -H "Content-Type: application/json"   -d '{"userId":"admin","company_name":"테스트회사2"}' | python3 -m json.tool
```

---

### 5) 종료/정리
```bash
cd ~/Projects/fire-project
docker compose down
```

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

- CCTV 삭제는 **슬롯 고정 정책**을 따릅니다.  
  즉, **row를 실제로 DELETE 하지 않고**, `device_id/location/status` 등을 초기화하여 **빈 슬롯**으로 만듭니다.
- 이렇게 해야 `cctv.id`가 고정되어, AI 이벤트/로그/파일 저장이 안정적으로 연결됩니다.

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

---

## 2025-12-31 – Streams(.jpg/.overlay.jpg) + event_session snapshot 경로 확정 (Backend)

### Streams (정합성/검증용 JPG 엔드포인트 노출)
- AI 추론 입력용 RAW 스냅샷:
  - `GET /api/streams/{group_no}/{slot_no}.jpg`
- overlay가 그려진 스냅샷(검증/저장 입력용):
  - `GET /api/streams/{group_no}/{slot_no}.overlay.jpg`
- OpenAPI 기준으로 위 경로가 실제로 노출되는 것을 확인했습니다.

(주의)
- `.mjpg` 에서만 overlay가 “스트리밍 렌더링”되며,
- `.jpg` 는 “추론 입력”이므로 overlay를 그리지 않습니다.

### docker compose: videos 마운트 확정
- 호스트 `./videos` → 컨테이너 `/app/videos` 로 고정 마운트되어야 합니다.
- backend-dev(8001)는 소스 마운트(`/app/app`) + `--reload` 로 동작합니다.

```bash
docker compose exec backend-dev ls -la /app/videos | head
docker compose exec backend-dev ls -la /app/videos/test.mp4
```

### event_session snapshot 저장 방식 확정(정합성)
이벤트 최초 CREATE 직후 snapshot.jpg 저장은 아래 방식으로 고정합니다.

- 과거 방식(정합성 깨짐): videos/{device_id}를 새로 열어서 임의 프레임 캡처
- 확정 방식(정합성 유지): 서버가 제공하는 “현재 프레임 + overlay”를 그대로 사용
  - `GET /api/streams/{group_no}/{slot_no}.overlay.jpg`

이를 위해 compose 환경변수를 사용합니다.

- `SELF_HTTP_PORT`
  - backend(8000): `"8000"`
  - backend-dev(8001): `"8001"`
- 필요 시 `SELF_BASE_URL` 로 강제 가능(기본은 `http://127.0.0.1:{SELF_HTTP_PORT}`)

### 검증 커맨드(재현)
```bash
# RAW jpg / overlay jpg 모두 200 확인
curl -s -o /tmp/fr.jpg -w "%{http_code}\n" http://localhost:8001/api/streams/1/1.jpg
file /tmp/fr.jpg

curl -s -o /tmp/ov.jpg -w "%{http_code}\n" http://localhost:8001/api/streams/1/1.overlay.jpg
file /tmp/ov.jpg

# CCTV 슬롯 매핑 확인(그룹 1 기준 예시)
curl -s "http://localhost:8001/api/cctv?group_no=1&limit=200"
```

### 상태 확인(디버그)
- 서버 메모리 overlay cache 확인:
  - `GET /api/debug/overlay/{group_no}/{slot_no}`

```bash
curl -s http://localhost:8001/api/debug/overlay/1/1
```

---

## 2025-12-31 – AI → BE(backend-dev) E2E 확인 (Normalized box)

AI 전송 스크립트로 backend-dev(8001) 기준 동작을 확인합니다.

```bash
python scripts/ai_send_event_normalized.py \
  --api http://localhost:8001 \
  --source-mode mjpeg \
  --group-no 1 \
  --slots "1" \
  --weights weights/fire4.pt \
  --imgsz 640 \
  --conf 0.20 \
  --every 1 \
  --streak 1 \
  --cooldown-sec 0 \
  --fire-score-min 0.50 \
  --smoke-score-min 0.50 \
  --poll-sleep 0.05 \
  --debug
```

---

## 2026-01-01 – 다음 단계(확정된 순서)

- 현재 상태: overlay / streams / snapshot 호출 기반까지 정상 검증
- 다음 작업: **클립 저장 로직 구현(프로젝트의 마지막 단계로 남겨둔 단계)**  
  - 완료 후 backend-dev(8001) → backend(8000) “이관 완료” 처리

---

## [2026-01-02] SMS 시스템 전환 및 직원 관리 정책 추가

### SMS 시스템 전환 (중요 변경)

- 기존 **Kakao 알림톡 기반 설계는 폐기**되었습니다.
- 현재 알림 발송은 **SMS 단일 채널**을 기준으로 동작합니다.
- 관련 테이블/코드:
  - `kakao_template`, `kakao_send_log` : 과거 호환용으로 DB에 남아 있으나 신규 사용하지 않음
  - 신규 기준: `employees.sms_enabled`, `system_setting.SMS_AUTO_ENABLED`

### SMS 발송 정책 (확정)

- 발송 대상:
  - `employees.sms_enabled = 1` 인 직원만 발송 대상
- 자동 발송:
  - `system_setting` 테이블의 `SMS_AUTO_ENABLED` 값 기준
  - FE에서는 **표시만** 하고, 실제 on/off 변경은 별도 설정 API를 통해 수행
- 수동 발송:
  - 동일 쿨다운 내 중복 요청은 Backend에서 차단

### 직원 관리 UI 정책 (Frontend)

- ProfileView 직원 목록:
  - 발송 여부 토글은 **읽기 전용(표시용)**
  - 직접 수정 불가
- 직원 발송 여부 변경:
  - **검색 → 직원 수정 모달(EditEmployeeModal)** 에서만 가능
  - 토글 변경 시 즉시 `PATCH /api/employees/{id}` 호출
- 직원 추가/수정/삭제는 모두 Backend API 기준으로 동기화됨

---

## 다음 단계

- 현재 상태:
  - SMS 자동/수동 정책
  - 직원 발송 여부 연동
  - Backend ↔ Frontend 데이터 정합성 확인 완료
- 다음 작업:
  - **클립 저장 로직 구현**
  - backend-dev(8001) 검증 후 backend(8000) 이관

---

## 🔔 SMS 알림 시스템 상태 (최신 반영)

본 프로젝트는 기존 카카오 알림톡 기반 구조를 유지하면서, Backend 기준으로 SMS 발송 로직을 확정·적용하였습니다.

### 정책 요약 (Backend 강제)
- **0단계 (이벤트 없음)**  
  - `/api/sms/manual-send`
  - FE는 `cctv_id`만 전송
  - Backend가 **경고 템플릿(template_no=1)** 강제 선택
  - 메시지 본문은 Backend에서 템플릿 렌더링

- **1단계 (경고 이벤트)**  
  - `/api/sms/send`
  - 이벤트 level=1
  - 경고 템플릿(template_no=1) 자동 적용

- **2단계 (화재 이벤트)**  
  - `/api/sms/send`
  - 이벤트 level=2
  - 화재 템플릿(template_no=2) 자동 적용

### 템플릿 관리
- DB 테이블: `kakao_template` (명칭 유지)
- 실제 사용 템플릿은 `template_no` 기준으로 Backend에서 선택
- ERD 제출 시 논리적 명칭은 SMS 기준으로 표현 가능

### 중요
- FE에서 메시지 생성 금지
- FE에서 template_id 선택 금지
- 모든 문구·단계·치환 변수는 Backend 단일 기준

---

## [2026-01-05] 시연/배포 기준 최종 정리 (통합)

- **backend-dev(8001)** 에서 검증된 모든 변경 사항은 **backend(8000)** 로 이관 완료.
- 시연/운영/패키징(Electron) 기준 포트는 **8000 단일**로 고정한다.
- Frontend는 항상 상대경로(`/api/*`)를 사용하며,
  Vite dev / Electron / 배포 환경 모두에서 동일하게 동작한다.
- AI 추론 스크립트 실행 시:
  - WSL/Ubuntu 환경에서는 `python` 대신 **`python3`** 사용
  - API 대상은 `--api http://localhost:8000` 기준으로 실행한다.

(기존 정책/내용 변경 없음, 통합 시연 기준만 명시적으로 고정)
