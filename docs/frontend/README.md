# AI Project – Frontend (Vue)

이 디렉토리는 **지능형 CCTV 화재 감지 시스템**의 Frontend(FE) 프로젝트입니다.  
Vue 기반 UI로 구성되며, 개발 단계에서는 **Vite dev server + proxy**로 Backend와 연동합니다.

---

## Tech Stack
- Vue 3
- Vite
- vue-router

---

## Dev Server
```bash
cd frontend
npm install
npm run dev
```
- 기본 접속: `http://localhost:5173/`

---

## API 연동 원칙
- FE는 **상대경로만 사용**합니다.
- Vite proxy를 통해 `/api/*` 요청을 backend로 전달합니다.
  - 예: `/api/streams/{group}/mosaic.mjpg`
  - 예: `/api/streams/{group}/{slot}.mjpg`
- WebSocket도 동일하게 proxy 경로를 사용합니다.
  - 예: `ws://localhost:5173/api/ws/events` → backend로 프록시

---

## Backend 접속 대상(개발/검증)
- 기본 원칙: 개발/검증 단계에서는 `backend-dev(8001)`를 사용하고, 검증 완료 후 `backend(8000)`로 이관합니다.
- FE에서 어느 backend로 붙는지는 `frontend/vite.config.js`의 proxy target로 결정됩니다.
  - 예: `target: "http://localhost:8001"` → backend-dev
  - 예: `target: "http://localhost:8000"` → backend

---

## CCTV 스트림(시연) 구성
- 그리드 화면: **모자이크 1연결**
  - `/api/streams/{group}/mosaic.mjpg`
- 상세 모달: **개별 스트림 1연결**
  - `/api/streams/{group}/{slot}.mjpg`

---

## 실시간 이벤트(WS) 수신
- Backend는 이벤트 발생 시 WebSocket으로 push 합니다.
  - WS: `/api/ws/events`
- FE는 WS 메시지를 수신하면 해당 슬롯의 상세 모달을 자동으로 오픈하는 방식으로 시연 동작을 구성합니다.
- 개발 단계에서는 `POST /api/ws/test-broadcast`를 이용해 WS 수신을 검증할 수 있습니다.

---

## CCTVView (표시 데이터의 기준)
- CCTVView는 스트림을 “요청해서 보여주기” 역할로 최소화합니다.
- 슬롯/메타/이벤트 표시는 Backend API를 통해 DB 기준으로 조회하여 표시합니다.
  - 슬롯 메타(위치 등): `GET /api/cctv?group_no={group}`
  - Active 이벤트(유형/단계): `GET /api/events/active/list?group_no={group}`

### 슬롯 수(현재 FE 기준)
- 현재 FE 그리드는 **1그룹 = 12칸(4x3)** 을 사용합니다.
- 스트림/상세 모달도 slot `1..12` 범위를 기준으로 동작합니다.

### 오버레이(박스/라벨) 표시 정책
- 오버레이는 Backend 스트림 프레임에 그려진 결과를 그대로 보여줍니다.
- 표시 내용은 “박스 + 라벨명(FIRE/SMOKE)”만 표시하며, 정확도(confidence/score)는 표시하지 않습니다.

---

## ManageView (CCTV 관리)
- 그룹(1~16) × 슬롯(1~12) 구조로 CCTV를 관리합니다.
- CCTV 번호는 `{group}-{slot}`로 고정(표시 전용)입니다.

### 저장(수정)
- 기존 등록된 CCTV에 대해 **CCTV 위치(location)** 만 수정합니다.
- **CCTV 연동 코드(device_id)** 는 등록 후 수정하지 않습니다(읽기 전용).

### 추가
- 상단 [추가] 버튼 → “CCTV 추가” 모달로 입력 후 등록합니다.
- 시연 환경에서는 **연동 코드(device_id)** 에 영상 파일명(`test.mp4`, `test1.mp4`, `test2.mp4` 등)을 입력하면 해당 영상으로 스트림이 연결됩니다.
- 이미 등록된 슬롯에는 추가할 수 없습니다(삭제 후 추가).

