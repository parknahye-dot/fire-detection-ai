# AI_PROJECT_COMMANDS.md

본 문서는 **정상 동작이 확인된 명령어만** 누적 기록한다.
실패, 시도, 우회, 임시 테스트는 포함하지 않는다.

- 각 섹션은 고정 양식을 따른다.
- `### 목적 / ### 결과`는 섹션 단위 설명만 허용한다.
- 코드 블록 내부에는 설명을 넣지 않는다.
- 기존 섹션은 수정하지 않고 **아래로만 누적**한다.

---

## 1. WSL 초기화 및 Ubuntu 재설치
### 목적
- 환경 충돌을 제거하고 재현 가능한 WSL 기반을 만든다.
### 결과
- Ubuntu 24.04가 초기 상태로 재설치됨.

```bash
wsl --shutdown
wsl --unregister Ubuntu-24.04
wsl --install -d Ubuntu-24.04
```

---

## 2. Docker Engine 설치 (WSL 내부)
### 목적
- Docker Desktop 없이 WSL 내부에서만 Docker를 사용한다.
### 결과
- docker / docker compose 사용 가능.

```bash
sudo apt update
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo $VERSION_CODENAME) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker $USER
wsl --shutdown
```

---

## 3. 프로젝트 디렉토리 생성
### 목적
- 작업 기준 루트를 고정한다.
### 결과
- ~/Projects/fire-project 생성.

```bash
mkdir -p ~/Projects/fire-project
cd ~/Projects/fire-project
mkdir -p backend docs
```

---

## 4. Backend 가상환경 및 FastAPI 설치
### 목적
- 로컬 개발 기반을 만든다.
### 결과
- .venv 및 FastAPI 설치 완료.

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install fastapi "uvicorn[standard]"
pip freeze > requirements.txt
```

---

## 5. FastAPI 최소 동작 확인
### 목적
- 서버 기동 여부 확인.
### 결과
- /api/health 정상 응답.

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
curl http://localhost:8000/api/health
```

---

## 6. Backend Docker 이미지 빌드
### 목적
- 컨테이너 실행 환경 확보.
### 결과
- fire-backend:dev 이미지 생성.

```bash
docker build -t fire-backend:dev .
docker run --rm -p 8000:8000 fire-backend:dev
```

---

## 7. Docker Compose (Backend only)
### 목적
- compose 단독 기동 확인.
### 결과
- backend 서비스 정상.

```bash
docker compose up --build
curl http://localhost:8000/api/health
docker compose down
```

---

## 8. Docker Compose (Backend + DB)
### 목적
- backend-db 연동 준비.
### 결과
- 두 컨테이너 동시 기동.

```bash
docker compose up -d --build
docker compose ps
```

---

## 9. DB 최소 검증
### 목적
- DB 접근 확인.
### 결과
- fire_db 접근 가능.

```bash
docker compose exec -T db mysql -uroot -proot -e "SELECT 1; SHOW DATABASES;"
docker compose exec -T db mysql -uroot -proot fire_db -e "SHOW TABLES;"
```

---

## 10. Backend ↔ DB 연결 검증
### 목적
- 애플리케이션 DB 연결 확인.
### 결과
- ping_db 정상.

```bash
curl http://localhost:8000/api/health/db
docker compose exec backend python -c "from app.db import ping_db; ping_db()"
```

---

## 11. detach 모드 기동
### 목적
- 서비스 지속 실행.
### 결과
- compose detach 상태 유지.

```bash
docker compose up -d --build
docker compose ps
```

---

## 12. 포트 점유 확인
### 목적
- 8000 포트 충돌 확인.
### 결과
- docker-proxy 점유 확인.

```bash
sudo ss -ltnp | grep ':8000'
sudo lsof -iTCP:8000 -sTCP:LISTEN
```

---

## 13. 잔존 컨테이너 정리
### 목적
- 포트 충돌 제거.
### 결과
- fire 관련 컨테이너 삭제.

```bash
docker rm -f fire-db fire-project-backend-1 fire-project-db-1
```

---

## 14. cryptography 설치 및 반영
### 목적
- MySQL 인증 오류 해결.
### 결과
- DB 연결 정상.

```bash
pip install cryptography
pip freeze > requirements.txt
docker compose build --no-cache backend
docker compose up -d
```

---

## 15. init.sql 적용
### 목적
- DB 스키마 반영.
### 결과
- 테이블 생성 확인.

```bash
docker compose exec -T db mysql -uroot -proot fire_db < backend/db/init/001_init.sql
docker compose exec -T db mysql -uroot -proot fire_db -e "SHOW TABLES;"
```

---

## 16. 권한 정리
### 목적
- 파일 생성 오류 해결.
### 결과
- 소유권 정상화.

```bash
sudo chown -R ubuntu:ubuntu ~/Projects/fire-project
```

---

## 17. DB 함수 직접 검증
### 목적
- 컨테이너 내부 DB 확인.
### 결과
- ping_db 정상 실행.

```bash
docker compose exec backend python -c "from app.db import ping_db; print(ping_db())"
```

---

## 18. API 검증 – Health
### 목적
- 헬스체크 확인.
### 결과
- 정상 응답.

```bash
curl http://localhost:8000/api/health
curl http://localhost:8000/api/health/db
```

---

## 19. API 검증 – CCTV
### 목적
- CCTV API 검증.
### 결과
- CRUD 정상.

```bash
curl http://localhost:8000/cctv
```

---

## 20. API 검증 – Events
### 목적
- 이벤트 파이프라인 검증.
### 결과
- event / event_box 저장 확인.

```bash
curl http://localhost:8000/events
```

---

## 21. backend-dev 기동 및 분리 운용 검증
### 목적
- 운영/실험 환경 분리 확인.
### 결과
- db / backend-dev 정상 기동.

```bash
docker compose up -d db backend-dev
docker compose ps
```

---

## 22. backend-dev Health API 검증
### 목적
- 개발 서버 헬스체크 확인.
### 결과
- 8001 포트 정상 응답.

```bash
curl http://localhost:8001/api/health
curl http://localhost:8001/api/health/db
```

---

## 23. API 성공 응답 계약 검증
### 목적
- ok + data 응답 구조 확인.
### 결과
- data=null 반환 확인.

```bash
curl http://localhost:8001/api/health
curl http://localhost:8001/api/health/db
```

---

## 24. API 실패 응답 계약 검증 (404)
### 목적
- 실패 응답 표준 포맷 확인.
### 결과
- NOT_FOUND 표준 응답 확인.

```bash
curl -X DELETE http://localhost:8001/cctv/999999
```

---

## 25. CCTV 슬롯 중복 에러 검증
### 목적
- UNIQUE 슬롯 정책 확인.
### 결과
- CCTV_SLOT_CONFLICT 반환 확인.

```bash
curl -X POST http://localhost:8001/cctv -H 'Content-Type: application/json' -d '{"group_no":1,"cctv_index":1,"device_id":"dev-test","status":"ONLINE","is_primary":0}'
```

