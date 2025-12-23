# Fire Detection AI 기업프로젝트 – Backend

지능형 CCTV 화재 감지 시스템의 **Backend(API) + DB 구성 프로젝트**입니다.  
본 저장소는 **로컬 환경에서 Docker Compose 기반으로 실행되는 백엔드 서버**를 포함하며,  
AI 추론 결과를 수신해 이벤트를 **세션 단위로 관리·저장**하고, 알림(**SMS**) 발송을 **안전하게 제어**합니다.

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

# (최초/변경 후) 기동
docker compose up -d --build

# 상태 확인
docker compose ps

# 로그
docker compose logs -f backend-dev
```

- **prod/시연**: `backend` (port **8000**)
- **dev/개발**: `backend-dev` (port **8001**, 소스 마운트 + `--reload`)

---

## Services (docker-compose)

- `db` : MySQL 8.0 (host port **13306** → container 3306)
- `backend` : FastAPI (port **8000**)
- `backend-dev` : FastAPI dev (port **8001**, `./backend/app` 마운트)

`.env` 를 `docker-compose.yml`의 `env_file:` 로 주입합니다.

---

## Safety Defaults (.env)

실수로 실발송이 나가지 않도록 기본값을 **안전**하게 고정합니다.

```env
# SMS safety defaults
SMS_PROVIDER=stub
SMS_REAL_ENABLED=0
SMS_DRY_RUN_DEFAULT=1
SMS_AUTO_ENABLED=1

# MANUAL idempotency (recommended)
SMS_MANUAL_COOLDOWN_SEC=10

# Event session end (hold)
EVENT_END_HOLD_SEC=10
```

- `SMS_PROVIDER=stub` : 기본 Provider는 STUB
- `SMS_REAL_ENABLED=0` : REAL Provider 강제 차단
- `SMS_DRY_RUN_DEFAULT=1` : AUTO 기본 드라이런
- `SMS_MANUAL_COOLDOWN_SEC=10` : 수동 발송 연타 방지(멱등/쿨다운)

---

## API Overview

기본 Base URL

- dev: `http://localhost:8001`
- prod: `http://localhost:8000`

대표 엔드포인트

- `GET /api/health`
- `POST /api/events`
- `POST /api/events/active/resolve?cctv_id=...`
- `POST /api/events/{event_id}/resolve`
- `GET /api/events` / `GET /api/events/{event_id}`
- `GET /api/events/active?cctv_id=...` / `GET /api/events/active/list?group_no=...`
- `POST /api/ai/detections` (AI 연동 입력, 내부적으로 이벤트 세션 로직을 타도록 구성)
- `POST /api/sms/send` (수동 SMS 발송: CCTV 상세 화면 버튼용)
- `GET/POST/PUT/DELETE /api/sms/templates` (문자 템플릿 CRUD)
- `GET/POST/PUT/DELETE /api/employees` (직원/전화번호 및 sms_enabled 관리)
- `GET /api/groups/...`, `GET/POST/... /api/cctv/...` (그룹/카메라 관리)

OpenAPI

- `GET /openapi.json`

---

## Event + SMS Logging 정책(현재 구현 기준)

### event_action_log
이벤트 생명주기에서 최소 로그를 남깁니다.

- `CREATE` : 이벤트 생성
- `PROMOTE` : level 1 → 2 승격
- `SEND_SMS` : AUTO/MANUAL 발송 **시도** 로그(성공/실패/차단/드라이런 포함)
- `RESOLVE` : 종료 처리
- `SUMMARY` : 세션 종료 요약 (storage policy 포함)

### AUTO (Level2)
- Level2 생성/승격 시 `auto_send_sms_level2()` 호출
- **event_id 기준 AUTO는 1회만 시도(멱등)**  
  → 동일 이벤트에 대해 반복 입력(NOOP)이어도 `SEND_SMS`가 중복 적재되면 안 됩니다.

### MANUAL (/api/sms/send)
- `SMS_MANUAL_COOLDOWN_SEC` 동안 연타 요청은 **MANUAL_COOLDOWN**으로 차단(로그 추가 적재 없음)
- 첫 요청(드라이런 포함)은 `SEND_SMS` 로그 1회 적재

---

## Storage Policy (정책 요약)

- 이벤트당 저장:
  - 대표 이미지 1장
  - 클립 1개: **이벤트 20초 전~후**(지속 시 연장)
- 종료 기준(hold):
  - 감지 끊김 기준 **10초** (`EVENT_END_HOLD_SEC=10`)
- 로그:
  - 기본 4~5종(CREATE / PROMOTE / RESOLVE / SUMMARY / SEND_SMS)
  - 추가 주기 로그는 디버그 모드에서만(향후 확장)

---

## Project Structure

```text
fire-project/
├─ docker-compose.yml
├─ .env                        # env_file로 주입(안전 기본값 포함)
├─ backend/
│  ├─ Dockerfile
│  ├─ requirements.txt
│  └─ app/
│     ├─ main.py
│     ├─ db.py
│     ├─ services/
│     │  └─ sms.py             # Provider + send_sms + 멱등(AUTO/MANUAL) 핵심
│     └─ routers/
│        ├─ health.py
│        ├─ events.py
│        ├─ groups.py
│        ├─ cctv.py
│        ├─ employees.py
│        ├─ sms_send.py        # /api/sms/send (수동 발송)
│        └─ sms_templates.py   # 템플릿 CRUD
└─ docs/
   ├─ AI_PROJECT_SPEC.md
   ├─ AI_PROJECT_COMMANDS.md
   └─ AI_PROJECT_FUNCTIONAL_SPEC.md
```

---

## Documentation

- **docs/AI_PROJECT_SPEC.md**  
  프로젝트 정책 및 상태를 시간 순서로 누적한 기준 문서 (AS-IS)

- **docs/AI_PROJECT_COMMANDS.md**  
  정상 동작이 확인된 명령어만 누적 기록 (성공/검증 기준)

- **docs/AI_PROJECT_FUNCTIONAL_SPEC.md**  
  전체 시스템 기능 정의 문서 (개념 고정)

---

## Notes

- dev 작업은 원칙적으로 `backend-dev(8001)`에서 수행 후 검증 통과 시 `backend(8000)`로 반영합니다.
- 컨테이너 환경변수 변경은 `docker compose up -d --no-deps --force-recreate backend backend-dev` 로 즉시 반영합니다.
