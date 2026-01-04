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
- `/api/health`
- `/api/health/db`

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
  - `GET /api/health`
  - `GET /api/health/db`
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
  - `GET /api/cctv`
  - `POST /api/cctv`
  - `DELETE /api/cctv/{cctv_id}`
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
  - `POST /api/events`
  - `GET /api/events`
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

## 16. Backend API 계약 표준화 확정

### 확정 내용
- 모든 Backend API 응답 형식 표준화 완료
- 성공/실패 응답 구조를 전역 규약으로 고정

#### 성공 응답 공통 형식
```json
{
  "ok": true,
  "data": ...
}
```

- 데이터가 없는 경우 `data: null` 사용

#### 실패 응답 공통 형식
```json
{
  "ok": false,
  "error": {
    "code": "ERROR_CODE",
    "message": "human readable message",
    "details": {}
  }
}
```

- FastAPI 전역 Exception Handler 적용
- 모든 HTTPException은 위 형식으로 변환됨

### 결과
- FE / AI 연동 시 응답 파싱 기준 고정
- API 계약 변경으로 인한 연쇄 수정 위험 제거

---

## 17. 에러 코드 규약 확정

### 확정 내용
- Backend 에러 코드를 의미 단위로 명확히 분리

| 상황 | HTTP | error.code |
|---|---|---|
| 요청 검증 실패 | 422 | VALIDATION_ERROR |
| CCTV 슬롯 중복 | 409 | CCTV_SLOT_CONFLICT |
| 이벤트 생성 시 CCTV 없음 | 404 | CCTV_NOT_FOUND |
| 일반 리소스 없음 | 404 | NOT_FOUND |
| 서버 내부 오류 | 500 | INTERNAL_ERROR |

- `CCTV_NOT_FOUND` 응답에는 `details.cctv_id` 포함

### 결과
- FE / AI에서 에러 원인 식별 가능
- 로그 및 디버깅 효율 향상

---

## 18. Backend API 성공 응답 구조 통일

### CCTV API
- `POST /api/cctv`
```json
{
  "ok": true,
  "data": {
    "item": { ... }
  }
}
```

- `GET /api/cctv`
```json
{
  "ok": true,
  "data": {
    "count": n,
    "items": [ ... ]
  }
}
```

### Events API
- `POST /api/events`
```json
{
  "ok": true,
  "data": {
    "event_id": number,
    "event_code": string
  }
}
```

- `GET /api/events`
```json
{
  "ok": true,
  "data": {
    "count": n,
    "items": [ ... ]
  }
}
```

### 결과
- 모든 목록/단건 API 응답 구조 통일
- FE 단일 파서 구조 적용 가능

---

## 19. 검증 상태 요약 (현재)

### 확정 상태
- Health / DB Health 정상
- CCTV / Events CRUD 정상
- 이벤트 및 박스 DB 저장 정상
- API 계약 및 에러 코드 curl 기반 실증 검증 완료

### 범위 고지
- 본 단계는 **API 계약 및 구조 안정화 단계**
- 파일 저장 정책, 알림 정책, 500 에러 은닉은 아직 포함하지 않음

---

## 20. AI 추론 실행 환경 분리 및 구성

### 확정 내용
- 프로젝트 루트에 AI 추론 전용 Python venv 생성: `.venv-ai`
- AI 추론/전송 스크립트 보관 디렉토리 생성: `scripts/`
- AI 모델 파일 경로: `weights/fire4.pt`
- 테스트 영상 파일 경로: `videos/test1.mp4` (AI 추론 검증용 입력)

### 결과
- Backend의 `.venv`와 분리된 AI 전용 실행 환경이 확보됨

---

## 21. PyTorch CUDA 빌드 확정 (RTX 5060, sm_120)

### 확정 내용
- PyTorch를 CUDA 12.8 빌드로 구성하여 RTX 5060(sm_120)에서 실행 가능 상태로 고정
  - torch: `2.9.1+cu128`
  - torchvision: `0.24.1+cu128`
  - torchaudio: `2.9.1+cu128`
- CUDA 런타임(파이썬 출력 기준): `12.8`
- GPU capability(파이썬 출력 기준): `(12, 0)`

### 결과
- WSL 환경에서 PyTorch CUDA 실행 경로가 확보됨

---

## 22. Ultralytics 구성 및 설정 파일 경로 고정

### 확정 내용
- Ultralytics 설치 완료
- 기본 user config 경로 권한 문제로 설정 저장 경로를 프로젝트 하위로 고정
  - `YOLO_CONFIG_DIR=~/Projects/fire-project/.ultralytics`

### 결과
- 설정 파일이 임시 경로(`/tmp`)로 떨어지지 않고 프로젝트 내부에 고정됨

---

## 23. AI → Backend-dev 이벤트 전송 E2E 검증 성공