---

## 26. 이벤트 입력 검증 에러 확인
### 목적
- ValidationError 표준 응답 확인.
### 결과
- VALIDATION_ERROR 반환 확인.

```bash
curl -X POST http://localhost:8001/events -H 'Content-Type: application/json' -d '{}'
```

---

## 27. 이벤트 생성 시 CCTV 미존재 에러 검증
### 목적
- CCTV 존재 여부 검증.
### 결과
- CCTV_NOT_FOUND 반환 확인.

```bash
curl -X POST http://localhost:8001/events -H 'Content-Type: application/json' -d '{"cctv_id":999999,"level":1,"event_type":"SMOKE","detected_at":"2025-12-20T09:00:00","boxes":[]}'
```

---

## 28. CCTV 등록 성공 응답 구조 검증
### 목적
- POST /cctv 성공 응답 확인.
### 결과
- data.item 반환 확인.

```bash
curl -X POST http://localhost:8001/cctv -H 'Content-Type: application/json' -d '{"group_no":1,"cctv_index":2,"device_id":"dev-test-2","status":"ONLINE","is_primary":0}'
```

---

## 29. 이벤트 생성 성공 응답 구조 검증
### 목적
- POST /events 성공 응답 확인.
### 결과
- data.event_id, data.event_code 반환 확인.

```bash
curl -X POST http://localhost:8001/events -H 'Content-Type: application/json' -d '{"cctv_id":7,"level":1,"event_type":"SMOKE","detected_at":"2025-12-20T09:05:00","boxes":[]}'
```

---

## 30. 목록 API 응답 구조 통합 검증
### 목적
- GET 목록 API 응답 구조 통일 확인.
### 결과
- CCTV / Events 목록 data(count, items) 확인.

```bash
curl http://localhost:8001/cctv
curl http://localhost:8001/events
```

---

## 31. AI 전용 가상환경(.venv-ai) 생성
### 목적
- Backend 환경과 분리된 AI 추론 전용 환경 구성.
### 결과
- .venv-ai 생성 및 활성화.

```bash
cd ~/Projects/fire-project
python3 -m venv .venv-ai
source .venv-ai/bin/activate
```

---

## 32. PyTorch CUDA 12.8 (cu128) 설치
### 목적
- RTX 5060(sm_120) GPU 대응 PyTorch 구성.
### 결과
- torch 2.9.1+cu128 설치 완료.

```bash
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.get_device_capability())"
```

---

## 33. Ultralytics 설치
### 목적
- YOLO 추론 라이브러리 준비.
### 결과
- ultralytics 정상 설치.

```bash
pip install ultralytics
python -c "import ultralytics; print(ultralytics.__version__)"
```

---

## 34. YOLO 설정 디렉토리 고정
### 목적
- 설정 파일 권한 이슈 방지.
### 결과
- 프로젝트 내부 설정 디렉토리 사용.

```bash
export YOLO_CONFIG_DIR=~/Projects/fire-project/.ultralytics
```

---

## 35. GPU 인식 및 드라이버 확인
### 목적
- WSL GPU 연동 상태 확인.
### 결과
- RTX 5060 인식 확인.

```bash
nvidia-smi
```

---

## 36. AI 추론 → backend-dev 이벤트 전송 검증
### 목적
- AI → API → DB E2E 파이프라인 검증.
### 결과
- GPU 추론 후 이벤트 DB 저장 성공.

```bash
python scripts/ai_send_event.py --weights weights/fire4.pt --source videos/test1.mp4 --api http://localhost:8001 --cctv-id 1
curl http://localhost:8001/events?limit=5&offset=0
```

---

## 37. backend-dev 재기동 및 Health 확인
### 목적
- backend-dev 재기동 후 정상 응답을 확인한다.
### 결과
- 8001 포트 /api/health 정상 응답 확인.

```bash
docker compose up -d
docker compose restart backend-dev
curl -s http://localhost:8001/api/health
```

---

## 38. Events API 생성 및 목록 확인
### 목적
- POST /events 생성 및 GET /events 조회 정상 동작을 확인한다.
### 결과
- 이벤트 생성 성공 및 목록 조회에서 생성 이벤트 확인.

```bash
curl -s "http://localhost:8001/events?limit=3&offset=0"
curl -s -X POST "http://localhost:8001/events" -H "Content-Type: application/json" -d '{"cctv_id":1,"level":1,"event_type":"FIRE","detected_at":"2025-12-21T02:00:00"}'
curl -s "http://localhost:8001/events?limit=3&offset=0"
```

---

## 39. Events 중복 방지(활성 NEW 재사용) 동작 검증
### 목적
- 동일 CCTV에서 활성 이벤트(status=NEW)가 있을 때 신규 생성이 발생하지 않음을 확인한다.
### 결과
- 동일 요청 반복 시 event_id가 동일하게 유지됨.

```bash
curl -s -X POST "http://localhost:8001/events" -H "Content-Type: application/json" -d '{"cctv_id":1,"level":1,"event_type":"FIRE","detected_at":"2025-12-21T02:00:00"}'
curl -s -X POST "http://localhost:8001/events" -H "Content-Type: application/json" -d '{"cctv_id":1,"level":1,"event_type":"FIRE","detected_at":"2025-12-21T02:00:00"}'
curl -s "http://localhost:8001/events?limit=5&offset=0"
```

---

## 40. Events level 승격 동작 검증
### 목적
- 활성 이벤트가 있을 때 incoming level이 더 높으면 기존 이벤트 level이 승격되는지 확인한다.
### 결과
- 동일 event_id 유지 상태에서 level이 1에서 2로 변경됨.

```bash
docker compose restart backend-dev
curl -s http://localhost:8001/api/health
curl -s "http://localhost:8001/events?limit=1&offset=0"
curl -s -X POST "http://localhost:8001/events" -H "Content-Type: application/json" -d '{"cctv_id":1,"level":2,"event_type":"FIRE","detected_at":"2025-12-21T02:00:01"}'
curl -s "http://localhost:8001/events?limit=1&offset=0"
```

---

## 41. event_action_log 스키마 확인
### 목적
- 액션 로그 테이블 컬럼/제약을 확인한다.
### 결과
- event_action_log CREATE TABLE 출력 확인.

```bash
docker compose exec -T db mysql -uroot -proot fire_db -e "SHOW CREATE TABLE event_action_log\G"
```

---

## 42. Events PROMOTE + RESOLVE 후 action log 적재 확인
### 목적
- PROMOTE/RESOLVE가 event_action_log에 기록되는지 확인한다.
### 결과
- event_action_log에서 PROMOTE/RESOLVE 레코드 조회 확인.

```bash
docker compose restart backend-dev
curl -s -X POST "http://localhost:8001/events" -H "Content-Type: application/json" -d '{"cctv_id":8,"level":2,"event_type":"FIRE","confidence":0.9,"detected_at":"2025-12-22T19:45:00","boxes":[]}'
curl -s -X POST "http://localhost:8001/events/active/resolve?cctv_id=8"
docker compose exec -T db mysql -uroot -proot fire_db -e "SELECT id,event_id,action_type,action_by,created_at,LEFT(detail,120) AS detail FROM event_action_log ORDER BY id DESC LIMIT 10;"
```

