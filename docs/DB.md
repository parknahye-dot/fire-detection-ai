# Fire Detection System DB Schema (fire_db)

> 기준: `information_schema` 추출 결과(2026-01-05, local docker compose db) 기반 정리  
> 목적: ERD 작성 + GitHub에서 빠르게 조회 가능한 “DB 스키마 레퍼런스”

---

## 1) 객체 목록

### BASE TABLE (10)
- `system_setting` — 시스템 전역 설정 Key/Value
- `users` — 사용자(로그인/프로필)
- `employees` — 직원(SMS 발송 대상 관리)
- `cctv` — CCTV 메타/슬롯 정보(그룹/인덱스/연동코드)
- `kakao_template` — 템플릿(현 프로젝트에선 SMS 템플릿으로도 사용/확장 가능)
- `event` — 감지 이벤트(레벨/타입/상태/감지시각)
- `event_box` — 이벤트별 객체 박스(좌표/라벨/스코어)
- `event_image` — 이벤트 이미지(원본/박스표시 등 경로)
- `event_action_log` — 이벤트 조치 로그(CREATE/SEND/UPDATE 등)
- `kakao_send_log` — 발송 로그(요청ID/결과 JSON 포함)

### VIEW (2)
- `v_event_summary` — event + cctv 조인 요약
- `v_event_timeline` — event_action_log + event 조인 타임라인

---

## 2) 관계(FOREIGN KEY)

- `event.cctv_id` → `cctv.id` (FK: `fk_event_cctv`)
- `event.selected_template_id` → `kakao_template.id` (FK: `fk_event_selected_template`, ON DELETE SET NULL)

- `event_action_log.event_id` → `event.id` (FK: `fk_event_action_event`, ON DELETE CASCADE)
- `event_action_log.action_by` → `users.id` (FK: `fk_event_action_user`, ON DELETE SET NULL)

- `event_box.event_id` → `event.id` (FK: `fk_event_box_event`, ON DELETE CASCADE)
- `event_image.event_id` → `event.id` (FK: `fk_event_image_event`, ON DELETE CASCADE)

- `kakao_send_log.event_id` → `event.id` (FK: `fk_kakao_send_event`, ON DELETE SET NULL)
- `kakao_send_log.template_id` → `kakao_template.id` (FK: `fk_kakao_send_template`, ON DELETE SET NULL)
- `kakao_send_log.user_id` → `users.id` (FK: `fk_kakao_send_user`, ON DELETE SET NULL)

---

## 3) ERD (Mermaid)

```mermaid
erDiagram
  cctv ||--o{ event : fk_event_cctv
  kakao_template ||--o{ event : fk_event_selected_template
  event ||--o{ event_action_log : fk_event_action_event
  users ||--o{ event_action_log : fk_event_action_user
  event ||--o{ event_box : fk_event_box_event
  event ||--o{ event_image : fk_event_image_event
  event ||--o{ kakao_send_log : fk_kakao_send_event
  kakao_template ||--o{ kakao_send_log : fk_kakao_send_template
  users ||--o{ kakao_send_log : fk_kakao_send_user
```

---

## 4) 테이블 상세

> 표기는 `information_schema.columns` 기준(타입/NULL/DEFAULT/EXTRA/KEY) 입니다.

### 4-1) system_setting
- PK: `key`
- Columns
  - `key` varchar(50) NOT NULL (PK)
  - `value` varchar(100) NOT NULL
  - `description` varchar(255) NULL

### 4-2) users
- PK: `id`
- UK: `username`
- Columns
  - `id` bigint NOT NULL AUTO_INCREMENT (PK)
  - `username` varchar(50) NOT NULL (UK)
  - `password_hash` varchar(255) NOT NULL
  - `company_name` varchar(100) NOT NULL
  - `department_name` varchar(100) NOT NULL
  - `phone_number` varchar(20) NULL
  - `created_at` datetime NULL DEFAULT CURRENT_TIMESTAMP
  - `updated_at` datetime NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP

### 4-3) employees
- PK: `id`
- UK: `phone_number` (`uk_employees_phone_number`)
- Columns
  - `id` bigint NOT NULL AUTO_INCREMENT (PK)
  - `name` varchar(50) NOT NULL
  - `phone_number` varchar(20) NOT NULL (UK)
  - `sms_enabled` tinyint(1) NOT NULL DEFAULT 1
  - `department` varchar(100) NULL
  - `position` varchar(100) NULL
  - `created_at` datetime NULL DEFAULT CURRENT_TIMESTAMP
  - `updated_at` datetime NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP

