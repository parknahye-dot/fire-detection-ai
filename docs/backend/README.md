# Fire Detection AI 기업프로젝트 – Backend

지능형 CCTV 화재 감지 시스템의 **Backend(API) + DB 구성 프로젝트**입니다.  
본 저장소는 **로컬 환경에서 Docker Compose 기반으로 실행되는 백엔드 서버**를 포함하며,  
AI 추론 결과를 수신해 이벤트를 **세션 단위로 관리·저장**하고, 알림(**SMS**) 발송을 **안전하게 제어**합니다.

---

> 상태(현재 기준): **Backend + DB 기능 구현 및 검증 완료**, Frontend(FE)는 **연동 단계 진행 중**입니다.  
> Backend-dev(8001)에서 검증 완료된 변경 사항은 **이미 backend(8000)로 이관**되어 운영 중입니다.  
> (운영 원칙) 모든 변경은 **backend-dev(8001)** 에서 검증 완료 후, 동일 코드/스펙 기준으로 **backend(8000)** 에 이관하여 시연/운영합니다.  
> AI 추론(모델 `.pt` 로딩/추론)은 Backend가 아니라 **별도 AI 컴포넌트**가 담당하며,  
> Backend는 **AI 결과(JSON) 수신 + DB 저장 + 파일 저장 + SMS 제어 + 실시간 이벤트 푸시** 역할만 수행합니다.

---

## Environment

- Windows 11
- WSL2 (Ubuntu 24.04 LTS)
- Docker Engine / Docker Compose (WSL 내부 실행)

> Docker Desktop은 설치되어 있더라도 **본 프로젝트에서는 사용하지 않습니다.**

---

## Quick Start

```bash
cd ~/Projects/fire-project

# (최초 실행 또는 변경 후) 전체 기동
docker compose up -d --build

# 서비스 상태 확인
docker compose ps

# 개발용 로그 확인
docker compose logs -f backend-dev
```

- **운영/시연**: `backend` (port **8000**)
- **개발/검증**: `backend-dev` (port **8001**, 소스 바인드 마운트 + `--reload`)

---

## Services (docker-compose)

- `db` : MySQL 8.0 (host port **13306** → container 3306)
- `backend` : FastAPI (port **8000**, 운영/시연용)
- `backend-dev` : FastAPI (port **8001**, 개발/검증용)

`.env` 파일을 `docker-compose.yml`의 `env_file:`로 주입하여 환경 변수를 관리합니다.

### Volume 정책
- `./data` → 컨테이너 `/data`
  - 이벤트 스냅샷/클립 및 메타 데이터 저장
- `./videos` → 컨테이너 `/app/videos` (read-only)
  - MJPEG 테스트 스트림 입력 영상
- `backend-dev`만 `./backend/app` → `/app/app` 소스 바인드 마운트

---

## Safety Defaults (.env)

실수로 실발송이 나가지 않도록 기본값을 **안전 기준**으로 고정합니다.

```env
SMS_PROVIDER=stub
SMS_REAL_ENABLED=0
SMS_DRY_RUN_DEFAULT=1
SMS_AUTO_ENABLED=1
SMS_MANUAL_COOLDOWN_SEC=10
EVENT_END_HOLD_SEC=10
```

---

## API Overview

### Base URL
- dev: `http://localhost:8001`
- prod: `http://localhost:8000`

### Health
- `GET /api/health`
- `GET /api/health/db`

### AI 연동 입력
- `POST /api/ai/detections`
  - AI 감지 결과(JSON)를 입력받아 이벤트 세션 로직을 처리

### 실시간 스트림 / 이벤트
- `GET /api/streams/{group_no}/{slot_no}.mjpg` (MJPEG)
- `WS  /api/ws/events` (실시간 이벤트 push)

#### FE 스트림 연동 정책 (확정)
- Grid 화면:
  - `/api/streams/{group_no}/mosaic.mjpg`
  - 그룹당 1 connection
- 상세 모달:
  - `/api/streams/{group_no}/{slot_no}.mjpg`
  - 선택 슬롯만 개별 connection

#### WS 이벤트 소비 정책 (FE 기준)
- `EVENT_CREATED`:
  - 해당 slot 상세 모달 자동 오픈
- `EVENT_PROMOTED`:
  - 이미 열려 있으면 유지
- `EVENT_RESOLVED`:
  - 자동 닫지 않음 (수동 종료 정책)

### 이벤트 관리
- `GET /api/events`
- `GET /api/events/{event_id}`
- `GET /api/events/active?cctv_id=...`
- `GET /api/events/active/list?group_no=...`
- `POST /api/events/active/resolve?cctv_id=...`
- `POST /api/events/{event_id}/resolve`

### 이벤트 파일
- `POST /api/events/{event_id}/snapshot` (multipart/form-data, JPEG)
- `GET  /api/events/{event_id}/snapshot`
- `GET  /api/events/{event_id}/clip`

### SMS
- `POST /api/sms/send`
- `GET/POST/PATCH/DELETE /api/sms/templates`