---

## 43. 그룹 4x4 그리드 조회 API 검증
### 목적
- group_no 기준 16칸 고정 그리드 응답을 확인한다.
### 결과
- count=16, items[slot 1..16] 반환 확인.

```bash
docker compose restart backend-dev
curl -s "http://localhost:8001/groups/16/grid" | head -c 2000
```

---

## 44. D-2 정책 검증 (NOOP에서도 detected_at/confidence 갱신)
### 목적
- active 상태에서 NOOP/PROMOTED 모두 detected_at/confidence가 업데이트되는지 확인한다.
### 결과
- NOOP 후 active 조회 시 detected_at/confidence 갱신 확인.

```bash
docker compose restart backend-dev
curl -s -X POST "http://localhost:8001/events" -H "Content-Type: application/json" -d '{"cctv_id":8,"level":1,"event_type":"FIRE","confidence":0.1,"detected_at":"2025-12-22T20:00:00","boxes":[]}'
curl -s -X POST "http://localhost:8001/events" -H "Content-Type: application/json" -d '{"cctv_id":8,"level":1,"event_type":"FIRE","confidence":0.2,"detected_at":"2025-12-22T20:00:05","boxes":[]}'
curl -s "http://localhost:8001/events/active?cctv_id=8"
```

---

## 45. D-2 예외 정책 검증 (level 하향 시 detected_at/confidence 유지)
### 목적
- active level=2 상태에서 incoming level=1(NOOP)일 때 detected_at/confidence가 덮이지 않는지 확인한다.
### 결과
- active 조회에서 detected_at/confidence가 기준값 그대로 유지됨.

```bash
curl -s -X POST "http://localhost:8001/events" -H "Content-Type: application/json" -d '{"cctv_id":8,"level":2,"event_type":"FIRE","confidence":0.9,"detected_at":"2025-12-22T20:30:00","boxes":[]}'
curl -s -X POST "http://localhost:8001/events" -H "Content-Type: application/json" -d '{"cctv_id":8,"level":1,"event_type":"FIRE","confidence":0.1,"detected_at":"2025-12-22T20:30:10","boxes":[]}'
curl -s "http://localhost:8001/events/active?cctv_id=8"
```

---

## 46. 그룹 active 이벤트 목록 조회 API 검증
### 목적
- group_no 기준 active 이벤트 목록을 확인한다.
### 결과
- data.count 및 cctv/active_event 구조 반환 확인.

```bash
docker compose restart backend-dev
curl -s "http://localhost:8001/events/active/list?group_no=16" | head -c 2000
```

---

## 47. 이벤트 목록 조회 API 검증 (cctv + event join 구조)
### 목적
- 이벤트 목록 조회에서 cctv + event 결합 구조를 확인한다.
### 결과
- data.items[]에 cctv, event 객체가 포함되어 반환됨.

```bash
curl -s "http://localhost:8001/events?limit=5&offset=0" | head -c 2000
```

---

## 48. 이벤트 상세 조회 + action_logs 조회 API 검증
### 목적
- 단일 이벤트 조회 시 action_logs가 함께 반환되는지 확인한다.
### 결과
- data.item에 cctv/event/action_logs 포함 반환 확인.

```bash
docker compose restart backend-dev
curl -s "http://localhost:8001/events/17?log_limit=20" | head -c 2000
```

---

## 49. Employees API 조회 검증 (SMS 대상 기준 확인)
### 목적
- 직원 목록 및 sms_enabled 상태를 확인한다.
### 결과
- employees 목록과 sms_enabled 값 반환 확인.

```bash
curl -sS http://localhost:8001/api/employees; echo
```

---

## 50. SMS 수동 발송 API 검증 (DRY RUN)
### 목적
- 수동 SMS 발송 DRY RUN 동작을 확인한다.
### 결과
- 실제 발송 없이 대상 계산 결과 반환 확인.

```bash
docker compose restart backend-dev
curl -sS -X POST http://localhost:8001/api/sms/send   -H "Content-Type: application/json"   -d '{"event_id":18,"message":"DRY RUN 테스트","dry_run":true}'; echo
```

---

## 51. SMS 수동 발송 API 검증 (REAL / STUB)
### 목적
- dry_run=false 시 STUB provider 기반 발송 흐름을 확인한다.
### 결과
- enabled 직원 1명 발송 처리 및 provider_items 반환 확인.

```bash
curl -sS -X POST http://localhost:8001/api/sms/send   -H "Content-Type: application/json"   -d '{"event_id":18,"message":"REAL(STUB) 테스트","dry_run":false}'; echo
```

---

## 52. SEND_SMS action log 적재 확인
### 목적
- SMS 발송 시 event_action_log에 로그가 남는지 확인한다.
### 결과
- SEND_SMS 로그 레코드 조회 확인.

```bash
docker compose exec -T db mysql -uroot -proot fire_db -e "
SELECT id, event_id, action_type, created_at, detail
FROM event_action_log
WHERE event_id=18 AND action_type='SEND_SMS'
ORDER BY id DESC
LIMIT 3;
"
```

---

## 53. SEND_SMS 로그 한글 UTF-8 검증
### 목적
- detail JSON 내 한글 문자열 정상 저장 여부를 확인한다.
### 결과
- 김철수 등 한글 이름이 깨지지 않고 출력됨.

```bash
docker compose exec -T db mysql --default-character-set=utf8mb4 -uroot -proot fire_db -e "
SELECT id, detail
FROM event_action_log
WHERE id=14;
"
```

---

## 54. SMS 템플릿 테이블 존재 확인
### 목적
- SMS 템플릿 저장 테이블 후보를 확인한다.
### 결과
- kakao_template 테이블 존재 확인.

```bash
docker compose exec -T db mysql -uroot -proot -D fire_db -e "
SHOW TABLES LIKE '%template%';
SHOW TABLES LIKE '%sms%';
"
```

---

## 55. SMS 템플릿 CRUD 검증
### 목적
- 템플릿 목록/생성/수정/삭제 및 active 필터 동작을 확인한다.
### 결과
- 템플릿 CRUD 및 active=1 필터 정상 동작 확인.

```bash
curl -s "http://localhost:8001/api/sms/templates"
curl -s -X POST "http://localhost:8001/api/sms/templates"   -H "Content-Type: application/json"   -d '{"template_no":9001,"title":"SMS 경고(테스트)","message_format":"[경고] {camera_name} 에서 연기 의심 감지","is_auto_send":false,"active":true}'
curl -s "http://localhost:8001/api/sms/templates?active=1"
curl -s -X PATCH "http://localhost:8001/api/sms/templates/1"   -H "Content-Type: application/json"   -d '{"title":"SMS 경고(테스트-수정)","active":false}'
curl -s -X DELETE "http://localhost:8001/api/sms/templates/1"
curl -s "http://localhost:8001/api/sms/templates"
```