### 4-4) cctv
- PK: `id`
- UK: `(group_no, cctv_index)` (`uk_group_cctv`)
- Columns
  - `id` bigint NOT NULL AUTO_INCREMENT (PK)
  - `group_no` int NOT NULL
  - `cctv_index` int NOT NULL
  - `device_id` varchar(100) NOT NULL
  - `location` varchar(255) NULL
  - `status` varchar(20) NOT NULL DEFAULT 'ONLINE'
  - `is_primary` tinyint(1) NOT NULL DEFAULT 0
  - `created_at` datetime NULL DEFAULT CURRENT_TIMESTAMP
  - `updated_at` datetime NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP

### 4-5) kakao_template
- PK: `id`
- UK: `template_no`
- Columns
  - `id` bigint NOT NULL AUTO_INCREMENT (PK)
  - `template_no` int NOT NULL (UK)
  - `title` varchar(50) NOT NULL
  - `message_format` text NOT NULL
  - `is_auto_send` tinyint(1) NOT NULL DEFAULT 0
  - `active` tinyint(1) NOT NULL DEFAULT 1

### 4-6) event
- PK: `id`
- UK: `event_code`
- FK: `cctv_id` → `cctv.id`
- FK: `selected_template_id` → `kakao_template.id` (nullable)
- Index: `idx_event_cctv`, `idx_event_detected_at`, `idx_event_level`
- Columns
  - `id` bigint NOT NULL AUTO_INCREMENT (PK)
  - `event_code` varchar(50) NOT NULL (UK)
  - `cctv_id` bigint NOT NULL (FK)
  - `level` int NOT NULL
  - `event_type` varchar(20) NOT NULL  (FIRE/SMOKE)
  - `confidence` float NULL
  - `detected_at` datetime NOT NULL
  - `status` varchar(20) NOT NULL DEFAULT 'NEW'
  - `selected_template_id` bigint NULL (FK)
  - `created_at` datetime NULL DEFAULT CURRENT_TIMESTAMP

### 4-7) event_box
- PK: `id`
- FK: `event_id` → `event.id` (ON DELETE CASCADE)
- Columns
  - `id` bigint NOT NULL AUTO_INCREMENT (PK)
  - `event_id` bigint NOT NULL (FK)
  - `x1` int NOT NULL
  - `y1` int NOT NULL
  - `x2` int NOT NULL
  - `y2` int NOT NULL
  - `label` varchar(20) NOT NULL (FIRE/SMOKE)
  - `score` float NOT NULL

### 4-8) event_image
- PK: `id`
- FK: `event_id` → `event.id` (ON DELETE CASCADE)
- Columns
  - `id` bigint NOT NULL AUTO_INCREMENT (PK)
  - `event_id` bigint NOT NULL (FK)
  - `image_type` varchar(20) NOT NULL (RAW/BOXED)
  - `image_path` varchar(255) NOT NULL

### 4-9) event_action_log
- PK: `id`
- FK: `event_id` → `event.id` (ON DELETE CASCADE)
- FK: `action_by` → `users.id` (ON DELETE SET NULL)
- Index: `idx_event_action_event`, `idx_event_action_created`
- Columns
  - `id` bigint NOT NULL AUTO_INCREMENT (PK)
  - `event_id` bigint NOT NULL (FK)
  - `action_type` varchar(50) NOT NULL (CREATE/SEND/UPDATE)
  - `action_by` bigint NULL (FK)
  - `detail` text NULL
  - `created_at` datetime NULL DEFAULT CURRENT_TIMESTAMP

### 4-10) kakao_send_log
- PK: `id`
- FK: `event_id` → `event.id` (ON DELETE SET NULL)
- FK: `template_id` → `kakao_template.id` (ON DELETE SET NULL)
- FK: `user_id` → `users.id` (ON DELETE SET NULL)
- Index: `idx_kakao_send_event`, `idx_kakao_send_sent`
- Columns
  - `id` bigint NOT NULL AUTO_INCREMENT (PK)
  - `event_id` bigint NULL (FK)
  - `template_id` bigint NULL (FK)
  - `user_id` bigint NULL (FK)
  - `send_type` varchar(10) NOT NULL (AUTO/MANUAL)
  - `is_force_send` tinyint(1) NOT NULL DEFAULT 0
  - `sent_at` datetime NULL DEFAULT CURRENT_TIMESTAMP
  - `request_id` varchar(36) NULL  *(API request uuid)*
  - `result_json` json NULL  *(provider result payload)*

