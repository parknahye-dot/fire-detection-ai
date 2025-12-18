# AI_PROJECT_SPEC.md

## 1. 프로젝트 개요
본 프로젝트는 **지능형 CCTV 화재 감지 시스템(AI 프로젝트)** 이며,
유료 서버 없이 **로컬 서버(FastAPI) 기반 데스크톱형 프로그램**으로 동작한다.

AI → Backend → DB → 알림/화면 흐름을 가지며,
본 문서는 **AS-IS 기준(확정된 사실만)** 을 시간 순서대로 누적 기록한다.

---

## 2. 개발 환경 (초기 기준)

### OS / 플랫폼
- Windows 11
- WSL2
  - Ubuntu 24.04 LTS

### Docker 정책
- Docker Engine은 **WSL 내부에서만 사용**
- Docker Desktop은 설치되어 있으나 **사용하지 않음**
- 문제 발생 시 **Docker Desktop이 꺼져 있는지 먼저 확인**

---

## 3. 프로젝트 루트 구조 (초기 기준)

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

## 4. Backend (FastAPI) – 초기 상태

### 실행 방식
- 로컬 개발: Python venv (`.venv`)
- 실행/시연: Docker Container

### 제공 엔드포인트
- `/`
- `/health`
- `/health/db`

---

## 5. Database – 초기 상태

### DB 정보
- MySQL 8.0
- DB 이름: `fire_db`
- Docker Compose 기반 컨테이너 실행

### 상태
- DB 컨테이너 정상 기동
- Healthcheck 정상
- **init.sql 미적용**
- 테이블 없음 (정상 상태)

### DB 운영 원칙
- DB 스키마/테이블/컬럼 정보는 기억하지 않음
- **init.sql 파일을 단일 기준으로 사용**
- 필요 시 사용자 요청 → 그대로 복붙 적용

---

## 6. Docker Compose 구성 – 초기

### 포함 서비스
- `backend`
- `db`

### 네트워크 / 포트
- default network 사용
- Backend → DB 연결 시 서비스명 `db`
- Backend: `8000`
- DB: `13306 → 3306`

---

## 7. 확정 운영 원칙 (초기)

- `.venv` : 로컬 개발용
- Docker / Docker Compose : 실행 및 시연용
- 컨테이너 내부에서는 `DB_HOST=db`
- 로컬에서는 `DB_HOST=127.0.0.1`
- 문제 발생 시 **환경 우회 없이 원인부터 확인**
- 기준 문서(SPEC)와 명령 기록(COMMANDS)을 분리 유지

---

## 8. 프로젝트 저장소 및 작업 기준 확정

### 확정 내용
- 프로젝트 루트: `~/Projects/fire-project`
- GitHub 저장소: https://github.com/fire-detection-ai/JuHn
- `main` 브랜치 강제 푸시 완료

### 결과
- 작업 기준 경로 및 저장소가 단일 기준으로 고정됨

---

## 9. Docker Compose 구성 확장

### 확정 내용
- Compose 서비스 구성 확장:
  - `db` (MySQL 8.0, host port `13306`)
  - `backend` (FastAPI, host port `8000`)
  - `backend-dev` (FastAPI, host port `8001`)
- `backend` / `backend-dev`는 동일 이미지(`fire-backend:dev`) 사용

### 결과
- 운영 안정성과 실험 환경 분리 구조 확보

---

## 10. Backend 기능 구현 – Health / DB 연결

### 확정 내용
- Health 체크 구현
  - `GET /health`
  - `GET /health/db`
- 컨테이너 네트워크 기준 DB 연결 검증 완료

### 결과
- Backend ↔ DB 연결 상태를 API로 확인 가능

---

## 11. Database 초기화 적용

### 확정 내용
- `init.sql` 적용 완료
- 주요 테이블 생성:
  - `cctv`
  - `event`
  - `event_box`

### 결과
- DB 스키마 적용 및 기본 조회 검증 완료

---

## 12. Backend 기능 구현 – CCTV 관리

### 확정 내용
- CCTV 관리 API 구현
  - `GET /cctv`
  - `POST /cctv`
  - `DELETE /cctv/{cctv_id}`
- 운영 정책:
  - CCTV 비활성화 없음
  - DELETE만 허용
  - `UNIQUE(group_no, cctv_index)` 제약 적용

### 결과
- CCTV 등록/조회/삭제 정상 동작 검증 완료

---

## 13. Backend 기능 구현 – 이벤트 처리

### 확정 내용
- AI 감지 결과 수신 API 구현
  - `POST /events`
  - `GET /events`
- 이벤트 및 박스 저장:
  - `event`
  - `event_box`

### 결과
- AI → Backend → DB 이벤트 파이프라인 정상 검증
- 대표 이벤트 저장 및 조회 확인

---

## 14. Backend 운영 정책 확정

### 확정 내용
- 운영 서버: `backend`
- 실험 서버: `backend-dev`
- 작업 원칙:
  - 운영 안정성 유지
  - 실험/변경은 `backend-dev`에서만 수행
  - 검증 완료 후 `backend`로 이관

### 결과
- 운영/개발 흐름이 명확히 분리됨

---

## 15. 문서 관리 체계 확정

### 확정 내용
- 문서 4종 기준 확정
  - `AI_PROJECT_SPEC.md` : 프로젝트 시간축 기준 문서 (AS-IS 누적)
  - `AI_PROJECT_FUNCTIONAL_SPEC.md` : 기능 정의(개념 원본)
  - `AI_PROJECT_COMMANDS.md` : 성공한 명령어 기록
  - `README.md` : GitHub 외부 공개용 요약

### 결과
- 문서 역할 분리로 변질 없는 누적 가능

---

※ 본 문서는 계획/추측/TODO를 포함하지 않는다.