---

## 56. SMS 발송(template_id 적용) 검증
### 목적
- template_id 기반 메시지 적용 및 message_used 반환을 확인한다.
### 결과
- template_id 지정 시 message_used가 템플릿 message_format으로 반환됨.

```bash
docker compose restart backend-dev
curl -s -X POST "http://localhost:8001/api/sms/templates"   -H "Content-Type: application/json"   -d '{"template_no":9002,"title":"SMS 템플릿(발송테스트)","message_format":"[테스트발송] camera={camera_name}","is_auto_send":false,"active":true}'
curl -s -X POST "http://localhost:8001/api/sms/send"   -H "Content-Type: application/json"   -d '{"event_id":1,"template_id":2,"message":"무시될값","dry_run":true}'
```

---

## 57. Events 목록 필터(status/level/cctv_id) 검증
### 목적
- GET /events에서 status, level, cctv_id 필터 동작을 확인한다.
### 결과
- 필터 적용 시 해당 조건에 맞는 이벤트 목록이 반환됨.

```bash
docker compose restart backend-dev
curl -s "http://localhost:8001/events?limit=5&offset=0"
curl -s "http://localhost:8001/events?status=NEW&limit=5&offset=0"
curl -s "http://localhost:8001/events?cctv_id=1&level=2&limit=5&offset=0"
```

---

## 58. backend-dev 재빌드 및 events 라우터 등록 상태 확인
### 목적
- events.py 라우터 정리 후, backend-dev에 라우트가 정상 등록되는지 확인한다.
### 결과
- events 라우트 목록 및 OpenAPI 경로에 /events/active 계열이 포함됨을 확인.

```bash
docker compose up -d --build backend-dev
docker compose exec backend-dev python -c "import app.routers.events as e; print([r.path for r in e.router.routes])"
curl -s http://localhost:8001/openapi.json | grep -E "\"/events/active\"|\"/events/active/list\"|\"/events/active/resolve\""
```

---

## 59. active 이벤트 조회 및 종료(NOOP) 동작 검증
### 목적
- active 조회/종료 API가 이벤트 없음 상태에서 멱등으로 동작하는지 확인한다.
### 결과
- active 조회 item:null 및 active/resolve NOOP 응답 확인.

```bash
curl -s "http://localhost:8001/events/active?cctv_id=1"
curl -s -X POST "http://localhost:8001/events/active/resolve?cctv_id=1"
curl -s "http://localhost:8001/events/active?cctv_id=1"
```

---

## 60. 이벤트 종료 API 멱등 동작 검증 (/events/{event_id}/resolve)
### 목적
- 이벤트 종료 API가 RESOLVED 상태에서 멱등(NOOP)으로 동작하는지 확인한다.
### 결과
- RESOLVED 상태에서 NOOP 응답 및 RESOLVE 로그 조회 확인.

```bash
curl -s -X POST "http://localhost:8001/events/21/resolve"
docker compose exec -T db mysql -uroot -proot fire_db -e "
SELECT id,status FROM event WHERE id=21;
SELECT action_type, detail FROM event_action_log WHERE event_id=21 ORDER BY id DESC LIMIT 5;
"
```

---

---

## 61. SMS 자동 발송(AUTO) 멱등 검증 (level2)
### 목적
- 동일 이벤트(event_id)에 대해 AUTO SEND_SMS가 1회만 기록되는지 확인한다.
### 결과
- 동일 CCTV / 동일 event_id에서 AUTO SEND_SMS 로그가 1건만 유지됨.

```bash
for i in 1 2 3; do
  curl -s -X POST http://localhost:8001/api/events     -H "Content-Type: application/json"     -d '{"cctv_id":1,"level":2,"event_type":"FIRE","detected_at":"2025-01-01T00:00:00"}'
done

docker compose exec -T db mysql -uroot -proot fire_db -e "
SELECT COUNT(*) AS auto_cnt
FROM event_action_log
WHERE event_id=23
  AND action_type='SEND_SMS'
  AND detail LIKE '%\"mode\":\"AUTO\"%';
"
```

---

## 62. SMS 수동 발송(MANUAL) 쿨다운 멱등 검증
### 목적
- 동일 event_id에 대해 MANUAL 발송 요청이 쿨다운 시간 내 중복 기록되지 않음을 확인한다.
### 결과
- 최초 1회만 SEND_SMS 로그 적재, 이후 요청은 MANUAL_COOLDOWN 차단.

```bash
for i in 1 2 3; do
  curl -s -X POST http://localhost:8001/api/sms/send     -H "Content-Type: application/json"     -d '{"event_id":18,"message":"test manual","dry_run":true}'
done

docker compose exec -T db mysql -uroot -proot fire_db -e "
SELECT COUNT(*) AS cnt
FROM event_action_log
WHERE event_id=18
  AND action_type='SEND_SMS'
  AND detail LIKE '%\"mode\":\"MANUAL\"%';
"
```

---

## 63. SMS 안전 환경변수(.env) 고정
### 목적
- 실서버 오발송을 방지하기 위한 기본 안전값을 고정한다.
### 결과
- backend / backend-dev 모두 동일 환경변수 적용 확인.

```bash
cat >> .env <<'EOF'
SMS_PROVIDER=stub
SMS_REAL_ENABLED=0
SMS_DRY_RUN_DEFAULT=1
SMS_AUTO_ENABLED=1
SMS_MANUAL_COOLDOWN_SEC=10
EVENT_END_HOLD_SEC=10
EOF

docker compose up -d --no-deps --force-recreate backend backend-dev
docker compose exec -T backend-dev sh -lc 'env | grep -E "SMS_|EVENT_END_HOLD_SEC"'
```

---

## 64. 세션 종료(HOLD 10s) + SUMMARY 로그 검증
### 목적
- 이벤트 감지 종료 후 HOLD 10초 경과 시 RESOLVE + SUMMARY 로그가 생성되는지 확인한다.
### 결과
- RESOLVE → SUMMARY 순으로 로그 적재 확인.

```bash
curl -s -X POST http://localhost:8001/api/ai/detections   -H "Content-Type: application/json"   -d '{"cctv_id":1,"level":2,"event_type":"FIRE","detected_at":"2025-01-01T00:00:00","boxes":[]}'

docker compose exec -T db mysql -uroot -proot fire_db -e "
SELECT action_type, detail
FROM event_action_log
WHERE event_id=(SELECT id FROM event WHERE cctv_id=1 ORDER BY id DESC LIMIT 1)
ORDER BY id DESC LIMIT 5;
"
```

---

## 65. backend / backend-dev OpenAPI 동기화 검증
### 목적
- 운영/개발 서버의 API 스펙이 동일한지 확인한다.
### 결과
- openapi.json 해시 동일 확인.

```bash
curl -s http://localhost:8001/openapi.json | sha256sum
curl -s http://localhost:8000/openapi.json | sha256sum
```