---

## 5) 인덱스 요약

### cctv
- PK: `PRIMARY(id)`
- UK: `uk_group_cctv(group_no, cctv_index)`

### employees
- PK: `PRIMARY(id)`
- UK: `uk_employees_phone_number(phone_number)`

### event
- PK: `PRIMARY(id)`
- UK: `event_code(event_code)`
- IDX: `idx_event_cctv(cctv_id)`
- IDX: `idx_event_detected_at(detected_at)`
- IDX: `idx_event_level(level)`
- (FK 인덱스) `fk_event_selected_template(selected_template_id)`

### event_action_log
- PK: `PRIMARY(id)`
- IDX: `idx_event_action_event(event_id)`
- IDX: `idx_event_action_created(created_at)`
- (FK 인덱스) `fk_event_action_user(action_by)`

### event_box
- PK: `PRIMARY(id)`
- (FK 인덱스) `fk_event_box_event(event_id)`

### event_image
- PK: `PRIMARY(id)`
- (FK 인덱스) `fk_event_image_event(event_id)`

### kakao_send_log
- PK: `PRIMARY(id)`
- IDX: `idx_kakao_send_event(event_id)`
- IDX: `idx_kakao_send_sent(sent_at)`
- (FK 인덱스) `fk_kakao_send_template(template_id)`
- (FK 인덱스) `fk_kakao_send_user(user_id)`

### kakao_template
- PK: `PRIMARY(id)`
- UK: `template_no(template_no)`

### system_setting
- PK: `PRIMARY(key)`

### users
- PK: `PRIMARY(id)`
- UK: `username(username)`

---

## 6) VIEW

### v_event_summary
- 정의: `event` + `cctv` 조인, `cctv_name = CONCAT(group_no,'-',cctv_index)`
- 컬럼: `id, event_code, cctv_name, level, event_type, status, detected_at`

### v_event_timeline
- 정의: `event_action_log` + `event` 조인
- 컬럼: `event_code, action_type, detail, created_at`

---

## 7) 스키마 재추출 명령(재현용)

> 참고: MySQL CLI 경고(비밀번호 CLI)는 무시 가능. 필요하면 `MYSQL_PWD` 방식으로 경고를 줄일 수 있습니다.

```bash
# 테이블/뷰 목록
docker compose exec -T db mysql -uroot -proot -e "
SELECT table_type, table_name
FROM information_schema.tables
WHERE table_schema='fire_db'
ORDER BY table_type, table_name;
"

# 컬럼
docker compose exec -T db mysql -uroot -proot -e "
SELECT table_name, ordinal_position, column_name, column_type,
       is_nullable, column_default, extra, column_key, column_comment
FROM information_schema.columns
WHERE table_schema='fire_db'
ORDER BY table_name, ordinal_position;
"

# FK
docker compose exec -T db mysql -uroot -proot -e "
SELECT
  kcu.table_name AS child_table,
  kcu.column_name AS child_col,
  kcu.constraint_name AS fk_name,
  kcu.referenced_table_name AS parent_table,
  kcu.referenced_column_name AS parent_col
FROM information_schema.key_column_usage kcu
WHERE kcu.table_schema='fire_db'
  AND kcu.referenced_table_name IS NOT NULL
ORDER BY child_table, fk_name, child_col;
"

# 인덱스
docker compose exec -T db mysql -uroot -proot -e "
SELECT table_name, index_name, non_unique, seq_in_index, column_name, index_type
FROM information_schema.statistics
WHERE table_schema='fire_db'
ORDER BY table_name, index_name, seq_in_index;
"

# VIEW
docker compose exec -T db mysql -uroot -proot -e "
SELECT table_name, view_definition
FROM information_schema.views
WHERE table_schema='fire_db'
ORDER BY table_name;
"
```

### (참고) SHOW CREATE TABLE 일괄 추출(수정본)
당신 실행에서 파이프/따옴표가 깨진 증상이 있었어서, 아래처럼 **한 번에 덤프**하는 방식이 가장 안전합니다.

```bash
# 1) 스키마만(테이블 정의 + 뷰 포함) 덤프
docker compose exec -T db mysqldump -uroot -proot --no-data --routines --events --triggers fire_db > /tmp/fire_db_schema.sql

# 2) 확인
head -n 60 /tmp/fire_db_schema.sql
```
