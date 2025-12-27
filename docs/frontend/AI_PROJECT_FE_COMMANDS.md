# AI Project – Frontend Commands (검증된 명령어 누적)

> 이 문서는 **실제로 정상 동작이 확인된 명령어만** 누적 기록합니다.  
> (실패/시도/추측 명령은 제외)

---

## 2025-12-27

### FE Dev Server 동작 확인
```bash
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5173/
```
- 역할: FE dev server(5173) 응답(200) 확인

### FE Proxy 경유 개별 MJPEG(1~12) 200 확인
```bash
for i in $(seq 1 12); do
  echo -n "slot $i: "
  curl -m 1 -s -o /dev/null -w "%{http_code}\n" "http://localhost:5173/api/streams/1/$i.mjpg"
done
```
- 역할: Vite proxy(`/api` → backend) 경유 개별 스트림 12개 200 확인

### BE 직접 모자이크 엔드포인트 상태 확인
```bash
curl -m 2 -s -o /dev/null -w "%{http_code}\n" "http://localhost:8000/api/streams/1/mosaic.mjpg"
```
- 역할: backend(8000)에서 모자이크 스트림 응답 코드 확인

### FE Proxy 경유 모자이크 엔드포인트 상태 확인
```bash
curl -m 2 -s -o /dev/null -w "%{http_code}\n" "http://localhost:5173/api/streams/1/mosaic.mjpg"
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