---

## 66. 현 상태 요약
### 목적
- 현재까지 확정된 시스템 동작을 요약한다.
### 결과
- 이벤트/세션/SMS 멱등 로직이 모두 안정화됨.

```text
- AUTO SEND_SMS: event_id 기준 1회
- MANUAL SEND_SMS: 쿨다운 기반 멱등
- EVENT_END_HOLD_SEC=10 고정
- RESOLVE + SUMMARY 세션 종료 로그 확정
- SMS 기본 정책: stub + dry_run
```

---

## 67. 이벤트 스냅샷 업로드 API 검증
### 목적
- 이벤트에 JPEG 스냅샷을 업로드하고 파일 저장을 확인한다.
### 결과
- data/events/{event_id}/snapshot.jpg 생성 확인.

```bash
python3 - <<'PY'
import base64, pathlib
b64 = (
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wCEAAEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQH/"
    "2wCEAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQH/wAARCAAQABADASIAAhEBAxEB/8QA"
    "FAABAAAAAAAAAAAAAAAAAAAACP/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAMAwEAAhADEAAAAKAAAAAAAP/EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEAAQUCq//EABQRAQAAAAAA"
    "AAAAAAAAAAAAAD/2gAIAQMBAT8Bp//EABQRAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQIBAT8Bp//EABQQAQAAAAAAAAAAAAAAAAAAAAD/2gAIAQEABj8Cp//Z"
)
b64 += "=" * (-len(b64) % 4)
p = pathlib.Path("/tmp/tiny.jpg")
p.write_bytes(base64.b64decode(b64))
print(p, p.stat().st_size)
PY

curl -s -X POST "http://localhost:8001/api/events/26/snapshot"   -F "file=@/tmp/tiny.jpg;type=image/jpeg"
ls -la ~/Projects/fire-project/data/events/26/snapshot.jpg
```

---

## 68. 이벤트 스냅샷 조회 API 검증
### 목적
- 업로드된 스냅샷을 GET으로 다운로드할 수 있는지 확인한다.
### 결과
- image/jpeg 응답 및 파일 내용 정상.

```bash
curl -I "http://localhost:8001/api/events/26/snapshot"
curl -s "http://localhost:8001/api/events/26/snapshot" -o /tmp/out.jpg
file /tmp/out.jpg
ls -la /tmp/out.jpg
```

---

## ⚠️ API 경로 정합성 보정 (중요)

본 문서는 **실제 실행 기록 누적 로그**이므로, 과거 기록은 삭제하지 않는다.
다만 현재 코드 기준의 **공식 API 경로는 아래와 같다.**

### 공식 API Prefix (확정)
- 모든 API는 `/api/*` prefix를 사용한다.

### Health
- GET `/api/health`
- GET `/api/health/db`

### Events
- GET `/api/events`
- GET `/api/events/{event_id}`
- GET `/api/events/{event_id}/snapshot`
- GET `/api/events/{event_id}/clip`
- HEAD `/api/events/{event_id}/snapshot`
- HEAD `/api/events/{event_id}/clip`

> 문서 내에 등장하는 `/health`, `/events/...` 형식은 **과거 단계 기록**이며  
> 현재 동작 기준에서는 `/api/health`, `/api/events/...` 로 해석한다.

---

## ⚠️ backend / backend-dev 사용 기준 (정합성 고정)

- **backend-dev (port 8001)**  
  개발·검증 전용 컨테이너 (`--reload` 활성화)

- **backend (port 8000)**  
  FE 연동 및 이관 대상 컨테이너 (운영 기준)

> 두 컨테이너는 **동일한 FastAPI 코드와 API Contract**를 사용하며  
> **포트만 다르고 기능 차이는 없다.**

---

## 69. WebSocket 이벤트 푸시 채널(WS) 연결 검증
### 목적
- 실시간 이벤트 push 채널이 정상 연결되는지 확인한다.
### 결과
- ws://localhost:8001/api/ws/events 연결 성공 확인.

```bash
pip show websockets | head
python - <<'PY'
import asyncio, websockets
async def main():
    uri="ws://localhost:8001/api/ws/events"
    async with websockets.connect(uri) as ws:
        print("connected")
        await ws.send("ping")
        await asyncio.sleep(1)
        print("ok")
asyncio.run(main())
PY
```

---

## 70. AI Detection → WS 이벤트 수신 검증
### 목적
- AI 인입(/api/ai/detections) 시 WS로 이벤트가 push되는지 확인한다.
### 결과
- EVENT_CREATED / EVENT_RESOLVED 메시지 수신 확인.

```bash
python - <<'PY'
import asyncio, websockets, json
async def main():
    uri="ws://localhost:8001/api/ws/events"
    async with websockets.connect(uri) as ws:
        print("listening...")
        while True:
            msg = await ws.recv()
            try:
                obj = json.loads(msg)
                print("recv json:", obj)
            except Exception:
                print("recv:", msg)
asyncio.run(main())
PY
```

```bash
curl -s -X POST http://localhost:8001/api/ai/detections   -H "Content-Type: application/json"   -d '{
    "cctv_id": 1,
    "level": 1,
    "event_type": "SMOKE",
    "detected_at": "2025-12-24T12:00:00"
  }'
```

---

## 71. MJPEG 스트림 API 응답 검증
### 목적
- FE에서 <img src>로 재생 가능한 MJPEG 응답을 확인한다.
### 결과
- multipart/x-mixed-replace 응답 확인.

```bash
curl -I http://localhost:8001/api/streams/1/1.mjpg
curl -v http://localhost:8001/api/streams/1/1.mjpg --max-time 3
```

---

## 72. 영상 소스 경로(/app/videos) 확인
### 목적
- MJPEG 스트림이 참조하는 mp4 소스가 컨테이너 내부에서 접근 가능한지 확인한다.
### 결과
- /app/videos 내 test.mp4, test1.mp4 존재 확인.

```bash
docker exec -it fire-project-backend-dev-1 ls -la /app/videos
```

---

## 73. MJPEG 스트림 재생 체감 확인(시연 기준)
### 목적
- 시연에서 “실시간처럼” 보이는지 체감 품질을 확인한다.
### 결과
- 영상 재생은 되며, MJPEG 특성상 프레임 드롭/툭툭 끊김 체감이 발생할 수 있음을 확인한다.

```text
- 테스트 영상: /app/videos/test.mp4 (장시간), /app/videos/test1.mp4 (짧은 영상)
- MJPEG는 프레임을 JPEG로 전송하므로 네트워크/인코딩 부하에 따라 체감 끊김이 발생할 수 있음
```

---

## 74. 시연(선택3) – Backend 단계 완료 상태 고정
### 목적
- Backend 시연 필수 요건 충족 여부를 고정 기록한다.
### 결과
- (1) MJPEG 스트림 제공, (2) WS 이벤트 push 제공이 모두 동작함을 확인했다.

