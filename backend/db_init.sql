-- =========================================
-- 🔥 화재감지 시스템 DB 초기화 스크립트 (무결성 강화 수정본)
-- =========================================

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- -----------------------------------------
-- 1. system_setting
-- -----------------------------------------
DROP TABLE IF EXISTS system_setting;
CREATE TABLE system_setting (
  `key` VARCHAR(50) NOT NULL COMMENT '설정 키',
  `value` VARCHAR(100) NOT NULL COMMENT '설정 값',
  `description` VARCHAR(255) DEFAULT NULL COMMENT '설정 설명',
  PRIMARY KEY (`key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='시스템 전역 설정';

INSERT INTO system_setting VALUES
('KAKAO_COOLDOWN_MINUTES', '30', '알림 쿨타임(분)');

-- -----------------------------------------
-- 2. users  (기존 user -> users 로 변경: 충돌/예약어 이슈 회피)
-- -----------------------------------------
DROP TABLE IF EXISTS users;
CREATE TABLE users (
  id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '내부 사용자 인덱스 번호',
  username VARCHAR(50) NOT NULL UNIQUE COMMENT '로그인 ID',
  password_hash VARCHAR(255) NOT NULL COMMENT '비밀번호 해시',
  company_name VARCHAR(100) NOT NULL COMMENT '회사명',
  department_name VARCHAR(100) NOT NULL COMMENT '부서명',
  phone_number VARCHAR(20) DEFAULT NULL COMMENT '연락처',
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '생성 시각',
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '수정 시각'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='사용자';

-- -----------------------------------------
-- 2-1. employees  (SMS 발송 대상 관리)
--  - Backend /api/employees 라우터가 사용하는 테이블
--  - phone_number는 숫자만 저장(01012345678)
--  - sms_enabled=false면 발송 대상에서 완전히 제외(정책 일치)
--  - department/position은 FE(ProfileView)에서 관리하는 필드
-- -----------------------------------------
DROP TABLE IF EXISTS employees;
CREATE TABLE employees (
  id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '직원 ID',
  name VARCHAR(50) NOT NULL COMMENT '직원명',
  phone_number VARCHAR(20) NOT NULL COMMENT '연락처(숫자만)',
  sms_enabled TINYINT(1) NOT NULL DEFAULT 1 COMMENT '발송 여부(1=ON,0=OFF)',
  department VARCHAR(100) DEFAULT NULL COMMENT '부서',
  position VARCHAR(100) DEFAULT NULL COMMENT '직급',
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '생성 시각',
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '수정 시각',
  UNIQUE KEY uk_employees_phone_number (phone_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='직원(문자 발송 대상)';

-- -----------------------------------------
-- 3. cctv
-- -----------------------------------------
DROP TABLE IF EXISTS cctv;
CREATE TABLE cctv (
  id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT 'CCTV 내부 ID',
  group_no INT NOT NULL COMMENT '메인 그룹 번호 (1~16)',
  cctv_index INT NOT NULL COMMENT 'CCTV 인덱스 번호 (1~16)',
  device_id VARCHAR(100) NOT NULL COMMENT '연동 코드',
  location VARCHAR(255) DEFAULT NULL COMMENT '설치 위치',
  status VARCHAR(20) NOT NULL DEFAULT 'ONLINE' COMMENT 'ONLINE / OFFLINE',
  is_primary TINYINT(1) NOT NULL DEFAULT 0 COMMENT '대표 CCTV 여부',
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '생성 시각',
  updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '수정 시각',
  UNIQUE KEY uk_group_cctv (group_no, cctv_index)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='CCTV 정보';

-- -----------------------------------------
-- 4. kakao_template (확장용)
-- -----------------------------------------
DROP TABLE IF EXISTS kakao_template;
CREATE TABLE kakao_template (
  id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '템플릿 ID',
  template_no INT NOT NULL UNIQUE COMMENT '템플릿 번호',
  title VARCHAR(50) NOT NULL COMMENT '제목',
  message_format TEXT NOT NULL COMMENT '메시지 포맷',
  is_auto_send TINYINT(1) NOT NULL DEFAULT 0 COMMENT '자동 발송',
  active TINYINT(1) NOT NULL DEFAULT 1 COMMENT '사용 여부'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='카카오 템플릿';

-- -----------------------------------------
-- 5. event
-- -----------------------------------------
DROP TABLE IF EXISTS event;
CREATE TABLE event (
  id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '이벤트 ID',
  event_code VARCHAR(50) NOT NULL UNIQUE COMMENT '이벤트 코드',
  cctv_id BIGINT NOT NULL COMMENT '발생 CCTV',
  level INT NOT NULL COMMENT '1=경고 / 2=화재',
  event_type VARCHAR(20) NOT NULL COMMENT 'FIRE / SMOKE',
  confidence FLOAT DEFAULT NULL COMMENT 'AI 신뢰도',
  detected_at DATETIME NOT NULL COMMENT '감지 시각',
  status VARCHAR(20) NOT NULL DEFAULT 'NEW' COMMENT 'NEW / CONFIRMED / RESOLVED / FALSE',
  selected_template_id BIGINT DEFAULT NULL COMMENT '선택 템플릿 ID',
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '생성 시각',
  CONSTRAINT fk_event_cctv FOREIGN KEY (cctv_id) REFERENCES cctv(id),
  CONSTRAINT fk_event_selected_template FOREIGN KEY (selected_template_id) REFERENCES kakao_template(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='화재 감지 이벤트';

-- -----------------------------------------
-- 6. event_box
-- -----------------------------------------
DROP TABLE IF EXISTS event_box;
CREATE TABLE event_box (
  id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '객체 박스 ID',
  event_id BIGINT NOT NULL COMMENT '이벤트 ID',
  x1 INT NOT NULL,
  y1 INT NOT NULL,
  x2 INT NOT NULL,
  y2 INT NOT NULL,
  label VARCHAR(20) NOT NULL COMMENT 'FIRE / SMOKE',
  score FLOAT NOT NULL COMMENT '신뢰도',
  CONSTRAINT fk_event_box_event FOREIGN KEY (event_id) REFERENCES event(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 객체 박스';

-- -----------------------------------------
-- 7. event_image
-- -----------------------------------------
DROP TABLE IF EXISTS event_image;
CREATE TABLE event_image (
  id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '이미지 ID',
  event_id BIGINT NOT NULL COMMENT '이벤트 ID',
  image_type VARCHAR(20) NOT NULL COMMENT 'RAW / BOXED',
  image_path VARCHAR(255) NOT NULL COMMENT '이미지 경로',
  CONSTRAINT fk_event_image_event FOREIGN KEY (event_id) REFERENCES event(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='이벤트 이미지';

-- -----------------------------------------
-- 8. event_action_log
-- -----------------------------------------
DROP TABLE IF EXISTS event_action_log;
CREATE TABLE event_action_log (
  id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '조치 로그 ID',
  event_id BIGINT NOT NULL COMMENT '이벤트 ID',
  action_type VARCHAR(50) NOT NULL COMMENT 'CREATE / SEND / UPDATE',
  action_by BIGINT DEFAULT NULL COMMENT '사용자 ID',
  detail TEXT DEFAULT NULL COMMENT '상세 내용',
  created_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '발생 시각',
  CONSTRAINT fk_event_action_event FOREIGN KEY (event_id) REFERENCES event(id) ON DELETE CASCADE,
  CONSTRAINT fk_event_action_user  FOREIGN KEY (action_by) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='이벤트 조치 로그';

-- -----------------------------------------
-- 9. kakao_send_log (확장용)
-- -----------------------------------------
DROP TABLE IF EXISTS kakao_send_log;
CREATE TABLE kakao_send_log (
  id BIGINT AUTO_INCREMENT PRIMARY KEY COMMENT '발송 로그 ID',
  event_id BIGINT DEFAULT NULL COMMENT '이벤트 ID',
  template_id BIGINT DEFAULT NULL COMMENT '템플릿 ID',
  user_id BIGINT DEFAULT NULL COMMENT '사용자 ID',
  send_type VARCHAR(10) NOT NULL COMMENT 'AUTO / MANUAL',
  is_force_send TINYINT(1) NOT NULL DEFAULT 0 COMMENT '강제 발송',
  sent_at DATETIME DEFAULT CURRENT_TIMESTAMP COMMENT '발송 시각',
  CONSTRAINT fk_kakao_send_event    FOREIGN KEY (event_id) REFERENCES event(id) ON DELETE SET NULL,
  CONSTRAINT fk_kakao_send_template FOREIGN KEY (template_id) REFERENCES kakao_template(id) ON DELETE SET NULL,
  CONSTRAINT fk_kakao_send_user     FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='카카오 발송 로그';

SET FOREIGN_KEY_CHECKS = 1;

-- =========================================
-- 📌 인덱스 생성
-- =========================================
CREATE INDEX idx_event_detected_at ON event (detected_at);
CREATE INDEX idx_event_level       ON event (level);
CREATE INDEX idx_event_cctv        ON event (cctv_id);

CREATE INDEX idx_event_action_event   ON event_action_log (event_id);
CREATE INDEX idx_event_action_created ON event_action_log (created_at);

CREATE INDEX idx_kakao_send_event ON kakao_send_log (event_id);
CREATE INDEX idx_kakao_send_sent  ON kakao_send_log (sent_at);

-- =========================================
-- 📌 조회용 VIEW
--  - VIEW 정의에 ORDER BY를 넣지 않음 (조회 시 ORDER BY로 정렬)
-- =========================================
CREATE OR REPLACE VIEW v_event_summary AS
SELECT
  e.id,
  e.event_code,
  CONCAT(c.group_no, '-', c.cctv_index) AS cctv_name,
  e.level,
  e.event_type,
  e.status,
  e.detected_at
FROM event e
JOIN cctv c ON e.cctv_id = c.id;

CREATE OR REPLACE VIEW v_event_timeline AS
SELECT
  e.event_code,
  l.action_type,
  l.detail,
  l.created_at
FROM event_action_log l
JOIN event e ON l.event_id = e.id;

-- =========================================
-- 완료
-- =========================================
