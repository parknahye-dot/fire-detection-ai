# Fire Detection AI 기업프로젝트 – Backend

지능형 CCTV 화재 감지 시스템의 **Backend(API) + DB 구성 프로젝트**입니다.  
본 저장소는 로컬 환경에서 Docker Compose 기반으로 실행되는 백엔드 서버를 포함합니다.

---

## Environment

- Windows 11
- WSL2 (Ubuntu 24.04)
- Docker Engine (WSL 내부 실행)

> Docker Desktop은 설치되어 있을 수 있으나 본 프로젝트에서는 사용하지 않습니다.

---

## Project Structure

```
fire-project/
├─ backend/
│  ├─ app/
│  │  ├─ main.py
│  │  └─ db.py
│  ├─ Dockerfile
│  ├─ requirements.txt
│  └─ .dockerignore
├─ docs/
│  ├─ AI_PROJECT_SPEC.md
│  └─ AI_PROJECT_COMMANDS.md
├─ docker-compose.yml
└─ README.md
```

---

## How to Run

```bash
docker compose up -d
```

---

## Services

- Backend API (prod): http://localhost:8000
- Backend API (dev, reload): http://localhost:8001
- MySQL: localhost:13306

> `backend-dev`는 실험 및 API 계약 검증 용도로 사용됩니다.

---

## Available APIs (AS-IS)

### Health
- GET /health
- GET /health/db

### CCTV
- GET /cctv
- POST /cctv
- DELETE /cctv/{cctv_id}

### Event
- POST /events
- GET /events

---

## Documentation

- `AI_PROJECT_SPEC.md`  
  프로젝트 기준 정책 및 상태를 시간 순서로 누적한 문서

- `AI_PROJECT_COMMANDS.md`  
  정상 동작이 확인된 명령어만을 기록한 실행 이력 문서

---

## Notes

- DB schema is managed via `init.sql`
- CCTV is managed by DELETE only (no soft-disable)
- AI / Frontend integration is not included yet