```text
- WS: /api/ws/events (이벤트 생성/종료 push 확인)
- MJPEG: /api/streams/{group_no}/{slot_no}.mjpg (브라우저/클라이언트 재생 확인)
- 다음 단계: FE(CCTVView.vue)에서 WS 수신 → 해당 슬롯 모달 자동 오픈 + MJPEG 표시
```

---

## 75. MJPEG 스트림 응답(backend=8000) 검증
### 목적
- backend(8000) 기준 group_no/slot_no 및 mosaic 스트림이 정상 응답하는지 확인한다.
### 결과
- multipart/x-mixed-replace 응답(200 OK) 확인.

```bash
curl -s -D- -o /dev/null "http://localhost:8000/api/streams/2/mosaic.mjpg"
curl -s -D- -o /dev/null "http://localhost:8000/api/streams/2/2.mjpg"
```

---

## 76. 컨테이너 내 시연용 영상 파일 존재 확인(backend)
### 목적
- backend 컨테이너 내부에서 /app/videos 경로에 시연용 mp4가 존재하는지 확인한다.
### 결과
- test.mp4/test1.mp4/test2.mp4 파일 존재 확인.

```bash
docker compose exec backend ls -la /app/videos
```

---

## 77. DB CCTV 단건 조회(group_no, cctv_index) 검증
### 목적
- group_no/cctv_index 기준 DB에 등록된 CCTV가 정상 조회되는지 확인한다.
### 결과
- cctv 단건 조회 결과 출력 확인.

```bash
docker compose exec -T db bash -lc 'MYSQL_PWD=root mysql -uroot fire_db -e "
SELECT id, group_no, cctv_index, device_id, location
FROM cctv
WHERE group_no=2 AND cctv_index=1;
"'
```

---

## 78. CCTV 삭제(CLEARED) 후 재등록(UPSERT) 검증
### 목적
- 삭제 후 동일 슬롯(group_no, cctv_index)에 재등록이 가능한지 확인한다.
### 결과
- DELETE 후 device_id=NULL 상태 확인, POST 재등록 후 동일 id에 값이 채워짐을 확인한다.

```bash
docker compose exec -T db mysql -uroot -proot -e "
USE fire_db;
SELECT id, group_no, cctv_index, device_id, location, status, updated_at
FROM cctv
WHERE group_no=1 AND cctv_index=1
LIMIT 5;
"
```

```bash
curl -s -X DELETE "http://localhost:8001/api/cctv/37"
```

```bash
docker compose exec -T db mysql -uroot -proot -e "
USE fire_db;
SELECT id, group_no, cctv_index, device_id, location, status, updated_at
FROM cctv
WHERE group_no=1 AND cctv_index=1
LIMIT 5;
"
```

```bash
curl -s -X POST "http://localhost:8001/api/cctv"   -H "Content-Type: application/json"   -d '{"group_no":1,"cctv_index":1,"device_id":"test1.mp4","location":"테스트","status":"ONLINE","is_primary":0}'
```

```bash
docker compose exec -T db mysql -uroot -proot -e "
USE fire_db;
SELECT id, group_no, cctv_index, device_id, location, status, updated_at
FROM cctv
WHERE group_no=1 AND cctv_index=1;
"
```

---

## 79. MySQL CLI 한글 출력(utf8mb4) 검증
### 목적
- DB에 저장된 한글(location 등)이 MySQL CLI 출력에서 깨지지 않음을 확인한다.
### 결과
- --default-character-set=utf8mb4 및 SET NAMES utf8mb4 적용 시 정상 출력 확인.

```bash
docker compose exec -T db mysql -uroot -proot -e "
USE fire_db;
SELECT id, location FROM cctv WHERE group_no=1 AND cctv_index=1;
"
```

```bash
docker compose exec -T db mysql --default-character-set=utf8mb4 -uroot -proot -e "
USE fire_db;
SELECT id, location FROM cctv WHERE group_no=1 AND cctv_index=1;
"
```

```bash
docker compose exec -T db mysql -uroot -proot -e "
SET NAMES utf8mb4;
USE fire_db;
SELECT id, location FROM cctv WHERE group_no=1 AND cctv_index=1;
"
```

---

## 80. WS 테스트 브로드캐스트 API 검증 (backend=8000)
### 목적
- WS 이벤트를 수동으로 발생시켜 FE 연동을 검증한다.
### 결과
- backend(8000)에서 WS push 정상 동작 확인.

```bash
curl -sS -X POST "http://localhost:8000/api/ws/test-broadcast"   -H "Content-Type: application/json"   -d '{"type":"EVENT_CREATED","group_no":1,"slot_no":1,"level":1,"event_type":"SMOKE","status":"ACTIVE"}'; echo
```

---

## 81. WS 이벤트 단계별 시퀀스 검증 (CREATED → PROMOTED → RESOLVED)
### 목적
- 이벤트 생성/승격/종료 시 WS 메시지 흐름을 검증한다.
### 결과
- CREATED → PROMOTED → RESOLVED 순서로 수신 확인.

```bash
curl -sS -X POST "http://localhost:8000/api/ws/test-broadcast"   -H "Content-Type: application/json"   -d '{"type":"EVENT_CREATED","group_no":1,"slot_no":1,"level":1,"event_type":"SMOKE","status":"ACTIVE"}'; echo
curl -sS -X POST "http://localhost:8000/api/ws/test-broadcast"   -H "Content-Type: application/json"   -d '{"type":"EVENT_PROMOTED","group_no":1,"slot_no":1,"level":2,"event_type":"FIRE","status":"ACTIVE"}'; echo
curl -sS -X POST "http://localhost:8000/api/ws/test-broadcast"   -H "Content-Type: application/json"   -d '{"type":"EVENT_RESOLVED","group_no":1,"slot_no":1,"level":0,"event_type":"FIRE","status":"RESOLVED"}'; echo
```

---

## 82. WS 기능 backend 이관 후 동작 검증 (backend-dev=8001 → backend=8000)
### 목적
- backend-dev에서 검증된 WS 기능이 backend(8000)에서도 동일 동작하는지 확인한다.
### 결과
- test-broadcast API 및 WS push가 backend에서도 정상 동작 확인.

```bash
curl -sS -X POST "http://localhost:8001/api/ws/test-broadcast"   -H "Content-Type: application/json"   -d '{"type":"EVENT_CREATED","group_no":1,"slot_no":1,"level":1,"event_type":"SMOKE","status":"ACTIVE"}'; echo
curl -sS -X POST "http://localhost:8000/api/ws/test-broadcast"   -H "Content-Type: application/json"   -d '{"type":"EVENT_CREATED","group_no":1,"slot_no":1,"level":1,"event_type":"SMOKE","status":"ACTIVE"}'; echo
```

---

## 83. CCTV 목록 조회(group_no 기준) 및 id 확인
### 목적
- group_no 기준 CCTV 목록이 정상 반환되고, 슬롯(cctv_index)별 id를 확인한다.
### 결과
- data.count 및 items[].id 확인.