### 확정 내용
- AI 추론 스크립트 실행으로 이벤트 전송 성공
  - 실행 환경: `.venv-ai`
  - 전송 대상: `backend-dev` (http://localhost:8001)
  - 전송 엔드포인트: `POST /api/events`
  - 입력: `weights/fire4.pt`, `videos/test1.mp4`, `cctv_id=1`
- 실행 결과:
  - 스크립트가 이벤트 전송 성공 로그(`[SENT]`)를 출력
  - `GET /api/events` 조회 결과에서 신규 이벤트가 추가됨을 확인

### 결과
- AI 추론 → API 전송 → DB 저장 → 조회까지 E2E 흐름이 실증됨

---

※ 본 문서는 계획/추측/TODO를 포함하지 않는다.

## 24. 이벤트 세션 처리 – 활성 이벤트 기준 확정

### 확정 내용
- 활성 이벤트(active event)는 `status='NEW'` 인 이벤트로 정의한다.
- 동일 CCTV에 활성 이벤트가 존재할 경우 신규 이벤트를 생성하지 않는다.

### 결과
- 동일 CCTV 반복 이벤트 입력 시 이벤트 row가 증가하지 않음.

---

## 25. 이벤트 중복 방지 로직 구현 및 검증

### 확정 내용
- `POST /api/events` 처리 시,
  - 동일 CCTV에 `NEW` 상태 이벤트가 존재하면 기존 이벤트를 재사용한다.
  - 신규 `event` INSERT는 수행하지 않는다.

### 결과
- 반복 POST 요청에도 `event_id`가 동일하게 유지됨.

---

## 26. 이벤트 level 승격 정책 구현 및 검증

### 확정 내용
- 동일 CCTV에 활성 이벤트가 있을 경우,
  - incoming `level` 이 기존 `level` 보다 높으면 승격한다.
  - `level` 하락은 허용하지 않는다.

### 결과
- 이벤트 ID 유지 상태에서 `level 1 → level 2` 승격 정상 반영 확인.

---

※ 본 문서는 계획/추측/TODO를 포함하지 않는다.

## 27. 이벤트 세션 관측 강화 – action 분기 및 필드 갱신 규칙 확정

### 확정 내용
- `POST /api/events` 응답은 생성/변화 유무를 `action`으로 반환한다.
  - `CREATED` : 신규 이벤트 INSERT
  - `PROMOTED` : 기존 활성 이벤트의 level 승격
  - `NOOP` : 신규 생성/승격 없음(기존 활성 이벤트 유지)

- 활성 이벤트 존재 시(`status='NEW'`) 필드 갱신 규칙을 다음으로 고정한다.
  - incoming `level` > active `level` :
    - `level` 승격 + `detected_at` 갱신 + `confidence` 갱신 (PROMOTED)
  - incoming `level` == active `level` :
    - `detected_at` 갱신 + `confidence` 갱신 (NOOP)
  - incoming `level` < active `level` :
    - `level` 유지 + `detected_at/confidence` 유지 (NOOP)

### 결과
- `level=2` 활성 이벤트가 존재할 때 `level=1` 요청을 보내도,
  - `level`은 2 유지
  - `detected_at/confidence`도 기존 값 유지됨을 curl로 검증 완료.

---

## 28. 이벤트 종료 API 추가 및 멱등 동작 확정

### 확정 내용
- 이벤트 종료 API 2종을 제공한다.
  - `POST /api/events/active/resolve?cctv_id={id}` : CCTV 기준 최신 활성 이벤트(NEW) 종료
  - `POST /api/events/{event_id}/resolve` : 이벤트 ID 기준 종료

- 동작 정책
  - `NEW → RESOLVED` 로 상태 변경한다.
  - 종료 대상이 없으면 멱등(NOOP)으로 처리한다.

### 결과
- `POST /api/events/active/resolve` 호출 후 `GET /api/events/active?cctv_id=...` 가 `item:null` 을 반환하는 것을 확인했다.

---

## 29. event_action_log 최소 기록 동작 확정

### 확정 내용
- 이벤트 처리 과정에서 최소 action log를 기록한다.
  - 이벤트 생성 시: `CREATE`
  - level 승격 시: `PROMOTE`
  - 이벤트 종료 시: `RESOLVE`

### 결과
- 이벤트 단건 조회에서 `action_logs`에 `CREATE` 로그가 포함되어 반환됨을 확인했다.

---

## 30. 그룹(4x4) 조회 API 확정 – 16칸 고정 반환

### 확정 내용
- 그룹 4x4 조회 API를 제공한다.
  - `GET /api/groups/{group_no}/grid`

- 반환 정책
  - `cctv_index=1..16` 기준으로 항상 16칸을 반환한다.
  - CCTV가 없는 칸은 비어있는 슬롯으로 반환한다.
  - 슬롯 응답에 아래 필드를 포함한다.
    - `slot` : 1..16
    - `slot_status` : `EMPTY` 등
    - `no_signal` : `true/false`
    - `cctv` : CCTV 정보 또는 null
    - `active_event` : 해당 CCTV의 최신 활성 이벤트(NEW) 또는 null

### 결과
- group_no=16 조회에서,
  - 16칸이 고정으로 반환되고,
  - 16번 슬롯에만 CCTV 및 active_event가 매핑되어 반환됨을 확인했다.

---

## 31. active 이벤트 조회 응답 구조 확정 (cctv + active_event)

### 확정 내용
- `GET /api/events/active?cctv_id={id}` 는 다음을 반환한다.
  - active가 있으면: `data.item` 내부에 `{ cctv, active_event }` 구조로 반환
  - active가 없으면: `data.item = null` 반환

### 결과
- cctv_id=8(활성 존재)에서 `{cctv, active_event}` 구조 반환 확인.
- cctv_id=9999(활성 없음)에서 `item:null` 반환 확인.

---

## 32. 그룹 단위 active 이벤트 목록 조회 API 확정

### 확정 내용
- 그룹 단위 active 이벤트 목록 조회 API를 제공한다.
  - `GET /api/events/active/list?group_no={1..16}`
- 반환 구조
  - `data.items[]`는 `{ cctv, active_event }` 구조로 반환한다.

### 결과
- group_no=16 조회에서 count=1로 반환되고,
  - 해당 항목이 `{cctv, active_event}` 구조로 포함됨을 확인했다.

---

## 33. 이벤트 목록 조회 응답 구조 확정 (cctv + event)

### 확정 내용
- `GET /api/events?limit=&offset=` 목록 응답은 항목 단위로 CCTV를 함께 포함한다.
- 반환 구조
  - `data.items[]`는 `{ cctv, event }` 구조로 반환한다.

### 결과
- limit=5 조회에서 각 item에 `cctv`와 `event`가 함께 포함되어 반환됨을 확인했다.

---

## 34. 이벤트 단건 조회 + 액션 로그 조회 API 확정

### 확정 내용
- 이벤트 단건 조회 API를 제공한다.
  - `GET /api/events/{event_id}?log_limit={n}`
- 반환 구조
  - `data.item` 내부에 `{ cctv, event, action_logs }` 구조로 반환한다.

### 결과
- `GET /api/events/17?log_limit=20` 응답에서
  - `action_logs` 배열에 `CREATE` 로그가 포함되어 반환됨을 확인했다.

---

## 35. 알림 채널 전환 확정 – Kakao 알림톡 → SMS

### 확정 내용
- 알림 채널을 Kakao 알림톡에서 SMS 기반으로 전환한다.
- 발송 대상은 직원(Employees) 전화번호 목록으로 관리한다.
- 문자 템플릿 기능은 유지하며 FE에서 템플릿 CRUD를 제공하는 방향으로 확정되었다.

### 결과
- 알림 채널이 SMS로 고정되었고, 발송 대상 선정은 DB 기반 직원 목록으로 전환되었다.

---

## 36. SMS 발송 대상 정책 확정 (B안)

### 확정 내용
- 직원 목록의 `sms_enabled` 토글이 `OFF(0)`이면 **자동/수동 모든 문자 발송을 차단**한다.
- 출근(근무)한 직원만 `ON(1)`으로 체크하여 발송 대상을 관리한다.
- 자동 발송/수동 발송은 동일한 대상 선정 로직을 사용한다.

### 결과
- 발송 대상 선정이 DB의 `employees.sms_enabled` 기준으로 일관되게 동작한다.

---

## 37. Employees API 추가 – 발송 대상(DB) 조회/토글

### 확정 내용
- 직원 목록 조회 API를 제공한다.
  - `GET /api/employees`
- 직원 단위 SMS 발송 활성화 토글 API를 제공한다.
  - `PATCH /api/employees/{employee_id}/sms-enabled`
  - 입력: `{ "sms_enabled": true|false }`

### 결과
- 직원 목록 조회 및 sms_enabled 토글이 API로 가능해졌다.

---

## 38. 수동 SMS 발송 API 추가 – CCTV 상세 버튼용

### 확정 내용
- 수동 SMS 발송 API를 제공한다.
  - `POST /api/sms/send`
  - 입력: `{ "event_id": number, "message": string, "dry_run": boolean }`
- 기본 동작
  - `dry_run=true` : 실제 발송 없이 검증만 수행
  - `dry_run=false` : STUB provider 기반으로 발송 시도 결과를 반환

### 결과
- 수동 발송이 이벤트 기준으로 수행 가능해졌고, dry-run/실발송(STUB) 분기 검증이 완료되었다.

---

## 39. SMS 발송 결과 응답 필드 확정 (dry-run / stub)

### 확정 내용
- `POST /api/sms/send` 성공 응답의 data는 아래 필드를 포함한다.
  - `event_id`
  - `dry_run`
  - `target_total`
  - `target_enabled`
  - `sent`
  - `skipped_disabled`
  - `reason` (= `MANUAL_SEND`)
  - `provider` (= `DRY_RUN` 또는 `STUB`)
- `dry_run=false`(STUB)일 때,
  - `provider_items[]`에 enabled 대상별 결과가 포함된다.

### 결과
- FE에서 버튼 클릭 결과를 단일 스키마로 표시 가능한 응답 구조가 고정되었다.

---

## 40. event_action_log 확장 – SEND_SMS 기록 확정

### 확정 내용
- SMS 발송 시도는 모두 `event_action_log`에 기록한다.
  - `action_type='SEND_SMS'`
- detail(JSON)에 아래를 기록한다.
  - `source: "sms"`
  - `mode: "AUTO" | "MANUAL"`
  - `event_id`
  - `dry_run`
  - `target_total/target_enabled/sent/skipped_disabled`
  - `reason`
  - `provider`
  - (STUB인 경우) `provider_items`

### 결과
- 수동 SMS 발송(dry-run / stub) 결과가 `event_action_log`에 적재되는 것을 DB 조회로 검증 완료했다.

---

## 41. 한글/UTF-8 저장 검증 확정 (event_action_log.detail)

### 확정 내용
- `event_action_log.detail`에 포함된 한글(예: 직원 이름)이 깨지지 않고 저장됨을 확인했다.
- DB 조회 시 `--default-character-set=utf8mb4` 옵션으로 detail 문자열을 직접 확인했다.

### 결과
- SMS 관련 로그(detail JSON)에서 한글 데이터 저장/조회가 정상 동작함이 확정되었다.

---

## 42. Employees 관리 API 확장 – CRUD 동작 확정

### 확정 내용
- 직원 관리(Employees) CRUD API가 제공된다.
  - `POST /api/employees`
  - `GET /api/employees/{employee_id}`
  - `PATCH /api/employees/{employee_id}`
  - `DELETE /api/employees/{employee_id}`
- 직원 전화번호는 저장 시 하이픈(`-`)이 제거된 형태로 정규화되어 저장된다.

### 결과
- 생성/조회/수정/삭제 후 목록 조회에서 변경 사항이 반영됨을 확인했다.
- 삭제 후 단건 조회 시 `EMPLOYEE_NOT_FOUND`(404) 표준 응답이 반환됨을 확인했다.

---

## 43. SMS 템플릿 관리 API 확정 (kakao_template 재사용)

### 확정 내용
- SMS 템플릿은 기존 `kakao_template` 테이블을 재사용한다.
- SMS 템플릿 CRUD API가 제공된다.
  - `GET /api/sms/templates` (옵션: `?active=0|1`)
  - `POST /api/sms/templates`
  - `PATCH /api/sms/templates/{template_id}`
  - `DELETE /api/sms/templates/{template_id}`

### 결과
- 템플릿 생성/수정/삭제가 정상 동작하며,
  - `active=1` 필터 조회 결과가 기대대로 동작함을 확인했다.

---

## 44. SMS 수동 발송 API 확장 – template_id 기반 메시지 확정

### 확정 내용
- `POST /api/sms/send` 요청에 `template_id`를 추가로 사용할 수 있다.
  - 입력: `{ "event_id": number, "template_id": number|null, "message": string, "dry_run": boolean }`
- `template_id`가 제공되면,
  - `kakao_template`에서 해당 템플릿을 조회하고,
  - `active=1`인 템플릿만 사용 가능하며,
  - 템플릿의 `message_format`을 최종 발송 메시지로 확정한다.
- 템플릿 관련 에러는 표준 규약으로 반환된다.
  - 템플릿 없음: `TEMPLATE_NOT_FOUND` (404)
  - 템플릿 비활성: `TEMPLATE_INACTIVE` (409)

### 결과
- `template_id`가 포함된 요청에서 응답에 `template_id`가 포함되어 반환됨을 확인했다.
- `dry_run=true` 응답에서 `message_used` 필드로 최종 사용 메시지(템플릿 message_format)가 반환됨을 확인했다.

---

## 45. 이벤트 목록 조회 필터 확장 – status / cctv_id / level

### 확정 내용
- `GET /api/events` 목록 조회에서 필터 쿼리 파라미터를 지원한다.
  - `status` (예: `NEW`, `RESOLVED`)
  - `cctv_id` (정수)
  - `level` (정수)
- `limit/offset`은 기존과 동일하게 동작한다.

### 결과
- 아래 호출들이 정상 응답하며, 조건에 맞는 목록이 반환됨을 확인했다.
  - `GET /api/events?status=NEW&limit=5&offset=0`
  - `GET /api/events?cctv_id=1&level=2&limit=5&offset=0`

---

※ 본 문서는 계획/추측/TODO를 포함하지 않는다.

---

## 46. Events 라우터 정리 및 라우트 등록 검증 (backend-dev)

### 확정 내용
- `events.py`에서 정의된 라우트들이 `backend-dev`의 OpenAPI에 등록되는 것을 확인했다.
- `backend-dev`에서 events 라우트 목록을 확인했을 때 아래 경로들이 포함되어 있었다.
  - `/api/events/active/list`
  - `/api/events/active`
  - `/api/events/{event_id}`
  - `/api/events` (GET/POST)
  - `/api/events/active/resolve`
  - `/api/events/{event_id}/resolve`

### 결과
- `backend-dev(8001)` 기준으로 events 관련 라우트가 정상 로딩/노출됨이 확정되었다.

---

## 47. 이벤트 종료 동작 검증 – event_id 기준 멱등 + action log 적재 확인

### 확정 내용
- `POST /api/events/{event_id}/resolve` 호출 시,
  - 대상 이벤트가 이미 `RESOLVED`이면 멱등(NOOP)으로 응답한다.
- DB 조회에서 `event_action_log`에 `RESOLVE` 로그가 적재되어 있음을 확인했다.
- 동일 이벤트의 기존 로그(`CREATE`, `SEND_SMS`)와 함께 조회되는 것을 확인했다.

### 결과
- `event_id` 기준 종료 API의 멱등 동작 및 action log 적재가 확정되었다.

---

## 48. active 이벤트 조회/종료 동작 검증 – null 응답 및 NOOP 확인

### 확정 내용
- `GET /api/events/active?cctv_id={id}` 호출 시 active가 없으면 `data.item=null`을 반환한다.
- `POST /api/events/active/resolve?cctv_id={id}` 호출 시 active가 없으면 `action=NOOP`으로 응답한다.

### 결과
- active 조회/종료 API가 정상 동작하고, 멱등 처리가 확정되었다.

---

※ 본 문서는 계획/추측/TODO를 포함하지 않는다.

---

## 49. 이벤트 세션 종료 기준(hold) 확정 – 10초

### 확정 내용
- 이벤트 세션 종료 기준(감지 끊김 hold 시간)을 `10초`로 고정했다.
  - 환경변수: `EVENT_END_HOLD_SEC=10`

### 결과
- 컨테이너(`backend`, `backend-dev`)에서 `EVENT_END_HOLD_SEC=10`이 로딩되는 것을 확인했다.
- AI 감지 입력 처리 후 `event_action_log`에 `RESOLVE` 및 `SUMMARY` 로그가 적재되는 것을 확인했다.
  - `RESOLVE` : `{"source":"session","reason":"HOLD_EXPIRED_10s"}`
  - `SUMMARY` : `{"source":"session","reason":"SESSION_END","hold_sec":10, ...}`

---

## 50. Docker Compose – 공통 env_file(.env) 적용 및 SMS 환경변수 고정

### 확정 내용
- `docker-compose.yml`에서 `backend`, `backend-dev`에 `env_file: [.env]`를 적용했다.
- `.env`에 SMS 안전 기본값을 추가했다.
  - `SMS_PROVIDER=stub`
  - `SMS_REAL_ENABLED=0`
  - `SMS_DRY_RUN_DEFAULT=1`
  - `SMS_AUTO_ENABLED=1`
  - `SMS_MANUAL_COOLDOWN_SEC=10`

### 결과
- 컨테이너 내부에서 위 환경변수가 기대값으로 노출되는 것을 확인했다.
- `backend(8000)` / `backend-dev(8001)`의 OpenAPI 해시(`sha256sum`)가 동일함을 확인했다.

---

## 51. SMS 발송 로그(SEND_SMS) 적재 정책 확정 – 시도 1회당 로그 1건

### 확정 내용
- `event_action_log`에 `action_type='SEND_SMS'`로 SMS 발송 시도 결과를 적재한다.
- `dry_run=true`이어도 “발송 시도”로 간주하여 로그를 적재한다.
- 단, 멱등 차단(쿨다운 등)으로 요청이 “시도 자체를 하지 않는 경우”는 `SEND_SMS` 로그를 적재하지 않는다.

### 결과
- `POST /api/sms/send`를 3회 연속 호출했을 때:
  - 첫 번째 요청만 `SEND_SMS` 로그가 1건 증가했다.
  - 이후 요청은 `MANUAL_COOLDOWN`으로 차단되며, `SEND_SMS` 로그가 추가로 증가하지 않음을 확인했다.
- 응답에서 쿨다운 관련 메타가 포함되어 반환됨을 확인했다.
  - `block_reason=MANUAL_COOLDOWN`
  - `cooldown_sec`
  - `remaining_sec`
  - `last_sent_at`

---

## 52. AUTO SMS 멱등 동작 검증 – 이벤트 기준 1회만 기록

### 확정 내용
- Level2 자동 발송(AUTO)은 이벤트 기준으로 1회만 시도/기록된다.
- 동일 이벤트에서 level2 입력이 반복되어도 `SEND_SMS(AUTO)` 로그가 추가로 쌓이지 않는다.

### 결과
- 동일 이벤트(`event_id=23`)에 대해 level2 입력을 반복해도,
  - `event_action_log`의 `SEND_SMS` + `mode=AUTO` 로그 카운트가 `1`로 유지됨을 확인했다.
- `event_action_log` 최신 5개 조회에서 아래 최소 흐름이 함께 확인되었다.
  - `CREATE` → `PROMOTE` → `SEND_SMS(AUTO)` → `RESOLVE` → `SUMMARY`

---

※ 본 문서는 계획/추측/TODO를 포함하지 않는다.

---

## 53. 이벤트 대표 이미지(Snapshot) 업로드/조회 API 추가 및 검증 (backend-dev)

### 확정 내용
- 이벤트 대표 이미지(snapshot) 업로드/조회 API를 추가했다.
  - `POST /api/events/{event_id}/snapshot` : multipart/form-data 업로드
  - `GET  /api/events/{event_id}/snapshot` : `image/jpeg`로 파일 응답

- 저장 정책(현재 구현)
  - 저장 경로: `data/events/{event_id}/snapshot.jpg`
  - 업로드 파일 타입은 `image/jpeg`만 허용한다.
  - 동일 이벤트에 대해 업로드 시 `snapshot.jpg`를 덮어쓴다.

- 서버 의존성/구현 보강
  - `fastapi.File` 미임포트로 인해 `NameError: File is not defined`가 발생하던 문제를 수정했다.
  - multipart 처리를 위해 `python-multipart` 의존성이 필요하며, 미설치 상태에서는 FastAPI가 라우트 등록 단계에서 `Form data requires "python-multipart" to be installed.` 런타임 에러를 발생시킨다.
  - 위 의존성 적용 후 OpenAPI에 `/api/events/{event_id}/snapshot` 경로가 정상 등록되는 것을 확인했다.

### 결과
- `POST /api/events/26/snapshot` 업로드 성공 응답을 확인했다.
  - 응답: `{"ok":true,"data":{"event_id":26,"saved":true}}`
- 파일 저장을 확인했다.
  - 파일: `~/Projects/fire-project/data/events/26/snapshot.jpg`
- `GET /api/events/26/snapshot`으로 이미지 파일을 내려받을 수 있음을 확인했다.
  - `curl ... -o /tmp/out.jpg` 결과가 JPEG로 판별되었다.

---

## 54. 컨테이너/호스트 시간대 확인 (UTC vs KST)

### 확인
- backend-dev 컨테이너 시간
  - `docker compose exec backend-dev date`
- 호스트(WSL) 시간
  - `date`
  - `cat /etc/timezone`

### 결과
- backend-dev 컨테이너 `date` 출력이 **UTC** 기준으로 출력됨을 확인했다.
  - 예: `Tue Dec 23 12:31:50 UTC 2025`
- 호스트(WSL) `date` 출력이 **KST(Asia/Seoul)** 기준으로 출력됨을 확인했다.
  - 예: `Tue Dec 23 21:31:51 KST 2025`
  - `/etc/timezone = Asia/Seoul`
- 컨테이너 내부에는 `/etc/timezone` 파일이 없었으며, 기본 시간대가 UTC로 동작하는 상태를 확인했다.

---

## 55. 이벤트 파일 저장 경로 검증 – `/data` 마운트 및 실제 파일 존재 확인

### 확인
- 컨테이너 기준 저장 경로 확인
  - `/app/data/...` vs `/data/...`
- backend-dev 서비스의 볼륨 마운트 및 환경변수 확인
  - `docker compose config`에서 `volumes:` 및 `DATA_ROOT` 확인
- 실제 파일 존재 확인
  - `docker compose exec backend-dev ls -la /data/events`
  - `docker compose exec backend-dev ls -la /data/events/26`

### 결과
- `/app/data/events/26` 경로는 존재하지 않음을 확인했다.
  - `ls: cannot access '/app/data/events/26': No such file or directory`
- backend-dev는 `./data`가 컨테이너의 `/data`로 바인드 마운트되어 있고, `DATA_ROOT=/data` 환경변수를 사용하고 있음을 확인했다.
- `/data/events/26` 경로에 아래 파일이 존재함을 확인했다.
  - `snapshot.jpg`
  - `snapshot.meta.json`
  - `clip.mp4`
  - `clip.meta.json`

---

## 56. Clip 다운로드 API 검증 – `GET /api/events/{event_id}/clip`

### 확인
- Clip 존재 이벤트(예: 26) 다운로드/해시 검증
  - `curl -fsSI http://localhost:8001/api/events/26/clip`
  - `curl -fsS -o /tmp/clip26.mp4 http://localhost:8001/api/events/26/clip`
  - `sha256sum /tmp/clip26.mp4`
  - `docker compose exec backend-dev sha256sum /data/events/26/clip.mp4`
  - (호스트) `sha256sum ./data/events/26/clip.mp4`
- Range 요청 동작 확인
  - `curl -fsS --range 0-1023 http://localhost:8001/api/events/26/clip | strings | head`
- Clip 미존재 이벤트(예: 123) 404 확인
  - `curl -s -I http://localhost:8001/api/events/123/clip`

### 결과
- `HEAD /api/events/26/clip` 응답이 `200 OK`, `content-type: video/mp4`임을 확인했다.
- Range 요청이 정상 동작함을 확인했다(바이너리 헤더/시그니처 출력으로 확인).
- 다운로드한 `/tmp/clip26.mp4`의 sha256이 컨테이너의 `/data/events/26/clip.mp4` 및 호스트의 `./data/events/26/clip.mp4`와 동일함을 확인했다.
- `HEAD /api/events/123/clip`은 `404 Not Found`를 반환함을 확인했다.
- `GET /api/events/1/snapshot`은 `404 Not Found`였고, `GET /api/events/1/clip`은 `200 OK`를 반환했다(선택한 이벤트에 clip 파일이 존재하는 상태).

---

## 57. Health 경로 확정 및 backend-dev/backend 이관 검증

### 확인
- backend-dev (8001)
  - `curl -s -i http://localhost:8001/api/health | head`
  - `curl -s -i http://localhost:8001/health | head`
- backend (8000)
  - `docker compose up -d --build backend`
  - `curl -s -i http://localhost:8000/api/health | head -n 15`
  - `curl -s -o /dev/null -w "%{http_code}\n" http://localhost:8000/api/events/26/clip`

### 결과
- 헬스 체크는 `/api/health`로 동작함을 확인했다.
  - `/health`는 `404 Not Found`(루트 헬스 엔드포인트 미제공)
- backend(8000) 기동 후 `GET /api/health`가 `200 OK`임을 확인했다.
- backend(8000)에서 `GET /api/events/26/clip`가 `200`으로 내려받기 가능함을 확인했다.
- 이로써 backend-dev에서 검증한 “파일 제공/다운로드 API”가 backend로 이관되어 동작함을 확인했다.

---

## 58. OpenAPI/Swagger 경로 확인 및 JSON 파싱 검증

### 확인
- Swagger UI
  - `curl -s -o /dev/null -w "docs=%{http_code}\n" http://localhost:8001/docs`
- OpenAPI JSON (기본 경로)
  - `curl -i http://localhost:8001/openapi.json | head -n 20`
- OpenAPI JSON (api prefix 경로 시도)
  - `curl -i http://localhost:8001/api/openapi.json | head -n 20`
- JSON 파싱 검증
  - `curl -fsS --max-time 5 http://localhost:8001/openapi.json | python3 -m json.tool > /dev/null && echo OK`

### 결과
- `/docs`는 `200`으로 응답함을 확인했다.
- OpenAPI JSON은 `/openapi.json` 경로에서 `application/json`으로 제공됨을 확인했다.
- `/api/openapi.json`은 `404 Not Found`임을 확인했다.
- `python3 -m json.tool` 파싱이 `OK`로 통과함을 확인했다.

---

※ 본 문서는 계획/추측/TODO를 포함하지 않는다.

---

## 59. 실시간 이벤트 푸시(WebSocket) 추가 및 검증

### 확정 내용
- 실시간 이벤트 푸시용 WebSocket 엔드포인트를 추가했다.
  - `GET /api/ws/events`
- 이벤트 발생 시 서버에서 클라이언트로 JSON 이벤트를 push 한다.
  - `EVENT_CREATED`
  - `EVENT_PROMOTED`
  - `EVENT_RESOLVED`

### 결과
- `backend-dev(8001)` 기준으로 WebSocket 연결 후,
  - AI 이벤트 생성 시 `EVENT_CREATED` 수신 확인
  - hold 시간 만료 시 `EVENT_RESOLVED` 수신 확인
- WebSocket 이벤트 payload에 다음 정보가 포함됨을 확인했다.
  - `group_no`
  - `slot_no`
  - `cctv_id`
  - `event_id`
  - `event_code`
  - `level`
  - `event_type`
  - `status`
  - `hold_sec`(RESOLVED 시)

---

## 60. MJPEG 스트림 API 추가 및 영상 출력 검증

### 확정 내용
- CCTV 테스트용 MJPEG 스트림 API를 추가했다.
  - `GET /api/streams/{group_no}/{slot_no}.mjpg`
- `GET /api/streams/{group_no}/{slot_no}.jpg`
  - AI 추론 입력용 "현재 화면 1장(RAW)"
  - 서버는 `.jpg`에는 overlay를 절대 그리지 않는다. (정합성 유지 목적)
- `GET /api/streams/{group_no}/{slot_no}.overlay.jpg`
  - 디버그/검증/대표 이미지 저장용 "현재 프레임 + overlay 1장"
  - event_session의 in-memory overlay cache를 기준으로 서버에서 그린 결과를 내려준다.
- OpenCV 기반으로 mp4 파일을 프레임 단위로 읽어 MJPEG으로 스트리밍한다.

### 테스트 영상
- 호스트 경로: `~/Projects/fire-project/videos`
  - `test.mp4` : 장시간 테스트 영상
  - `test1.mp4` : 짧은 테스트 영상
- 컨테이너 내부 경로:
  - `/app/videos/test.mp4`
  - `/app/videos/test1.mp4`

### 결과
- 브라우저 및 curl을 통해 MJPEG 스트림 응답 확인
  - `content-type: multipart/x-mixed-replace; boundary=frame`
- 짧은 영상(`test1.mp4`)은 재생이 빠르게 종료됨을 확인했다.
- 프레임 단위 전송 특성상 간헐적인 끊김/툭툭 멈춤이 발생할 수 있음을 확인했다.
  - 이는 테스트 영상 및 MJPEG 방식 특성으로 판단한다.

---

## 61. Backend 구현 범위 종료 시점 확정

### 확정 내용
- Backend 구현 범위는 아래 기능까지 완료된 상태로 확정한다.
  - REST API 전반 (CCTV / Events / Groups / Employees / SMS)
  - 이벤트 세션 처리 및 자동 종료
  - WebSocket 실시간 이벤트 push
  - MJPEG 기반 테스트 영상 스트리밍
  - 파일 저장/다운로드 (snapshot / clip)

### 결과
- Backend는 FE 연동 및 시연을 위한 기능 준비 상태에 도달했다.
- 이후 작업은 FE 연동 및 시연 시나리오 구성 단계로 전환한다.

---

## 62. CCTV 삭제 후 재등록(UPSERT) 동작 확정

### 확정 내용
- CCTV 삭제(DELETE) 이후에도 해당 슬롯(row)이 DB에 남아 있는 상태가 존재할 수 있다.
  - `group_no`/`cctv_index` 기준으로 row가 유지되고, `device_id`가 NULL인 상태로 관측되었다.
- 동일 슬롯에 대해 `POST /api/cctv`로 재등록을 시도하면,
  - 신규 row 생성이 아니라 기존 row를 갱신(UPSERT)하여 재사용한다.

### 결과
- 동일 슬롯 재등록 시 `action="UPSERTED"`로 응답되고, 동일 `id`가 유지된 채 `device_id/location/status`가 갱신됨을 확인했다.

---

## 63. MySQL CLI 한글 출력(???) 원인 및 확인 절차 확정

### 확정 내용
- MySQL 서버(`character_set_server`, `character_set_database`)는 `utf8mb4`로 설정되어 있으나,
  - CLI 접속 시 `character_set_client/connection/results`가 `latin1`로 잡히는 상태를 관측했다.
- 이 경우 DB 값이 깨진 것이 아니라, CLI 출력 인코딩 문제로 한글이 `???`로 보일 수 있다.
- 아래 방식으로 정상 출력이 가능함을 확인했다.
  - `mysql --default-character-set=utf8mb4 ...`
  - 또는 세션 내 `SET NAMES utf8mb4;`

### 결과
- 동일 row의 `location`이 일반 조회에서는 `???`로 보였으나,
  - `--default-character-set=utf8mb4` 또는 `SET NAMES utf8mb4` 적용 후 `테스트`로 정상 출력됨을 확인했다.

---

## 64. Frontend(FE) 작업 범위 공식 포함 확정

### 확정 내용
- 프로젝트 범위에 Frontend(Vue) 작업이 포함되었다.
- FE는 Vue 3 + Vite 기반 UI로 구성되어 있으며, 초기에는 Backend API와 의도적으로 미연결 상태로 개발되었다.
- 이후 FE ↔ BE 연동 및 시연 통합 작업이 프로젝트 범위에 포함되었다.

### 결과
- Backend 단독 검증 단계 이후, FE 연동 단계로 전환 가능한 상태가 확정되었다.

---

## 65. FE ↔ BE 연동 기준 확정 (Vite proxy + 상대경로)

### 확정 내용
- FE는 Backend에 직접 절대 URL을 하드코딩하지 않고, 항상 상대경로로 API를 호출한다.
- Vite proxy를 사용하여 아래처럼 연결한다.
  - FE `/api/*` → Backend `backend:8000` (docker compose 네트워크 기준)

### 결과
- FE 코드에서 API base URL 변경 없이, 프록시 설정만으로 로컬/컨테이너 환경을 일관되게 유지할 수 있게 되었다.

---

## 66. FE 스트림 표시 정책 확정 – FE는 “요청해서 보여주기” 역할로 제한

### 확정 내용
- group/slot → 소스(mp4/RTSP 등) 매핑 규칙은 Backend에서 관리한다.
- FE는 “스트림 URL을 요청해서 보여주기” 역할만 수행한다.
- FE 임시 저장(localStorage 등) 기반으로 CCTV 관리 데이터를 저장하지 않고,
  - 최종 구조는 Backend API를 통해 DB에 저장/조회하는 방식이다.

### 결과
- CCTV 관리/표시/스트림 매핑의 단일 허브가 Backend임이 확정되었다.

---

## 67. MJPEG Mosaic 스트림 제공 확정

### 확정 내용
- 그룹 단위 모자이크 MJPEG 스트림 엔드포인트가 제공된다.
  - `GET /api/streams/{group_no}/mosaic.mjpg`
- FE에서 그리드 다중 연결 부담을 줄이기 위해, 그리드는 mosaic 1연결로 표시하고,
  - 상세 모달에서만 개별 슬롯 스트림(`/api/streams/{group_no}/{slot_no}.mjpg`)을 사용한다.

### 결과
- `backend(8000)` 기준으로 mosaic 및 개별 슬롯 MJPEG가 `200 OK`로 응답함을 확인했다.

---

## 68. FE CCTVView 스트림 사용 방식 확정 (그리드=mosaic, 모달=개별)

### 확정 내용
- CCTVView에서 스트림을 아래 방식으로 사용한다.
  - 그리드: `/api/streams/{group_no}/mosaic.mjpg`
  - 상세 모달: `/api/streams/{group_no}/{slot_no}.mjpg`
- MJPEG 특성상 브라우저 Network 탭에서 Pending 표시는 정상으로 간주한다.

### 결과
- FE에서 그리드 표시와 상세 표시의 연결 수가 분리되어 운영되는 구조가 확정되었다.

---

## 69. 테스트 영상 운용 상태 확정 (시연용 mp4)

### 확정 내용
- 컨테이너(`/app/videos`) 내에 시연용 mp4 파일들이 존재한다.
  - `test.mp4`
  - `test1.mp4`
  - `test2.mp4`
- 특정 코덱(예: AV1) 기반 파일은 디코딩 이슈가 발생할 수 있어 시연 대상에서 제외되었다.

### 결과
- 시연 기준으로 안정적으로 재생 가능한 mp4 파일만 스트림 입력으로 사용되는 상태가 확정되었다.

---

## 70. FE 화면 정책 확정 – 슬롯 상태는 online/offline만 사용

### 확정 내용
- FE 슬롯 상태는 `online | offline`만 사용한다.
- 기본 상태는 online으로 간주하고,
  - `<img @error>` 발생 시에만 offline으로 전환한다.
- NO SIGNAL 오버레이는 offline일 때만 표시한다.

### 결과
- 연결 대기(pending/connecting) 상태로 화면을 가리지 않는 FE 표시 정책이 확정되었다.

---

## 71. 코드 변경 반영 방식 확정 – 소스 바인드 마운트 미사용

### 확정 내용
- 현재 backend 컨테이너는 소스 바인드 마운트를 사용하지 않고, 이미지 `COPY` 구조로 동작한다.
- 따라서 Backend 코드 변경을 컨테이너에 반영하려면 아래가 필요하다.
  - `docker compose up -d --build backend` (또는 backend-dev)

### 결과
- 코드 변경 → 재빌드/재기동이 필수라는 운영 규칙이 확정되었다.

---

## 72. WS 테스트 브로드캐스트 API 제공 및 backend 이관 확정

### 확정 내용
- FE 연동(WS 수신/모달 오픈) 검증을 위해 WS 이벤트를 수동으로 발생시키는 테스트 API를 제공한다.
  - `POST /api/ws/test-broadcast`
- 해당 API는 `backend-dev(8001)`에서 검증 후 `backend(8000)`으로 이관되어 동일하게 동작한다.

### 결과
- `backend-dev(8001)`와 `backend(8000)`에서 모두 `test-broadcast` 호출 시 WS push가 정상 수신되는 것을 확인했다.

---

※ 본 문서는 계획/추측/TODO를 포함하지 않는다.


---

## 2025-12-29 – 시스템 동작 정책/구조 업데이트 (Overlay)

### Overlay 정책 (서버가 그린다)
- FE는 **박스를 직접 그리지 않습니다.**
- BE 스트림(`mosaic.mjpg`, `{slot}.mjpg`)에서 프레임 위에 overlay를 그려서 MJPEG로 내려줍니다.
- overlay 소스는 DB(event_box) 리플레이가 아니라, **세션 서비스(event_session)의 in-memory cache**입니다.

### Overlay cache 유지 정책
- 목적: "AI가 상시 추론"이 아니어도, 1회 POST로 박스가 즉시 사라지지 않게 유지
- 저장: `set_overlay_boxes(group_no, slot_no, ...)`
- 읽기: `get_overlay_boxes(group_no, slot_no)` (streams.py에서 호출)
- 제거: 세션 종료 시(`HOLD_EXPIRED`) `clear_overlay_boxes()`로 잔상 제거
- TTL: 안전장치로만 사용(비정상 종료/clear 미호출 대비)

### Stream 제공 방식 (12칸 고정)
- 그리드: `GET /api/streams/{group_no}/mosaic.mjpg` (4×3 = 12칸)
- 단일: `GET /api/streams/{group_no}/{slot_no}.mjpg`
- slot → device_id 매핑은 DB(`cctv.group_no + cctv_index`)에서 조회하며,
  device_id는 videos 디렉토리의 **파일명**으로 해석합니다.

---

## Update Log (2025-12-30)

### 1) Storage 경로 확인 결과 (/data/events/{event_id}/...)
- Backend 컨테이너 내부에서 storage 경로 출력 기준:
  - snapshot: `/data/events/{event_id}/snapshot.jpg`
  - clip: `/data/events/{event_id}/clip.mp4`

- 2025-12-30 기준, event_id=59 폴더에는 실제 파일(`snapshot.jpg`, `clip.mp4`)이 없고,
  아래 meta 파일만 존재함:
  - `/data/events/59/snapshot.meta.json`
  - `/data/events/59/clip.meta.json`

- meta 내용(핵심 키워드):
  - `storage_policy` 가 placeholder_only임을 명시하고 있으며,
  - 현재는 "image/clip 입력 파이프라인 준비 전" 상태로,
    meta만 생성되고 실제 파일은 생성되지 않는 것이 정상 동작임.

### 2) Snapshot/Clip API 동작(파일 유무에 따른 응답)
- `/api/events/{event_id}/snapshot` / `/api/events/{event_id}/clip` 은
  파일이 존재하는 경우에만 정상 응답이 가능하며,
  파일이 없으면(placeholder_only 상태) 404 응답이 발생할 수 있음.
- 2025-12-30 기준 샘플 확인에서,
  일부 event_id는 실제 파일이 존재했음(예: `/data/events/1/clip.mp4`, `/data/events/26/clip.mp4`, `/data/events/26/snapshot.jpg`).

### 3) OpenAPI에서 확인된 관련 엔드포인트(발췌)
- AI 입력: `/api/ai/detections`
- 이벤트 조회/상세: `/api/events/`, `/api/events/{event_id}`
- 이벤트 파일: `/api/events/{event_id}/snapshot`, `/api/events/{event_id}/clip`
- 스트림: `/api/streams/{group_no}/mosaic.mjpg`, `/api/streams/{group_no}/{slot_no}.mjpg`
- WebSocket 테스트: `/api/ws/test-broadcast`


---

## [2025-12-30] FE ChartView 연동 검증에 따른 상태 반영

### FE가 사용하는(검증된) 엔드포인트
- 이벤트 목록: `GET /api/events/?limit&offset&cctv_id&level`
- 이벤트 상세(+로그): `GET /api/events/{event_id}?log_limit=50`
- 스냅샷: `GET /api/events/{event_id}/snapshot`
- 클립: `GET /api/events/{event_id}/clip`
- CCTV 목록: `GET /api/cctv?limit&offset`
- SMS 템플릿:
  - 목록: `GET /api/sms/templates`
  - 생성: `POST /api/sms/templates`
  - 수정: `PATCH /api/sms/templates/{template_id}`

### 저장 경로 및 placeholder(meta-only) 이벤트
- snapshot 경로: `/data/events/{event_id}/snapshot.jpg`
- clip 경로: `/data/events/{event_id}/clip.mp4`
- 실제 파일 없이 `snapshot.meta.json`, `clip.meta.json`만 존재하는 이벤트가 존재할 수 있으며,
  이 경우 FE는 미디어를 표시하지 않고 UI가 깨지지 않도록 처리합니다.


### (추가) 대표 이미지(snapshot.jpg) 저장 시 SELF_HTTP_PORT / SELF_BASE_URL 사용

- 이벤트 최초 CREATE 직후 snapshot.jpg(대표 이미지)를 **멱등(best-effort)** 으로 1회 저장한다.
- 정합성(현재 프레임) 유지를 위해 `videos/{device_id}`를 새로 열어 캡처하지 않고, 서버가 이미 제공하는 현재 프레임 엔드포인트를 호출한다.
  - 1순위: `GET /api/streams/{group_no}/{slot_no}.overlay.jpg`
  - 2순위(overlay 라우트가 없거나 실패 시): `GET /api/streams/{group_no}/{slot_no}.jpg`
- 컨테이너 내부에서 "자기 자신"을 호출하기 위해 아래 환경변수를 사용한다.
  - `SELF_BASE_URL` (있으면 최우선, 예: `http://127.0.0.1:8001`)
  - `SELF_HTTP_PORT` (없으면 8000, 기본 호출 주소는 `http://127.0.0.1:{SELF_HTTP_PORT}`)
---

## SMS 자동 발송 전역 설정 (검증 완료)

### 개요
- SMS 자동 발송은 DB 기반 전역 스위치로 제어한다.
- 설정 키: `SMS_AUTO_ENABLED`
  - `1` : 자동 발송 허용
  - `0` : 자동 발송 차단

### API
- `GET /api/settings/sms-auto-enabled`
- `PATCH /api/settings/sms-auto-enabled`
  - body: `{ "enabled": true | false }`

### 동작 규칙
- AUTO(Level2) 발송은 아래 조건을 모두 만족해야 시도된다.
  1. DB(`system_setting.SMS_AUTO_ENABLED`) = 1
  2. 직원(`employees.sms_enabled`) = 1
  3. 동일 event_id에 대해 AUTO 발송은 1회만 허용

### 검증 결과
- PATCH 호출 시 DB 값이 즉시 반영됨을 확인했다.
- backend-dev 재기동 이후에도 값이 유지됨을 확인했다.
- OFF 상태에서는 AUTO 발송이 시도되지 않으며 `{auto_enabled:false}` 응답을 반환한다.



---

## (추가) 2026-01-04 SMS(솔라피) 발송/로그/템플릿 정책 반영

### 정책(확정)
- **템플릿은 Backend가 강제 선택**합니다.
  - 이벤트 **0~1단계 → template_no=1(경고 템플릿)**
  - 이벤트 **2단계 → template_no=2(화재 템플릿)**
- **0단계(이벤트 없음) 수동발송은 FE가 message를 만들지 않습니다.**
  - FE → `/api/sms/manual-send` 호출 시 **`cctv_id`만 전달**합니다.
  - Backend는 **`cctv_id` 기반으로 템플릿 치환 변수(vars) 생성** 후 템플릿 렌더링하여 발송합니다.
- 단계 문구(표시/전송 공통)
  - 0단계: **이상없음**
  - 1단계: **화재의심**
  - 2단계: **화재경보**

### 로그 저장(검증)
- `/api/sms/manual-send` 호출 시 `kakao_send_log`에 **event_id=NULL**로 기록됩니다.
- `/api/sms/send` 호출 시 `kakao_send_log`에 **event_id=요청 이벤트**로 기록됩니다.
- `kakao_template`는 template_no(1,2) 기준이며, 실제 사용된 `template_id`는 해당 template_no의 **active=1인 행의 id**입니다.

### 실발송 관련 메모
- `dry_run=false`인데도 미수신이면, 우선 Solapi 응답을 확인합니다.
- 실제 실패 예: `NotEnoughBalance` (보유 잔액/포인트 부족)


---

## (업데이트) 2026-01-05 backend-dev(8001) 정리 및 backend(8000) 단일 시연 기준

### 확인된 사실(AS-IS)
- `frontend/vite.config.js`의 프록시 target이 **`http://localhost:8000`** 으로 설정되어 있음.
- `docker compose stop backend-dev` 수행으로 `backend-dev(8001)` 컨테이너를 중지한 상태에서,
  FE → BE 호출이 **backend(8000)** 기준으로 동작하는 로그가 확인됨.
- 프로젝트 내에서 `8001` 참조 위치를 `rg`로 점검했으며, 남아있는 `8001`은 주로 아래 용도임:
  - `docker-compose.yml`의 `backend-dev` 서비스 정의(포트 8001)
  - 문서(`docs/*`) 내 개발/검증 예시
  - AI 실행 스크립트의 `--api` 예시(help 문구)

### 관측 로그
- `backend(8000)` 로그에서 아래 호출들이 200으로 관측됨:
  - `GET /api/streams/1/mosaic.mjpg`
  - `GET /api/cctv?group_no=1...`
  - `GET /api/events/active/list?group_no=1...`
  - `WS  /api/ws/events`
  - `POST /api/users/verify`
- `POST /api/sms/manual-send`는 동일 엔드포인트에서 **500(Unknown column 'request_id')** 와 **200 OK**가 모두 관측됨.
  - 500 응답 예: `(1054, "Unknown column 'request_id' in 'field list'")`
  - 이 시점의 정확한 원인은 문서만으로 확정 불가(코드/DB 스키마 불일치 가능성)이며, 추가 확인이 필요함.

### AI 추론 실행 스크립트 실행 시 주의(WSL)
- WSL Ubuntu에서 `python` 명령이 없는 경우가 있어, 실행은 **`python3`** 기준으로 수행해야 함.
- 시연(backend=8000) 기준으로는 `--api http://localhost:8000` 으로 실행한다.
