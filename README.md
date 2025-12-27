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

---

## Frontend
- Dev server: `http://localhost:5173`
- Frontend 문서: `docs/frontend/AI_PROJECT_FE_FUNCTIONAL_SPEC.md`
- Frontend README: `frontend/README.md`