```bash
curl -s "http://localhost:8001/api/cctv?group_no=1&limit=50" | head -c 2000
```

---

## 84. AI Detection 인입 시 cctv_id는 CCTV row id를 사용함을 검증
### 목적
- /api/ai/detections에서 cctv_id가 슬롯 번호가 아닌 DB cctv.id임을 확인한다.
### 결과
- cctv_id 미존재 시 CCTV_NOT_FOUND, 존재 시 ok:true 반환 확인.

```bash
CCTV_ID=1
curl -s -X POST "http://localhost:8001/api/ai/detections"   -H "Content-Type: application/json"   -d "{
    \"cctv_id\": ${CCTV_ID},
    \"level\": 1,
    \"event_type\": \"SMOKE\",
    \"detected_at\": \"2025-12-29T20:55:00\",
    \"confidence\": 0.88,
    \"boxes\": [
      {\"x1\": 50, \"y1\": 40, \"x2\": 300, \"y2\": 220, \"label\": \"SMOKE\", \"score\": 0.88}
    ]
  }"
```

```bash
CCTV_ID=37
curl -s -X POST "http://localhost:8001/api/ai/detections"   -H "Content-Type: application/json"   -d "{
    \"cctv_id\": ${CCTV_ID},
    \"level\": 1,
    \"event_type\": \"SMOKE\",
    \"detected_at\": \"2025-12-29T20:55:00\",
    \"confidence\": 0.88,
    \"boxes\": [
      {\"x1\": 50, \"y1\": 40, \"x2\": 300, \"y2\": 220, \"label\": \"SMOKE\", \"score\": 0.88}
    ]
  }"
```

---

## 85. WS 테스트 브로드캐스트 API 검증 (backend-dev=8001)
### 목적
- WS 이벤트를 수동으로 발생시켜 FE 연동을 검증한다.
### 결과
- backend-dev(8001)에서 WS push 정상 동작 확인.

```bash
curl -s -X POST "http://localhost:8001/api/ws/test-broadcast"   -H "Content-Type: application/json"   -d '{
    "type": "EVENT_CREATED",
    "group_no": 1,
    "slot_no": 1,
    "cctv_id": 37,
    "event_id": 44,
    "level": 1,
    "event_type": "SMOKE",
    "status": "NEW"
  }'
```

---