### 직원(발송 대상)
- `GET/POST/PATCH/DELETE /api/employees`
- `PATCH /api/employees/{employee_id}/sms-enabled`

### 기타
- `GET /api/groups/{group_no}/grid`
- `GET /api/cctv`
- `POST /api/cctv`
- `DELETE /api/cctv/{cctv_id}`

OpenAPI:
- `GET /openapi.json`

---

## Event + SMS Logging 정책

`event_action_log`에는 이벤트 생명주기의 최소 로그만 기록합니다.

- `CREATE`
- `PROMOTE`
- `SEND_SMS` (AUTO / MANUAL, dry-run 포함)
- `RESOLVE`
- `SUMMARY`

### 세션 종료(hold)
- CCTV별 이벤트는 in-memory 세션으로 관리됩니다.
- `EVENT_END_HOLD_SEC=10` 동안 추가 감지가 없으면:
  - `RESOLVE` + `SUMMARY` 로그 기록
  - 이벤트 상태 `RESOLVED`로 전환

### AUTO SMS
- level2 승격 시 자동 발송
- **event_id 기준 1회만 발송(멱등)**

### MANUAL SMS
- `SMS_MANUAL_COOLDOWN_SEC` 동안 연속 요청 차단
- 차단된 요청은 `SEND_SMS` 로그를 추가 적재하지 않음

---

## Storage Policy

- 이벤트당 저장:
  - 대표 이미지 1장 (`snapshot.jpg`)
  - 클립 1개 (`clip.mp4`)
- 로컬 저장 경로:
  - `./data/events/{event_id}/snapshot.jpg`
  - `./data/events/{event_id}/snapshot.meta.json`
  - `./data/events/{event_id}/clip.mp4`
  - `./data/events/{event_id}/clip.meta.json`

---

## Project Structure (현재 기준)

```text
fire-project/
├─ docker-compose.yml
├─ .env
├─ backend/
│  ├─ Dockerfile
│  ├─ requirements.txt
│  ├─ db_init.sql
│  └─ app/
│     ├─ main.py
│     ├─ db.py
│     ├─ routers/
│     │  ├─ ai_detections.py
│     │  ├─ cctv.py
│     │  ├─ employees.py
│     │  ├─ events.py
│     │  ├─ groups.py
│     │  ├─ health.py
│     │  ├─ sms_send.py
│     │  ├─ sms_templates.py
│     │  ├─ streams.py
│     │  └─ ws_events.py
│     └─ services/
│        ├─ event_session.py
│        ├─ storage.py
│        ├─ sms.py
│        └─ ws_events.py
├─ data/
│  └─ events/
│     └─ {event_id}/
│        ├─ snapshot.jpg
│        ├─ snapshot.meta.json
│        ├─ clip.mp4
│        └─ clip.meta.json
├─ videos/
│  ├─ test.mp4
│  ├─ test1.mp4
│  └─ test2.mp4
├─ scripts/
│  └─ ai_send_event.py
├─ weights/
│  └─ fire4.pt
├─ docs/
│  ├─ backend/
│  │  ├─ AI_PROJECT_SPEC.md
│  │  ├─ AI_PROJECT_FUNCTIONAL_SPEC.md
│  │  ├─ AI_PROJECT_COMMANDS.md
│  │  └─ README.md
│  └─ frontend/
│     ├─ AI_PROJECT_FE_SPEC.md
│     ├─ AI_PROJECT_FE_FUNCTIONAL_SPEC.md
│     ├─ AI_PROJECT_FE_COMMANDS.md
│     └─ README.md
└─ frontend/
   └─ (Vue 기반 FE 소스)
```

---

## Documentation

- `docs/backend/AI_PROJECT_SPEC.md`  
  Backend 정책/상태 AS-IS 누적 문서
- `docs/backend/AI_PROJECT_FUNCTIONAL_SPEC.md`  
  Backend 기능 정의(개념 고정)
- `docs/backend/AI_PROJECT_COMMANDS.md`  
  검증 완료된 명령어 누적 기록
- `docs/backend/README.md`  
  Backend 전용 README

---

## Notes

- 개발은 `backend-dev`에서만 수행 후 검증 완료 시 `backend`로 이관합니다.
- 환경 변수 변경 시:
  ```bash
  docker compose up -d --no-deps --force-recreate backend backend-dev
  ```

---

### WebSocket Test Trigger

- `POST /api/ws/test-broadcast`
  - FE 연동/시연을 위한 수동 이벤트 트리거 (브로드캐스트)
  - backend-dev(8001) 검증 후 backend(8000) 이관 완료

### WS Quick Verify

```bash
curl -X POST http://localhost:8000/api/ws/test-broadcast   -H "Content-Type: application/json"   -d '{"type":"EVENT_CREATED","group_no":1,"slot_no":1,"level":1,"event_type":"SMOKE","status":"ACTIVE"}'
```

---

본 README는 **Backend 전용 문서**이며,  
Frontend 연동 세부 사항은 `docs/frontend/*` 문서에서 별도로 관리합니다.