### 삭제
- [삭제] 버튼 클릭 시 “정말로 삭제하시겠습니까?” 확인 모달을 거칩니다.
- 삭제는 슬롯을 비우는 동작(CLEAR)이며, 슬롯 row 자체를 제거하지 않는 정책을 기본으로 합니다.
- 삭제 후 재추가는 동일 슬롯에 대해 POST를 수행하면 UPSERT로 다시 채워지는 방식입니다.

---

## Docs
- `docs/frontend/AI_PROJECT_FE_FUNCTIONAL_SPEC.md` : FE 기능 명세(개념 고정)
- `docs/frontend/AI_PROJECT_FE_SPEC.md` : FE 진행 기록(누적)
- `docs/frontend/AI_PROJECT_FE_COMMANDS.md` : 검증된 명령어(누적)


---

## 2025-12-29 – FE ↔ BE 연동 관점 업데이트 (Overlay)

### Overlay는 FE가 아니라 BE가 렌더링
- FE는 CCTVView에서 MJPEG `<img>`로만 표시합니다.
- 박스/라벨(FIRE/SMOKE 등)은 BE 스트림에서 프레임에 그린 결과가 내려오므로,
  FE는 별도 canvas/overlay 로직이 필요 없습니다.

### 스트림 URL 고정(상대 경로 + Vite proxy)
- 그리드: `/api/streams/{group}/mosaic.mjpg`
- 상세(슬롯): `/api/streams/{group}/{slot}.mjpg`

---

## 2025-12-30 – ChartView(이벤트/클립/템플릿) 연동 메모

- 이벤트:
  - `/api/events/` 목록 → 좌측 리스트
  - `/api/events/{event_id}?log_limit=...` → 우측 상세/로그
- 파일:
  - `/api/events/{event_id}/snapshot` → 리스트 썸네일
  - `/api/events/{event_id}/clip` → 우측 video 재생(존재 확인 후 재생)
- 템플릿:
  - `/api/sms/templates` 기반 CRUD
  - template_no 1=경고, 2=화재 고정


---

## [2025-12-30] ChartView 상태

- ChartView는 이벤트 목록/상세/로그 조회, 스냅샷/클립 표시, SMS 템플릿 편집(저장 시 BE 반영)까지 연결된 상태입니다.
- 스냅샷/클립은 파일이 존재하는 이벤트에 대해서만 표시됩니다(meta-only 이벤트는 미표시가 정상).

## Snapshot 이미지 정책 (추가)

- 이벤트 대표 이미지는 **이벤트 발생 시점의 현재 프레임**을 기준으로 저장된다.
- Backend는 아래 스트림 API를 사용한다.
  - `/api/streams/{group_no}/{slot_no}.overlay.jpg`
  - `/api/streams/{group_no}/{slot_no}.jpg`
- Docker Compose에서 `./videos` → 컨테이너 `/app/videos` 마운트 기준으로
  DB의 `device_id`(파일명)와 스트림이 매핑된다.


---

## 2026-01-02 – ProfileView(직원 관리) BE 연동 메모

- 직원 목록:
  - `GET /api/employees`로 조회하여 ProfileView “직원 경고 발송 목록”에 표시합니다.
  - 응답 필드 매핑: `employee_id → id`, `sms_enabled → enabled`, `phone_number → phone(표시용 포맷)`
- 직원 수정:
  - 수정 모달에서 저장 시 `PATCH /api/employees/{id}` 호출로 `name / phone_number / sms_enabled`를 반영합니다.
  - 목록에서 스위치는 비활성(disabled)로 두고, 모달에서만 변경하는 방식으로 UX를 통일합니다.
- DB 한글 표시 주의:
  - MySQL CLI 기본 charset이 `latin1`이면 조회 결과가 `???`로 보일 수 있습니다.
  - `mysql --default-character-set=utf8mb4`로 실행하면 정상 출력됩니다(데이터 손상 아님).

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
