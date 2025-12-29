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
curl -s -X POST "http://localhost:8001/api/cctv" \
  -H "Content-Type: application/json" \
  -d '{"group_no":1,"cctv_index":1,"device_id":"test1.mp4","location":"테스트","status":"ONLINE","is_primary":0}'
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
