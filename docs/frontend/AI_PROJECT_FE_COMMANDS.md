# AI Project – Frontend Commands (검증된 명령어 누적)

> 이 문서는 **실제로 정상 동작이 확인된 명령어만** 누적 기록합니다.  
> (실패/시도/추측 명령은 제외)

> 참고: FE 연동 검증 과정에서 **Backend/DB 컨테이너 조작이 함께 필요한 경우**가 있어,  
> FE 관점의 “검증 절차”에 포함되는 명령도 같이 기록합니다.

---

## 2025-12-27

### FE Dev Server 동작 확인
```bash
curl -s -o /dev/null -w "%{http_code}
" http://localhost:5173/
```
- 역할: FE dev server(5173) 응답(200) 확인

### FE Proxy 경유 개별 MJPEG(1~12) 200 확인
```bash
for i in $(seq 1 12); do
  echo -n "slot $i: "
  curl -m 1 -s -o /dev/null -w "%{http_code}
" "http://localhost:5173/api/streams/1/$i.mjpg"
done
```
- 역할: Vite proxy(`/api` → backend) 경유 개별 스트림 12개 200 확인

### BE 직접 모자이크 엔드포인트 상태 확인
```bash
curl -m 2 -s -o /dev/null -w "%{http_code}
" "http://localhost:8000/api/streams/1/mosaic.mjpg"
```
- 역할: backend(8000)에서 모자이크 스트림 응답 코드 확인

### FE Proxy 경유 모자이크 엔드포인트 상태 확인
```bash
curl -m 2 -s -o /dev/null -w "%{http_code}
" "http://localhost:5173/api/streams/1/mosaic.mjpg"
```
- 역할: FE proxy 경유 모자이크 스트림 응답 코드 확인

### 컨테이너 내부 AV1 영상 홀드 이동
```bash
docker compose exec backend bash -lc "mkdir -p /videos/_hold && [ -f /videos/test1_av1.mp4 ] && mv /videos/test1_av1.mp4 /videos/_hold/ || true"
```
- 역할: 디코딩 이슈 가능성이 있는 AV1 파일을 홀드 디렉토리로 이동

### backend 재시작(적용 반영)
```bash
docker compose restart backend
```
- 역할: backend 변경 반영/재기동

### backend 빌드+기동(backend만)
```bash
docker compose up -d --build backend
```
- 역할: backend 이미지 빌드 및 백그라운드 기동(변경 반영)

### 실행 상태/로그 확인
```bash
docker compose ps
docker logs --tail 200 fire-project-backend-1
```
- 역할: 컨테이너 상태 및 최근 로그 확인

### 코드/라우팅 위치 탐색
```bash
rg "CCTVView" -n frontend/src
rg -n "websocket|WebSocket|sse|EventSource|text/event-stream|/ws|/events" backend/app
rg -n "include_router|APIRouter\(" backend/app
```
- 역할: FE 라우팅 위치 확인, BE WS 라우터 존재 확인, router include 확인

### docs 디렉토리 구조 확인
```bash
tree docs
ls -la docs/frontend
```
- 역할: 문서 구조 분리(backend/frontend) 반영 확인

---

## 2025-12-28

### DB FK 정책 변경(삭제 가능: ON DELETE SET NULL)
```bash
docker compose exec -T db bash -lc 'MYSQL_PWD=root mysql -uroot fire_db -e "
SELECT
  kcu.CONSTRAINT_NAME,
  kcu.TABLE_NAME,
  kcu.COLUMN_NAME,
  kcu.REFERENCED_TABLE_NAME,
  kcu.REFERENCED_COLUMN_NAME
FROM information_schema.KEY_COLUMN_USAGE kcu
WHERE kcu.TABLE_SCHEMA = DATABASE()
  AND kcu.REFERENCED_TABLE_NAME = '\''cctv'\''
  AND kcu.REFERENCED_COLUMN_NAME = '\''id'\'';
"'
```
- 역할: event.cctv_id → cctv.id FK 존재 확인

```bash
docker compose exec -T db bash -lc 'MYSQL_PWD=root mysql -uroot fire_db -e "
ALTER TABLE event
  MODIFY COLUMN cctv_id BIGINT NULL;

ALTER TABLE event
  DROP FOREIGN KEY fk_event_cctv;

ALTER TABLE event
  ADD CONSTRAINT fk_event_cctv
  FOREIGN KEY (cctv_id) REFERENCES cctv(id)
  ON DELETE SET NULL
  ON UPDATE RESTRICT;
"'
```
- 역할: CCTV 삭제 시 event.cctv_id를 NULL로 만드는 정책 반영(삭제 기능 정상화)