## 86. backend-dev 로그에서 스트림/WS/AI 인입 상태 확인
### 목적
- backend-dev에 (1) 스트림 호출, (2) WS 테스트 브로드캐스트, (3) AI 인입 로그가 남는지 확인한다.
### 결과
- GET /api/streams/* 200, POST /api/ws/test-broadcast 200, POST /api/ai/detections 200 확인.

```bash
docker compose logs -f --tail 200 backend-dev
```

---


---

## 2025-12-29 – Backend 검증 명령 누적 (Overlay / Session / Streams)

> 아래 명령은 **정상 동작이 확인된 것만** 누적합니다.

### 1) backend-dev 재빌드/기동
```bash
cd ~/Projects/fire-project
docker compose up -d --build backend-dev
docker compose ps
docker logs --tail 200 fire-project-backend-dev-1
```

### 2) API 헬스체크 / CCTV 목록 확인
```bash
curl -sS -i http://localhost:8001/api/health | head
curl -sS -i "http://localhost:8001/api/cctv?group_no=1&limit=200&offset=0" | head
```

### 3) AI 이벤트(POST /api/ai/detections) 전송 – cctv_id 지정
```bash
python3 scripts/ai_send_event.py \
  --api http://localhost:8001 \
  --cctv-id 38 \
  --post-only \
  --event-type FIRE --level 2 \
  --box "100,80,300,280,FIRE,0.99"
```

### 4) 세션 유지 검증 – 2초 간격 6회(총 12초) 전송 후 NEW 유지 확인
```bash
for i in 1 2 3 4 5 6; do
  python3 scripts/ai_send_event.py \
    --api http://localhost:8001 \
    --cctv-id 38 \
    --post-only \
    --event-type FIRE --level 2 \
    --box "100,80,300,280,FIRE,0.99"
  sleep 2
done

curl -s "http://localhost:8001/api/events/active?cctv_id=38" | python3 -m json.tool
curl -s "http://localhost:8001/api/groups/1/grid" | python3 -m json.tool | head -n 120
```

### 5) Overlay cache(서버 프로세스 기준) 확인
```bash
curl -sS "http://localhost:8001/api/debug/overlay/1/2" | python3 -m json.tool
```

### 6) MJPEG 스트림 응답 확인 (스트림 특성상 timeout + http=200 형태 가능)
```bash
curl -sS --max-time 2 -o /dev/null -w "slot2 http=%{http_code}\n" "http://localhost:8001/api/streams/1/2.mjpg"
curl -sS --max-time 2 -o /dev/null -w "mosaic http=%{http_code}\n" "http://localhost:8001/api/streams/1/mosaic.mjpg"
```

### 7) DB 확인 (event / event_box)
```bash
docker compose exec -T db mysql -uroot -proot fire_db -e \
"SELECT id, cctv_id, status, level, event_type, detected_at, created_at
 FROM event
 WHERE cctv_id=38
 ORDER BY id DESC
 LIMIT 10;"

docker compose exec -T db mysql -uroot -proot fire_db -e \
"SELECT event_id, x1,y1,x2,y2,label,score
 FROM event_box
 WHERE event_id=54
 ORDER BY id DESC
 LIMIT 5;"
```

---

## 2025-12-30 – Storage/파일 저장 상태 점검 & OpenAPI 경로 확인

### (1) 컨테이너 내부 storage 경로 출력
```bash
docker compose exec -T backend python -c "from app.services.storage import get_snapshot_path, get_clip_path; print('snapshot=', get_snapshot_path(59)); print('clip=', get_clip_path(59))"
```

### (2) 실제 파일 존재 여부 점검(event_id=59)
```bash
docker compose exec -T backend sh -lc "ls -la /data/events/59 || true; find /data/events/59 -maxdepth 2 -type f -print || true"
```

### (3) 최근 event 폴더/파일 샘플 체크
```bash
docker compose exec -T backend sh -lc "ls -la /data/events | tail -n 30; find /data/events -maxdepth 3 -type f \( -name snapshot.jpg -o -name clip.mp4 \) | tail -n 30"
```

### (4) meta 파일 내용 확인(원인 단서)
```bash
docker compose exec -T backend sh -lc "echo '--- snapshot.meta.json'; cat /data/events/59/snapshot.meta.json; echo; echo '--- clip.meta.json'; cat /data/events/59/clip.meta.json; echo"
```

### (5) 저장 실패 흔적 로그 grep(있으면 에러/traceback 잡기)
```bash
docker logs --tail 300 fire-project-backend-1 | egrep -i "snapshot|clip|upload|File|error|traceback" || true
docker logs --tail 300 fire-project-backend-dev-1 | egrep -i "snapshot|clip|upload|File|error|traceback" || true
```

### (6) OpenAPI 경로 빠르게 확인
```bash
curl -s http://localhost:8000/openapi.json | python -c "import json,sys; d=json.load(sys.stdin); print('\n'.join(sorted(d.get('paths', {}).keys())[:80]))"
```

### (7) Backend 코드 변경 반영(컨테이너 COPY 구조 → 재빌드 필요)
```bash
docker compose up -d --build backend backend-dev
```

### (8) 컨테이너에 반영된 코드 확인(파일 경로/함수 source 일부 출력)
```bash
docker compose exec -T backend python -c "import inspect; import app.services.sms as s; print(s.__file__); print(inspect.getsource(s.send_sms)[:300])"
docker compose exec -T backend-dev python -c "import inspect; import app.services.sms as s; print(s.__file__); print(inspect.getsource(s.send_sms)[:300])"
```


---

## [2025-12-30] FE 프록시(5173) 경유 API 확인(ChartView 검증)

```bash
# FE dev 서버를 통한 프록시 경유 호출(응답 확인)
curl -i http://localhost:5173/api/events/?limit=1&offset=0
curl -i http://localhost:5173/api/sms/templates

# clip 응답 확인(실파일 존재 이벤트 기준)
curl -i http://localhost:5173/api/events/1/clip | head
curl -I http://localhost:5173/api/events/1/clip
```


## (추가) Streams JPG / Overlay JPG 동작 검증 (backend-dev:8001)

아래는 **실제로 200(JPEG) 응답을 확인한 검증 명령**입니다.

```bash
# RAW 현재 프레임(추론 입력)
curl -s -o /tmp/fr.jpg -w "%{http_code}\n" http://localhost:8001/api/streams/1/1.jpg
file /tmp/fr.jpg

# overlay 포함 1장(디버그/대표 이미지 저장용)
curl -s -o /tmp/ov.jpg -w "%{http_code}\n" http://localhost:8001/api/streams/1/1.overlay.jpg
file /tmp/ov.jpg
```

```bash
# openapi에서 streams 라우트 노출 확인
curl -s http://localhost:8001/openapi.json | rg -n '"/api/streams|/streams' | head -n 50
```

```bash
# 코드 위치 빠른 확인(overlay 관련)
rg -n "overlay\.jpg|overlay\.jpeg|overlay" backend/app | head -n 80
```

- 참고: `jq`가 없으면 `/api/debug/overlay/{group_no}/{slot_no}` JSON 출력 정리는 `python -m json.tool`로 대체할 수 있습니다.

```bash
curl -s http://localhost:8001/api/debug/overlay/1/1 | python -m json.tool | head -n 60
```
---

## SMS 자동 발송 전역 스위치 검증

```bash
curl -s http://localhost:8001/api/settings/sms-auto-enabled

curl -X PATCH http://localhost:8001/api/settings/sms-auto-enabled \
  -H "Content-Type: application/json" \
  -d '{"enabled": false}'

curl -s http://localhost:8001/api/settings/sms-auto-enabled
```

```bash
docker compose exec -T db mysql --default-character-set=utf8mb4 -uroot -proot -e \
"USE fire_db; SELECT * FROM system_setting WHERE `key`='SMS_AUTO_ENABLED'\G"
```

```bash
docker compose exec -T backend-dev python - <<'PY'
from app.db import get_conn
from app.services.sms import auto_send_sms_level2

conn = get_conn()
try:
    with conn.cursor() as cur:
        print(auto_send_sms_level2(cur, event_id=1, reason="test"))
finally:
    conn.close()
PY
```



---

## (추가) 2026-01-04 SMS(솔라피) 발송/로그/템플릿 검증 명령

### 1) backend(8000) 이관/재빌드
```bash
cd ~/Projects/fire-project
docker compose up -d --build backend
```

### 2) (0단계) 이벤트 없는 수동발송 API 호출(backend-dev=8001)
```bash
curl -s -X POST http://localhost:8001/api/sms/manual-send \
  -H "Content-Type: application/json" \
  -d '{"cctv_id":37,"dry_run":true}'
```

### 3) (0단계) 이벤트 없는 수동발송 API 호출(backend=8000)
```bash
curl -s -X POST http://localhost:8000/api/sms/manual-send \
  -H "Content-Type: application/json" \
  -d '{"cctv_id":37,"dry_run":true}'
```

### 4) (선택) 실제 발송 시도(주의: Solapi 잔액 필요)
```bash
curl -s -X POST http://localhost:8000/api/sms/manual-send \
  -H "Content-Type: application/json" \
  -d '{"cctv_id":37,"dry_run":false}'
```

### 5) 최근 전송 로그 확인
```bash
docker compose exec -T db bash -lc "MYSQL_PWD=root mysql -uroot fire_db -e \
  \"SELECT id, event_id, template_id, request_id, send_type FROM kakao_send_log ORDER BY id DESC LIMIT 5;\""
```

### 6) 템플릿(template_no=1,2) 확인
```bash
docker compose exec -T db bash -lc "MYSQL_PWD=root mysql -uroot fire_db -e \
  \"SELECT id, template_no, title, message_format FROM kakao_template WHERE template_no IN (1,2) ORDER BY template_no ASC;\""
```


---

## 2026-01-05 backend-dev 중지 및 8000 단일 시연 점검

### 1) FE/BE 8001 참조 점검(정적 검색)

```bash
cd ~/Projects/fire-project
rg -n "8001|localhost:8001|:8001" -S frontend backend scripts docs docker-compose.yml
```

- 역할: 프로젝트 전체에서 8001 참조가 남아있는지 확인(문서/compose/스크립트 포함)

### 2) FE Vite proxy target 확인

```bash
rg -n "target:\s*'http://localhost:8001'|target:\s*\"http://localhost:8001\"|8001" frontend/vite.config.* frontend/src -S
```

- 역할: FE가 실제로 backend-dev(8001)를 바라보는지 확인  
- 결과(AS-IS): `frontend/vite.config.js`는 target이 `http://localhost:8000` 으로 설정됨

### 3) backend-dev 중지

```bash
docker compose stop backend-dev
docker compose ps
```

- 역할: 시연 기준을 backend(8000)로 단일화(불필요한 8001 컨테이너 중지)

### 4) AI 추론 실행(WSL: python3, backend=8000)

```bash
python3 scripts/ai_send_event_normalized.py \
  --api http://localhost:8000 \
  --source-mode mjpeg \
  --group-no 1 \
  --slots "8" \
  --weights weights/fire4.pt \
  --imgsz 640 \
  --conf 0.20 \
  --every 1 \
  --streak 1 \
  --cooldown-sec 0 \
  --fire-score-min 0.50 \
  --smoke-score-min 0.50 \
  --poll-sleep 0.05 \
  --debug
```

- 역할: snapshot(.jpg) 기반 추론 결과를 `POST /api/ai/detections`로 전송하여 이벤트 세션/overlay/WS 흐름을 구동  
- 주의: 환경에 따라 `python` 대신 `python3`가 필요함
