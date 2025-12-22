# Fire Detection AI 기업프로젝트 – Backend

지능형 CCTV 화재 감지 시스템의 **Backend(API) + DB 구성 프로젝트**입니다.  
본 저장소는 **로컬 환경에서 Docker Compose 기반으로 실행되는 백엔드 서버**를 포함하며,  
AI 추론 결과를 수신하여 이벤트를 **세션 단위로 관리·저장**하는 역할을 담당합니다.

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
│  │  ├─ main.py        # FastAPI entrypoint (API / Event Session Logic)
│  │  └─ db.py          # DB connection / health check
│  ├─ Dockerfile
│  ├─ requirements.txt
│  └─ .dockerignore
├─ docs/
│  ├─ AI_PROJECT_SPEC.md
│  ├─ AI_PROJECT_COMMANDS.md
│  └─ AI_PROJECT_FUNCTIONAL_SPEC.md
├─ scripts/
│  └─ ai_send_event.py  # AI 추론 결과 전송 스크립트 (검증용)
├─ docker-compose.yml
└─ README.md
```

---

## How to Run

```bash
docker compose up -d --build
```

```bash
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

## Available APIs (AS-IS, 검증 완료)

### Health
- `GET /health`
- `GET /health/db`

### CCTV
- `GET /cctv`
- `POST /cctv`
- `DELETE /cctv/{cctv_id}`

### Event (세션 기반)
- `POST /events`
- `GET /events`
- `GET /events/{event_id}`
- `GET /events/active`
- `POST /events/active/resolve`

### Group / Grid
- `GET /groups/{group_no}/grid`
- `GET /events/active/list?group_no={group_no}`

모든 API는 다음 응답 규약을 따릅니다.

```json
{
  "ok": true,
  "data": ...
}
```

에러 응답:

```json
{
  "ok": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "message",
    "details": {}
  }
}
```

---

## Event 처리 동작 요약 (실증 기준)

- **활성 이벤트 정의**
  - `status = 'NEW'` 인 이벤트는 활성(active) 이벤트로 간주

- **중복 방지 정책**
  - 동일 CCTV에 활성 이벤트가 존재하면 신규 INSERT를 수행하지 않음
  - 동일 event_id 기준으로 세션 유지

- **Level 정책**
  - incoming level > 기존 level → 승격(PROMOTED)
  - level 하락은 허용하지 않음 (NOOP)

- **데이터 갱신 규칙**
  - PROMOTED 시 detected_at / confidence 갱신
  - NOOP 시 detected_at / confidence 갱신하지 않음

- **종료 처리**
  - `POST /events/active/resolve` 호출 시 status → RESOLVED
  - 이후 신규 이벤트 생성 가능

> 위 동작은 **backend-dev(8001)** 환경에서 curl 및 AI 스크립트로 검증됨

---

## Grid / Dashboard 기준 데이터

- CCTV는 **16개 슬롯 × 그룹(1~16)** 구조
- `/groups/{group_no}/grid`
  - 슬롯 상태(EMPTY / NO SIGNAL)
  - CCTV 정보
  - 활성 이벤트(active_event) 병합 반환
- FE는 해당 API를 기준으로 4×4 화면을 구성

---

## AI 연동 상태 (검증 완료)

- AI 추론 결과 → Backend `/events` 전송 파이프라인 검증 완료
- GPU(CUDA) 환경에서 PyTorch 기반 추론 정상 동작 확인
- Backend-dev(8001)를 통한 이벤트 생성 / 승격 / 종료 실증 완료
- 이벤트 / 이벤트 박스 / 액션 로그 DB 저장 정상 확인

> AI 모델 및 영상 소스는 검증용이며,  
> 본 저장소의 역할은 **Backend + DB 기준 구현**입니다.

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

- DB schema는 `init.sql` 단일 파일 기준으로 관리
- CCTV는 비활성화 없이 DELETE만 허용
- 파일 저장 정책 / 알림 발송 정책은 이후 단계에서 확장
- 본 저장소는 **기업 프로젝트 인수·시연용 Backend 기준 구현체**입니다