### CCTV 삭제 API 정상 동작 확인
```bash
curl -s -X DELETE "http://localhost:8000/api/cctv/1"
```
- 역할: CCTV 삭제 API 응답(ok) 확인

### 이벤트 FK 반영 확인(삭제된 cctv_id → NULL)
```bash
docker compose exec -T db bash -lc 'MYSQL_PWD=root mysql -uroot fire_db -e "
SELECT
  SUM(cctv_id = 1) AS still_1,
  SUM(cctv_id IS NULL) AS now_null
FROM event;
"'
```
- 역할: 삭제된 cctv_id가 남아있지 않고 NULL 처리되었는지 검증

### CCTV 등록(시연용: device_id에 영상 파일명 사용) + 스트림 200 확인
```bash
curl -s -X POST "http://localhost:8000/api/cctv"   -H "Content-Type: application/json"   -d '{"group_no":2,"cctv_index":1,"device_id":"test2.mp4","location":"2번그룹-1","status":"ONLINE","is_primary":0}'
```
- 역할: group 2 slot 1 등록(시연용 영상 파일명 매핑)

```bash
curl -s -D- -o /dev/null "http://localhost:8000/api/streams/2/1.mjpg"
```
- 역할: 등록된 CCTV 스트림이 200 OK로 응답하는지 확인

### backend 빌드+기동(변경 반영)
```bash
docker compose up -d --build backend
```
- 역할: backend 이미지 재빌드 및 컨테이너 재기동

---

## 2025-12-29

### backend-dev 빌드+기동(검증용: 8001)
```bash
cd ~/Projects/fire-project
docker compose up -d --build backend-dev
docker compose logs -f --tail 100 backend-dev
```
- 역할: backend-dev 컨테이너(8001) 재빌드 및 기동, 로그로 정상 부팅 확인

### backend-dev Health 엔드포인트 확인
```bash
curl -s -o /dev/null -w "%{http_code}
" http://localhost:8001/api/health
curl -s -o /dev/null -w "%{http_code}
" http://localhost:8001/health
```
- 역할: `/api/health` 200 확인, `/health` 404(라우팅 없음) 확인

### OpenAPI에서 스트림/WS 라우트 존재 확인
```bash
curl -s http://localhost:8001/openapi.json | head -n 5
```
- 역할: openapi.json이 200으로 내려오며, paths에 streams/ws 등이 노출되는지 확인

### MJPEG 스트림은 HEAD가 아니라 GET로 검증
```bash
curl -I http://localhost:8001/api/streams/1/1.mjpg
curl -v http://localhost:8001/api/streams/1/1.mjpg -o /dev/null
curl -v http://localhost:8001/api/streams/1/mosaic.mjpg -o /dev/null
```
- 역할: `curl -I`(HEAD)는 405가 될 수 있음(라우트가 GET만 지원) → `curl -v GET`로 200 OK 확인

### DB 기준 CCTV 목록 확인(backend-dev)
```bash
curl -s "http://localhost:8001/api/cctv?group_no=1&limit=50"
```
- 역할: group 1 슬롯들의 DB row(id, device_id, location 등) 확인

### AI 감지 인입(시뮬레이션) – CCTV id는 DB의 cctv.id 사용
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
- 역할: AI 컨테이너 없이도 이벤트 생성/세션 갱신이 되는지 API로 검증(시연용)
- 참고: `cctv_id=1` 같은 “슬롯 번호”가 아니라, `GET /api/cctv`에서 내려온 DB의 `cctv.id`를 사용해야 함

### WS 브로드캐스트 테스트(시연용)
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
- 역할: FE(CCTVView)가 `/api/ws/events`로 연결된 상태에서, WS 수신 및 “모달 자동 오픈” 동작을 검증

### backend-dev 로그에서 호출 트래픽 확인
```bash
docker compose logs -f --tail 200 backend-dev
```
- 역할: streams(200), ai/detections(200), ws/test-broadcast(200) 등의 요청이 실제로 들어오는지 확인

### (증상 확인) 슬롯 삭제 후 재추가 시 “이미 등록됨” 발생 원인 확인
```bash
docker compose exec -T db mysql -uroot -proot -e "
USE fire_db;
SELECT id, group_no, cctv_index, device_id, location, status, updated_at
FROM cctv
WHERE group_no=1 AND cctv_index=1
LIMIT 5;
"
```
- 역할: 삭제 후에도 `(group_no, cctv_index)` 슬롯 row가 남아있는지 확인(슬롯 정체성 유지/재사용 여부 판단)

