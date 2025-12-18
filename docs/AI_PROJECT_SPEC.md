# AI_PROJECT_SPEC.md

## 1. 프로젝트 개요
본 프로젝트는 **지능형 CCTV 화재 감지 시스템(AI 프로젝트)** 이며,
유료 서버 없이 **로컬 서버(FastAPI) 기반 데스크톱형 프로그램**으로 동작한다.

AI → Backend → DB → 알림/화면 흐름을 가지며,
현재 문서는 **AS-IS 기준(확정된 사실만)** 을 기록한다.

---

## 2. 개발 환경

### OS / 플랫폼
- Windows 11
- WSL2
  - Ubuntu 24.04 LTS

### Docker 정책
- Docker Engine은 **WSL 내부에서만 사용**
- Docker Desktop은 설치되어 있으나 **사용하지 않음**
- 문제 발생 시 **Docker Desktop이 꺼져 있는지 먼저 확인**

---

## 3. 프로젝트 루트 구조 (현재 기준)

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
└─ docker-compose.yml
```

---

## 4. Backend (FastAPI)

### 실행 방식
- 로컬 개발: Python venv (`.venv`)
- 실행/시연: Docker Container

### 제공 엔드포인트
- `/` : 서비스 기본 상태
- `/health` : Backend 헬스체크
- `/health/db` : DB 연결 헬스체크

---

## 5. Database

### DB 정보
- MySQL 8.0
- DB 이름: `fire_db`
- Docker Compose 기반 컨테이너 실행

### 현재 상태
- DB 컨테이너 정상 기동
- Healthcheck 정상
- **init.sql 미적용**
- 테이블 없음 (정상 상태)

### DB 운영 원칙
- DB 스키마/테이블/컬럼 정보는 기억하지 않음
- **init.sql 파일을 단일 기준으로 사용**
- 필요 시 사용자 요청 → 그대로 복붙 적용

---

## 6. Docker Compose 구성

### 포함 서비스
- `backend` : FastAPI 서버
- `db` : MySQL 8.0

### 네트워크
- docker compose default network 사용
- Backend → DB 연결 시 서비스명 `db` 사용

### 포트
- Backend: `8000`
- DB: `13306 → 3306`

---

## 7. 확정된 운영 원칙

- `.venv` : 로컬 개발용
- Docker / Docker Compose : 실행 및 시연용
- 컨테이너 내부에서는 `DB_HOST=db`
- 로컬에서는 `DB_HOST=127.0.0.1`
- 문제 발생 시 **환경을 우회하지 않고 원인부터 확인**
- 기준 문서(SPEC)와 명령 기록(COMMANDS)을 분리 유지

---

※ 본 문서는 계획/추측/TODO를 포함하지 않는다.
