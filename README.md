# Fire Detection AI 기업프로젝트 – Backend

지능형 CCTV 화재 감지 시스템의 **Backend(API) + DB 구성 프로젝트**입니다.  
본 저장소는 **로컬 환경에서 Docker Compose 기반으로 실행되는 백엔드 서버**를 포함하며,  
AI 추론 결과를 수신하여 이벤트로 저장·관리하는 역할을 담당합니다.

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
│  │  ├─ main.py        # FastAPI entrypoint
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

> `backend-dev`는 **실험 / API 계약 검증 전용** 서버입니다.  
> 운영 안정성을 위해 실제 기능 변경은 dev에서만 검증 후 반영합니다.

---

## Available APIs (AS-IS)

### Health
- `GET /health`
- `GET /health/db`

### CCTV
- `GET /cctv`
- `POST /cctv`
- `DELETE /cctv/{cctv_id}`

### Event
- `POST /events`
- `GET /events`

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

## Event 처리 동작 요약 (검증 기준)

- 동일 CCTV에서 연속 이벤트 수신 시:
  - 기존 활성 이벤트가 있으면 **동일 event_id 기준으로 level 갱신**
  - 신규 row를 무한 생성하지 않음 (중복 이벤트 방지)
- 최신 이벤트는 `GET /events`에서 id DESC 기준으로 조회
- 이벤트 상태 기본값: `NEW`

> 해당 동작은 **backend-dev(8001)** 환경에서 curl 및 AI 스크립트로 실증 검증됨

---

## AI 연동 상태 (검증 완료)

- AI 추론 결과 → Backend `/events` 전송 파이프라인 검증 완료
- GPU(CUDA) 환경에서 PyTorch 기반 추론 정상 동작 확인
- Backend-dev(8001)를 통한 이벤트 생성 및 갱신 실증 완료
- 이벤트 / 이벤트 박스 DB 저장 정상 확인

> AI 모델 및 영상 소스는 검증용으로만 사용되며,  
> 본 저장소의 주 역할은 **Backend + DB** 입니다.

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
- 파일 저장 정책 / 알림 발송 정책은 추후 단계에서 확장
- 본 저장소는 **기업 프로젝트 인수·시연용 기준 Backend**를 목표로 함