### (정상 동작 확인) 슬롯 재등록(UPSERT)로 device_id/location/status 갱신
```bash
curl -s -X POST "http://localhost:8001/api/cctv"   -H "Content-Type: application/json"   -d '{"group_no":1,"cctv_index":1,"device_id":"test1.mp4","location":"테스트","status":"ONLINE","is_primary":0}'
```
- 역할: 동일 슬롯에 대해 POST로 재등록 시, 기존 row를 재사용(UPSERT)하여 device_id/location/status 갱신되는지 확인

### (검증) 슬롯 재등록 결과 DB 반영 확인
```bash
docker compose exec -T db mysql -uroot -proot -e "
USE fire_db;
SELECT id, group_no, cctv_index, device_id, location, status, updated_at
FROM cctv
WHERE group_no=1 AND cctv_index=1;
"
```
- 역할: UPSERT 결과가 DB에 반영되었는지 확인

### (한글 출력 깨짐 해결) MySQL CLI 세션 문자셋 지정
```bash
docker compose exec -T db mysql --default-character-set=utf8mb4 -uroot -proot -e "
USE fire_db;
SELECT id, location FROM cctv WHERE group_no=1 AND cctv_index=1;
"
```
- 역할: DB 저장은 정상이나, CLI 세션(character_set_client/results)이 latin1일 때 한글이 ???로 보이는 문제를 회피

```bash
docker compose exec -T db mysql -uroot -proot -e "
SET NAMES utf8mb4;
USE fire_db;
SELECT id, location FROM cctv WHERE group_no=1 AND cctv_index=1;
"
```
- 역할: CLI 세션에서 즉시 문자셋을 utf8mb4로 맞춘 뒤 조회하여 출력 깨짐을 방지

### (참고) 현재 MySQL 세션 문자셋/콜레이션 확인
```bash
docker compose exec -T db mysql -uroot -proot -e "
SHOW VARIABLES LIKE 'character_set_%';
SHOW VARIABLES LIKE 'collation%';
"
```
- 역할: 세션/서버 문자셋 상태 확인(출력 문제 원인 파악)

---


---

## 2025-12-29 – FE 연동 검증 관점 (스트림/overlay 확인 포인트)

- FE는 stream URL을 “요청해서 보여주기” 역할로 최소화한다는 원칙을 유지합니다.
- overlay는 BE에서 렌더링되므로,
  FE에서 overlay가 보이면 **BE overlay cache → streams.py draw**가 정상 동작 중임을 의미합니다.
- BE에서 overlay 상태를 확인할 때는 `GET /api/debug/overlay/{group}/{slot}`을 사용합니다.

---

## 2025-12-30 – ChartView 연동 확인 포인트(Backend API 기준)

### (1) 이벤트 API 존재 확인(OpenAPI)
```bash
curl -s http://localhost:8000/openapi.json | python -c "import json,sys; d=json.load(sys.stdin); print('\n'.join([p for p in sorted(d.get('paths', {}).keys()) if p.startswith('/api/events')][:50]))"
```

### (2) 스냅샷/클립 존재 확인(파일 유무에 따라 200/404)
```bash
curl -I http://localhost:8000/api/events/59/snapshot || true
curl -I http://localhost:8000/api/events/59/clip || true
```

### (3) 템플릿 API 확인
```bash
curl -s http://localhost:8000/api/sms/templates | head -n 50
```


---

## [2025-12-30] ChartView 연동 검증 커맨드 (재현 기록)

```bash
# 이벤트 목록 조회(프록시 경유)
curl -i http://localhost:5173/api/events/?limit=1&offset=0

# SMS 템플릿 조회(프록시 경유)
curl -i http://localhost:5173/api/sms/templates

# 클립(실파일 존재 이벤트 기준) 응답 확인
curl -i http://localhost:5173/api/events/1/clip | head
curl -I http://localhost:5173/api/events/1/clip
```

- `curl -i .../clip | head` 실행 시 대용량 mp4 스트림 특성상 `curl: (23) Failure writing output to destination` 메시지는 출력 대상(터미널) 제한으로 인한 것으로, 서버 응답 자체(HTTP 200 OK)와는 무관합니다.
- `HEAD` 요청이 200 OK이면 FE의 “클립 존재 여부 확인(head)” 로직 기준으로는 클립을 “존재”로 판단합니다.

## 2025-12-31 검증 기록 (추가)

### RAW / Overlay JPG 정상 응답 확인
```bash
curl -s -o /tmp/fr.jpg -w "%{http_code}\n" http://localhost:8001/api/streams/1/1.jpg
file /tmp/fr.jpg

curl -s -o /tmp/ov.jpg -w "%{http_code}\n" http://localhost:8001/api/streams/1/1.overlay.jpg
file /tmp/ov.jpg
```

