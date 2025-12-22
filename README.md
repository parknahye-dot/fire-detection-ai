# Fire Detection AI 기업프로젝트 – Backend

지능형 CCTV 화재 감지 시스템의 **Backend(API) + DB 구성 프로젝트**입니다.  
본 저장소는 **로컬 환경에서 Docker Compose 기반으로 실행되는 백엔드 서버**를 포함하며,  
AI 추론 결과를 수신하여 이벤트를 **세션 단위로 관리·저장하고, 알림(SMS) 발송을 제어**하는 역할을 담당합니다.

---

## Environment

- Windows 11
- WSL2 (Ubuntu 24.04 LTS)
- Docker Engine (WSL 내부 실행)
- NVIDIA GPU (선택)
  - WSL CUDA 연동 기반
  - GPU 미사용(CPU) 환경에서도 동일 구조로 동작

> Docker Desktop은 설치되어 있을 수 있으나 **본 프로젝트에서는 사용하지 않습니다.**  
> 문제 발생 시 Docker Desktop이 꺼져 있는지 먼저 확인합니다.

---

## Project Structure

```
fire-project/
├─ backend/
│  ├─ app/
│  │  ├─ main.py        # FastAPI entrypoint (API / Event Session / SMS Logic)
│  │  └─ db.py          # DB connection / health check
│  ├─ Dockerfile
│  ├─ requirements.txt
│  └─ .dockerignore
├─ docs/
│  ├─ AI_PROJECT_SPEC.md
│  ├─ AI_PROJECT_COMMANDS.md
│  └─ AI_PROJECT_FUNCTIONAL_SPEC.md
├─ scripts/
│  └─ ai_send_event.py
├─ docker-compose.yml
└─ README.md
```

---

## How to Run

```bash
docker compose up -d --build
docker compose ps
```

---

## Services

- Backend API (prod): http://localhost:8000
- Backend API (dev): http://localhost:8001
- MySQL: localhost:13306

> `backend-dev`는 **실험 / API 계약 및 로직 검증 전용 서버**입니다.  
> 모든 신규 로직은 dev에서 검증 후 prod로 이관합니다.

---

## Backend Responsibilities (AS-IS)

- AI 추론 결과 수신
- 이벤트 세션 관리 (중복 방지 / 승격 / 종료)
- 이벤트 및 박스 DB 저장
- SMS 알림 발송 대상 선정 및 전송 제어
- SMS 발송 결과 및 액션 로그 기록
- Frontend(UI) 연동 API 제공

---

## SMS Notification (Current)

- 알림 방식: **SMS 기반**
- 수신 대상: 직원(employees) 테이블 기반 관리
- 정책:
  - `sms_enabled = 0` 인 직원은 자동/수동 모두 발송 제외
  - 출근/근무 중인 직원만 발송 대상으로 관리 가능
- 안전 장치:
  - `DRY_RUN` 모드 지원
  - `STUB` Provider 기반 실제 발송 시뮬레이션
- 모든 발송 시도는 `event_action_log (SEND_SMS)` 로 기록됨

---

## Event Processing Summary

- **활성 이벤트 정의**
  - `status = 'NEW'` 인 이벤트는 활성(active) 이벤트

- **중복 방지**
  - 동일 CCTV에 활성 이벤트가 존재하면 신규 INSERT 없음

- **Level 정책**
  - incoming level > 기존 level → 승격(PROMOTED)
  - level 하락은 허용하지 않음 (NOOP)

- **데이터 갱신 규칙**
  - PROMOTED: detected_at / confidence 갱신
  - NOOP(level 동일): detected_at / confidence 갱신
  - NOOP(level 하향): detected_at / confidence 유지

- **종료 처리**
  - `POST /events/active/resolve`
  - `NEW → RESOLVED`

---

## Grid / Dashboard Data Policy

- CCTV는 **16개 슬롯 × 그룹(1~16)** 구조
- `/groups/{group_no}/grid`
  - 슬롯 상태(EMPTY / NO SIGNAL)
  - CCTV 정보
  - 활성 이벤트(active_event) 병합 반환
- FE는 해당 API를 기준으로 4×4 화면 구성

---

## Key APIs (Reference)

- Health
  - `GET /health`
  - `GET /health/db`
- Events
  - `POST /events`
  - `GET /events`
  - `GET /events/{event_id}`
  - `POST /events/active/resolve`
- Grid
  - `GET /groups/{group_no}/grid`
- SMS
  - `POST /api/sms/send`
- Employees
  - `GET /api/employees`
  - `PATCH /api/employees/{id}/sms-enabled`

---

## AI Integration Status

- AI 추론 → `/events` 전송 파이프라인 검증 완료
- GPU(CUDA) / CPU 환경 모두 동작 확인
- backend-dev(8001) 기준으로 E2E 실증 완료
- 이벤트 / 박스 / 액션 로그 DB 저장 정상

---

## Documentation

- **AI_PROJECT_SPEC.md**  
  프로젝트 정책 및 상태를 시간 순서로 누적한 기준 문서 (AS-IS)

- **AI_PROJECT_COMMANDS.md**  
  정상 동작이 확인된 명령어만 기록한 실행 이력 문서

- **AI_PROJECT_FUNCTIONAL_SPEC.md**  
  전체 시스템 기능 정의 문서 (개념 고정)

---

## Notes

- DB schema는 `init.sql` 단일 파일 기준
- CCTV는 비활성화 없이 DELETE만 허용
- 알림(SMS) 발송은 Backend에서 최종 제어
- 본 README는 **현재 시점 기준 스냅샷 문서**이며,
  상세 누적 기록은 SPEC/COMMANDS 문서를 기준으로 한다.
