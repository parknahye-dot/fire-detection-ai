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

## 2025-12-28 (ManageView: CCTV 추가/삭제/저장 연동 및 UX 정리)

### 1) 라벨/입력 정책 정리
- ManageView에서 입력 항목의 의미를 확정했습니다.
  - CCTV 번호: `{group}-{slot}` 고정(읽기 전용)
  - CCTV 위치: DB `cctv.location` 저장(수정 가능)
  - CCTV 연동 코드: DB `cctv.device_id` 저장
    - 등록 후 수정 불가(읽기 전용)
    - 시연에서는 영상 파일명(`test.mp4`, `test1.mp4`, `test2.mp4` 등)을 넣어 스트림을 연결

### 2) “추가”는 모달 기반으로 동작
- 상단 [추가] 버튼 클릭 시 “CCTV 추가” 모달을 띄웁니다.
- 입력값: CCTV 위치, CCTV 연동 코드
- 버튼: 추가 / 취소
- 빈 슬롯에서만 추가 가능(이미 등록된 슬롯이면 모달에서 추가 불가 안내)

### 3) “삭제”는 재확인(Confirm) 모달을 거친다
- [삭제] 클릭 시 “정말로 삭제하시겠습니까?” 확인 모달을 띄웁니다.
- 삭제는 DB DELETE로 슬롯 자체를 비워야 합니다.
- 삭제 대상이 DB에 없으면(빈 슬롯) 삭제 불가 안내를 표시합니다.

### 4) 삭제 실패 원인(AS-IS) 및 정상화
- (AS-IS) `event.cctv_id`가 `cctv.id`를 참조하는 FK 때문에 CCTV 삭제가 실패하는 케이스가 있었습니다.
- DB FK 정책을 `ON DELETE SET NULL`로 변경하여 삭제가 정상 동작하도록 정리했습니다.
  - 삭제 시 기존 event 행의 `cctv_id`는 NULL로 유지됩니다.

### 5) 추가/삭제 후 화면 반영(새로고침 없이)
- 추가/삭제 직후 화면 반영이 새로고침에 의존하는 현상이 있어,
  - FE에서 요청 성공 후 `slotMap` 갱신 및 해당 그룹 목록 재조회(loadGroup)를 수행하는 방식으로 화면 동기화를 강화했습니다.
- 목록 조회는 캐시 영향을 줄이기 위해 `cache: 'no-store'` 및 `_ts` 쿼리를 사용합니다.

---

## 2025-12-29 (CCTVView: DB 기반 메타/이벤트 표시 + WS 검증 + 오버레이 표시 단순화)

### 1) CCTVView 파일 위치 확정
- 실제 사용 파일 경로를 재확인했습니다.
  - `frontend/src/view/CCTVView.vue`

### 2) CCTVView: 모자이크 1연결 + 오버레이 12칸 유지
- 그리드는 `/api/streams/{group}/mosaic.mjpg` 1연결로 표시합니다.
- 클릭 영역만 12칸 오버레이로 분리하여 모달을 오픈합니다.
- 모달은 `/api/streams/{group}/{slot}.mjpg`로 개별 1연결만 사용합니다.

### 3) 슬롯 메타(라벨/위치) 표시를 DB 기준으로 전환(AS-IS)
- CCTVView에서 슬롯 메타를 BE API로 조회하여 표시하는 흐름을 반영했습니다.
  - `GET /api/cctv?group_no={group}&limit=200&offset=0`
- 슬롯별 표시:
  - 위치(location): DB `cctv.location` 값 표시
  - CCTV id: DB `cctv.id` 값 표시(모달에서 확인)

### 4) Active 이벤트(유형/단계) 표시를 DB 기준으로 전환(AS-IS)
- CCTVView에서 “현재 진행중(NEW)” 이벤트만 조회하여 유형/단계를 표시합니다.
  - `GET /api/events/active/list?group_no={group}`
- `/api/events/active?cctv_id=...`에서 item이 null인 경우는,
  - 해당 CCTV의 최신 이벤트가 `RESOLVED` 상태로 전환되어 NEW가 없다는 의미로 관측되었습니다.

### 5) 삭제 후 재추가 불가(“이미 등록됨”) 원인 및 정책 확정
- 삭제 이후에도 `(group_no, cctv_index)` 슬롯 row가 DB에 남아있는 상태를 확인했습니다.
- 슬롯 정체성을 유지하는 정책상,
  - 삭제는 “슬롯 row 제거”가 아니라 **슬롯 row 유지 + 내용 비움(CLEAR)** 로 확정합니다.
