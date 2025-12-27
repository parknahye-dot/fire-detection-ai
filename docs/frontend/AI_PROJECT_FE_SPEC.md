# AI Project – Frontend Spec (누적 진행 기록)

> 이 문서는 **Frontend(FE) 작업 진행 내용을 시간순으로 누적 기록**합니다.  
> 개념/요구사항 고정은 `docs/frontend/AI_PROJECT_FE_FUNCTIONAL_SPEC.md`를 기준으로 합니다.

---

## 2025-12-27 (FE↔BE 연동: CCTV 스트림 시연 연결)

### 1) FE 코드 반영 위치 확인
- 라우터에서 CCTV 화면이 `frontend/src/view/CCTVView.vue`를 사용함을 확인했습니다.
  - `frontend/src/router/index.js`에서 `CCTVView` import 및 라우팅 매핑 확인

### 2) Vite Proxy 기반 상대경로 고정
- FE는 항상 **상대경로**로 스트림을 요청합니다.
  - `/api/streams/{group}/mosaic.mjpg`
  - `/api/streams/{group}/{slot}.mjpg`

### 3) 스트림 연결 상태 (HTTP)
- FE dev server: `http://localhost:5173/` 200 OK 확인
- 개별 MJPEG(1~12): `http://localhost:5173/api/streams/1/{slot}.mjpg` 모두 200 OK 확인
- 모자이크 MJPEG: `http://localhost:5173/api/streams/1/mosaic.mjpg` 200 OK 확인

### 4) BE(backend) 모자이크 엔드포인트 정상화
- `backend/app/routers/streams.py`에 `GET /api/streams/{group}/mosaic.mjpg` 라우트가 존재하도록 정리 후
  - `http://localhost:8000/api/streams/1/mosaic.mjpg` 200 OK 확인
- 기존에 422(Unprocessable Entity)로 떨어지던 상태에서 복구됨

### 5) AV1 테스트 영상 홀드 처리
- 컨테이너 내부 `/videos/test1_av1.mp4`는 디코딩 이슈 가능성으로 `/videos/_hold/`로 이동 처리

### 6) FE(CCTVView.vue) 화면 구성 변경
- 그리드 화면은 **모자이크 1연결**로 표시
- 모달(상세창)에서만 **개별 스트림 1연결** 사용
- 모달 닫힘 시 `modalSrc`를 비워 스트림 연결을 끊도록 처리(개선 시도)

### 7) 관측된 이슈(AS-IS)
- 모달을 닫은 뒤에도 브라우저(Network 탭)에서 MJPEG 요청이 완전히 정리되지 않고 요청/리소스가 계속 증가하는 현상을 관측했습니다.
- 새로고침 시 증가가 멈추는 현상도 함께 관측했습니다.
- (추측입니다) 일부 브라우저가 MJPEG 연결을 즉시 해제하지 않거나, keep-alive/파이프라인 특성으로 네트워크 표시가 즉시 정리되지 않는 케이스가 있을 수 있습니다.

---

## 현재 파일/경로 (FE)
- FE 문서 디렉토리: `docs/frontend/`
  - `AI_PROJECT_FE_FUNCTIONAL_SPEC.md` (개념 고정)
  - `AI_PROJECT_FE_SPEC.md` (누적 진행)
  - `AI_PROJECT_FE_COMMANDS.md` (검증 명령 누적)
- FE 코드 주요 파일
  - `frontend/src/view/CCTVView.vue`
  - `frontend/src/router/index.js`