### OpenAPI 라우트 노출 확인
```bash
curl -s http://localhost:8001/openapi.json | rg -n '"/api/streams|/streams'
```

### 컨테이너 영상 마운트 확인
```bash
docker compose exec backend-dev ls -la /app/videos
```

### AI 전송기(normalized) 실행 확인
```bash
python scripts/ai_send_event_normalized.py   --api http://localhost:8001   --source-mode mjpeg   --group-no 1   --slots "8"   --weights weights/fire4.pt   --imgsz 640   --conf 0.20   --every 1   --streak 1   --cooldown-sec 0   --fire-score-min 0.35   --smoke-score-min 0.45   --poll-sleep 0.05   --debug
```


---

## [2026-01-02] 직원 관리(ProfileView) ↔ BE 연동 검증 명령

### 1) 직원 목록 조회
```bash
curl -s http://localhost:8001/api/employees
```

### 2) 직원 발송 여부 변경(sms_enabled)
```bash
curl -s -X PATCH http://localhost:8001/api/employees/1 \
  -H "Content-Type: application/json" \
  -d '{"sms_enabled": true}'
```

### 3) DB 직접 확인(출력 charset 포함)
```bash
# ⚠️ mysql CLI가 latin1로 떠서 한글이 ???로 보일 수 있음
docker compose exec -T db mysql -uroot -proot -e \
  "USE fire_db; SELECT id,name,phone_number,sms_enabled FROM employees ORDER BY id;"

# ✅ utf8mb4로 지정하면 정상 출력
docker compose exec -T db mysql --default-character-set=utf8mb4 -uroot -proot -e \
  "USE fire_db; SELECT id,name,phone_number,sms_enabled FROM employees ORDER BY id;"
```

### 4) (참고) system_setting 저장/조회(sms-auto-enabled)
```bash
# 조회
curl -s http://localhost:8001/api/settings/sms-auto-enabled

# 저장
curl -s -X PATCH http://localhost:8001/api/settings/sms-auto-enabled \
  -H "Content-Type: application/json" \
  -d '{"enabled": false}'

# DB 확인
docker compose exec -T db mysql -uroot -proot -e \
  "USE fire_db; SELECT * FROM system_setting WHERE \`key\`='SMS_AUTO_ENABLED'\G"
```

### 5) (참고) backend-dev 컨테이너에서 python heredoc 실행 시
```bash
# ❌ -T 없이 실행하면: the input device is not a TTY
docker compose exec backend-dev python - <<'PY'
print("hello")
PY

# ✅ -T 옵션으로 실행
docker compose exec -T backend-dev python - <<'PY'
print("hello")
PY
```

---
## [2026-01-04] FE ↔ BE SMS 발송 정책 변경 반영 (개념 변경 없음)

### 배경
- 0단계(이벤트 없음) SMS 발송 시, FE에서 message를 직접 생성하던 구조 제거
- 템플릿 선택 및 문구 생성은 **Backend에서 강제**하도록 정책 확정

### FE 변경 사항 (확정)
- FE는 **message / template_id를 생성하거나 전달하지 않는다**
- FE는 아래 정보만 전달한다.
  - event 존재 시: `event_id` → `/api/sms/send`
  - event 없음(0단계): `cctv_id` → `/api/sms/manual-send`

### UI 영향
- CCTV 상세 모달의 “전송” 버튼 동작은 유지
- 단계별 표시 문구:
  - 0단계: 이상없음
  - 1단계: 화재의심
  - 2단계: 화재경보
- 실제 SMS 문구는 Backend 템플릿 렌더 결과를 기준으로 함

### 검증 상태
- backend-dev(8001) / backend(8000) 모두에서 API 응답 및 kakao_send_log 적재 확인
- 실발송 실패 케이스는 Solapi 잔액 부족(NotEnoughBalance)로 확인됨 (코드 이슈 아님)

---
---

## [2026-01-05] 정리 메모 (시연 기준 고정)

- FE는 **backend 단일 대상(8000)** 기준으로 시연을 진행한다.
- `backend-dev(8001)`에서 검증된 변경 사항은 모두 backend로 이관 완료 후,
  FE `vite.config.js` proxy target을 `http://localhost:8000`으로 고정한다.
- Electron 패키징 시에도 FE는 상대경로(`/api/*`) 정책을 유지하며,
  실행 시 backend(8000)가 함께 기동되는 구조를 전제로 한다.

(기존 개념/정책 변경 없음, 시연 기준만 고정)