- 재추가는 동일 슬롯에 대해 POST를 수행하면 **UPSERT로 device_id/location/status가 갱신**되는 방식으로 동작함을 확인했습니다.

### 6) 한글 출력 “???” 현상(AS-IS)
- DB 저장 자체는 정상으로 확인되었습니다.
- MySQL CLI 세션 문자셋이 `latin1`일 때 조회 결과가 ???로 보일 수 있음을 확인했습니다.
- `--default-character-set=utf8mb4` 또는 `SET NAMES utf8mb4`로 출력이 정상화됨을 확인했습니다.

### 7) (추가) 2025-12-28 기록과 2025-12-29 정책의 관계
- 2025-12-28의 “삭제는 DB DELETE” 표현/검증은 당시 관측/정리 과정에서의 기록입니다.
- 2025-12-29에 “슬롯 정체성 유지 + CLEAR(UPDATE) + UPSERT 재등록” 정책을 확정함에 따라,
  - 최종 동작은 Backend API 스펙(DELETE 동작이 CLEAR인지, 실제 DELETE인지)에 맞춰 FE는 동일 UI 흐름을 유지합니다.
  - FE는 DB 직접 조작이 아니라, **BE API 응답(ok)과 재조회(loadGroup) 결과**를 기준으로 화면을 동기화합니다.

### 8) backend-dev(8001) 기준으로 WS 수신 검증 완료(AS-IS)
- backend-dev는 8001에서 기동됩니다.
- Health는 `/api/health`가 200이며, `/health`는 404로 관측되었습니다.
- `POST /api/ws/test-broadcast`로 payload 송신 시, FE가 `/api/ws/events`에서 수신하여 모달이 자동 오픈되는 동작을 확인했습니다.

### 9) 오버레이(박스/라벨) 표시 단순화 확정
- 오버레이는 “박스 + 라벨명(FIRE/SMOKE)”만 표시하고,
- 정확도(confidence/score)는 표시하지 않는 정책으로 확정했습니다.

---

## 현재 파일/경로 (FE)
- FE 문서 디렉토리: `docs/frontend/`
  - `AI_PROJECT_FE_FUNCTIONAL_SPEC.md` (개념 고정)
  - `AI_PROJECT_FE_SPEC.md` (누적 진행)
  - `AI_PROJECT_FE_COMMANDS.md` (검증 명령 누적)
- FE 코드 주요 파일
  - `frontend/src/view/CCTVView.vue`
  - `frontend/src/view/ManageView.vue`
  - `frontend/src/router/index.js`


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

## Update Log (2025-12-30)

### 1) ChartView(차트 탭) – Backend 연동 기준 확정(현재 구현/연동 포인트)
- 이벤트 목록(좌측 테이블):
  - `GET /api/events/?limit=200&offset=0` (+ 선택적으로 `cctv_id`, 단일 `level`)
  - 응답: `data.items = [{ cctv, event } ...]`
  - FE에서 기간/타입/복수 심각도는 추가 필터링 적용

- 이벤트 상세(우측):
  - `GET /api/events/{event_id}?log_limit=50`
  - 응답: `data.item = { cctv, event, action_logs }`

- 스냅샷/클립:
  - `<img src="/api/events/{event_id}/snapshot">`
  - `<video src="/api/events/{event_id}/clip">`
  - 파일이 없으면 404가 날 수 있으므로, 클립은 `HEAD /api/events/{event_id}/clip`로 존재 확인 후 재생 여부를 결정함.

### 2) SMS 템플릿(하단 템플릿 영역) – Backend API 매핑
- 목록/조회:
  - `GET /api/sms/templates`
- 생성:
  - `POST /api/sms/templates`
- 수정:
  - `PATCH /api/sms/templates/{template_id}`
- FE 정책 매핑:
  - template_no: `1=경고`, `2=화재` 고정
  - 화재(2단계)는 자동 전송 개념이므로 `is_auto_send`를 fire 탭에서 true로 처리

### 3) UI/동작(원복 요구 사항 관련 메모)
- 차트 탭은 기존에 **좌/우 리사이즈**, **하단 템플릿 영역 세로 리사이즈** 같은 UI가 존재했으며,
  디자인/CSS/리사이즈 UX는 기존 코드 수준으로 유지하는 것을 목표로 함.
- Backend 연동 로직을 추가하더라도, 기존 UI(디자인/리사이즈/레이아웃)는 변경하지 않고 유지하는 방향으로 진행.


---

## [2025-12-30] ChartView(차트/이벤트 조회 탭) 완료 상태 반영

### 완료 범위
- ChartView 레이아웃(좌/우 분할) 및 좌/우 리사이즈 UX 유지
- 하단 템플릿 영역 세로 리사이즈 UX 유지
- 이벤트 목록(좌측) → 이벤트 상세/로그(우측) 연동 정상
- 스냅샷/클립 표시를 단일 미디어 영역(1칸)으로 통합
  - 클립이 존재하면 `video` 1개로 표시 (poster로 snapshot 사용)
  - 클립이 없으면 snapshot `img` 1개로 표시
- Snapshot/Clip이 404 또는 파일 미존재(meta-only)여도 화면이 깨지지 않음

### 미디어 표시 정책(확정)
- Snapshot: `/api/events/{event_id}/snapshot`
- Clip: `/api/events/{event_id}/clip`
- meta-only 이벤트 예: `/data/events/59`에 `snapshot.meta.json`, `clip.meta.json`만 존재(placeholder)
  - note에 `placeholder_only_until_*_input_is_ready`가 존재할 수 있음
  - 이 경우 미디어 미표시는 정상 동작

### SMS 템플릿(ChartView 하단 영역)
- 경고 템플릿: template_no=1 (기본 수동 발송 정책)
- 화재 템플릿: template_no=2 (기본 자동 발송 정책)
- ChartView의 “수정/저장” 기능으로 서버(DB)에 반영됩니다.
- 서버에 해당 template_no 레코드가 존재하지 않는 경우:
  - ChartView는 로컬 기본값을 보여주며,
  - “저장” 시 생성(POST) 후 갱신(PATCH) 흐름으로 동작합니다.

### 템플릿 기본 예시(현행 반영)
- 경고(template_no=1):
  ```
  🔥 화재 경고 발생 카메라:
  {location}
  [감지 시간]
  {time}
  [경고 단계]
  {severity}
  확인이 필요합니다.
  ```
- 화재(template_no=2):
  ```
  🔥 화재 감지
  {location}
  {time}
  {cctv_name}
  즉시 조치 바랍니다.
  ```

### 사용 가능한 변수(표시용)
- `{location}` : 카메라 위치
- `{time}` : 첫 감지 시간
- `{severity}` : 경고 단계(경고/화재)
- `{cctv_name}` : 카메라 이름

## 2025-12-31 작업 내역 (추가)

### 스냅샷/오버레이 정합성 변경
- 이벤트 CREATE 시 대표 이미지(snapshot.jpg)는 기존처럼 videos/{device_id}를 다시 열어 프레임을 추출하지 않는다.
- 서버가 이미 제공하는 **현재 프레임**을 그대로 저장한다.
  - 우선 경로: `/api/streams/{group_no}/{slot_no}.overlay.jpg`
  - 폴백 경로: `/api/streams/{group_no}/{slot_no}.jpg`
- 목적:
  - 실시간 화면과 이벤트 상세 이미지 불일치 문제 제거
  - 오버레이(박스) 기준 이미지 보장


---

## [2026-01-02] FE(ProfileView) 직원 관리 ↔ BE(DB) 연동 진행 기록

### 적용된 파일
- `frontend/src/view/ProfileView.vue`
  - 마운트 시 직원 목록을 `/api/employees`로 조회하여 화면에 반영
  - `sms_enabled` → `enabled` 매핑
  - `phone_number(숫자)` → 화면 표시용 하이픈 포맷 적용
- `frontend/src/components/EmployeeEditModal.vue`
  - 저장 시 `/api/employees/{id}` PATCH 호출
  - 응답 `data.item`으로 ProfileView 목록 갱신(emit)

### 검증 결과(실행 로그)
- 직원 목록 조회:
  - `curl -s http://localhost:8001/api/employees` 응답 정상
- 직원 발송 여부 변경:
  - `curl -s -X PATCH http://localhost:8001/api/employees/1 -H "Content-Type: application/json" -d '{"sms_enabled": true}'` → DB 반영 확인
- DB 조회 출력 `???` 문제:
  - `mysql --default-character-set=utf8mb4` 옵션으로 정상 출력 확인(클라이언트 charset 문제)

### 주의(현재 단계)
- 직원 추가/삭제 UI는 아직 더미/로컬 로직이 남아있을 수 있으니,
  “목록 조회/수정 저장”만 BE 연동 완료로 간주합니다.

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
