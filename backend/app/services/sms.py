import os
import json
import requests
from datetime import datetime, timedelta
from typing import Tuple, List, Dict, Any, Protocol, Optional

from app.db import get_conn


# =========================
# 0) Env helpers
# =========================
def _env_bool(key: str, default: str = "0") -> bool:
    return os.getenv(key, default).strip().lower() in ("1", "true", "yes", "y", "on")


def _env_int(key: str, default: str = "0") -> int:
    try:
        return int(os.getenv(key, default).strip())
    except Exception:
        return int(default)

#=========================

def get_system_setting_bool(cur, key: str, default: bool) -> bool:
    """
    system_setting(key,value)에서 bool 값을 읽는다.
    - 없으면 default 반환
    - value: '1','0','true','false','on','off' 등 허용
    """
    cur.execute("SELECT `value` FROM system_setting WHERE `key`=%s LIMIT 1", (key,))
    row = cur.fetchone()
    if not row:
        return bool(default)

    v = row.get("value") if isinstance(row, dict) else row[0]
    return str(v).strip().lower() in ("1", "true", "yes", "y", "on")



# =========================
# 1) Targets (employees)
# =========================
def enabled_sms_targets(cur=None) -> Tuple[List[dict], List[dict]]:
    """
    정책:
    - employees.sms_enabled = 1 인 직원만 발송 대상
    - 자동/수동 공통 사용
    - cur가 주어지면 동일 트랜잭션에서 조회
    """
    own_conn = None
    try:
        if cur is None:
            own_conn = get_conn()
            cur = own_conn.cursor()

        cur.execute(
            """
            SELECT id, name, phone_number, sms_enabled
            FROM employees
            ORDER BY id ASC
            """
        )
        rows = cur.fetchall() or []
        targets_all = rows
        targets_enabled = [r for r in rows if bool(r.get("sms_enabled"))]
        return targets_all, targets_enabled

    finally:
        if own_conn is not None:
            try:
                own_conn.close()
            except Exception:
                pass


# =========================
# 2) Provider Interface
# =========================
class SmsProvider(Protocol):
    name: str

    def send(self, targets: List[dict], message: str) -> Dict[str, Any]:
        """
        Return dict result (must be JSON-serializable)
        - NEVER raise for per-target failures; include them in result items.
        - Can raise only for provider-level fatal errors (e.g., misconfig).
        """
        ...


class StubSmsProvider:
    name = "STUB"

    def send(self, targets: List[dict], message: str) -> Dict[str, Any]:
        sent = 0
        items = []
        for t in targets:
            sent += 1
            items.append(
                {
                    "employee_id": t.get("id"),
                    "name": t.get("name"),
                    "phone_number": t.get("phone_number"),
                    "ok": True,
                    "provider": self.name,
                }
            )
        return {"provider": self.name, "sent": sent, "items": items}


class RealSmsProvider:
    name = "REAL"

    def send(self, targets: List[dict], message: str) -> Dict[str, Any]:
        api_key = os.getenv("SOLAPI_API_KEY", "").strip()
        api_secret = os.getenv("SOLAPI_API_SECRET", "").strip()
        from_number = os.getenv("SOLAPI_FROM", "").strip()

        if not api_key or not api_secret or not from_number:
            raise RuntimeError("SOLAPI env missing: SOLAPI_API_KEY / SOLAPI_API_SECRET / SOLAPI_FROM")

        from solapi import SolapiMessageService
        from solapi.model import RequestMessage

        svc = SolapiMessageService(api_key=api_key, api_secret=api_secret)

        items = []
        sent = 0

        for t in targets:
            to_number = (t.get("phone_number") or "").strip()
            try:
                resp = svc.send(
                    RequestMessage(
                        from_=from_number,
                        to=to_number,
                        text=message,
                    )
                )
                sent += 1
                items.append({
                    "employee_id": t.get("id"),
                    "name": t.get("name"),
                    "phone_number": to_number,
                    "ok": True,
                    "provider": self.name,
                    # 필요하면 group_id만 남기기(과도한 원문 저장은 비추천)
                    "group_id": getattr(getattr(resp, "group_info", None), "group_id", None),
                })
            except Exception as e:
                items.append({
                    "employee_id": t.get("id"),
                    "name": t.get("name"),
                    "phone_number": to_number,
                    "ok": False,
                    "provider": self.name,
                    "error": str(e),
                })

        return {"provider": self.name, "sent": sent, "items": items}


def get_sms_provider() -> SmsProvider:
    """
    Provider 선택 규칙:
    - SMS_PROVIDER=stub|real (기본 stub)
    - 단, SMS_REAL_ENABLED != 1 이면 real 선택이 와도 강제로 stub로 다운그레이드
    """
    provider = os.getenv("SMS_PROVIDER", "stub").strip().lower()
    real_enabled = _env_bool("SMS_REAL_ENABLED", "0")  # 기본 차단

    if provider == "real" and real_enabled:
        return RealSmsProvider()

    return StubSmsProvider()


# =========================
# 3) Logging (attempt only)
# =========================
def insert_sms_action_log(cur, event_id: int, mode: str, result: Dict[str, Any]) -> None:
    """
    mode: 'AUTO' | 'MANUAL'
    result: 로그에 저장할 상세 dict (JSON)

    ✅ 근본 해결:
    - JSON을 공백 없는 compact 형태로 저장(separators)해서
      이후 LIKE/멱등 조건이 흔들리지 않게 만듭니다.
    """
    detail = {"source": "sms", "mode": mode, **(result or {})}
    cur.execute(
        """
        INSERT INTO event_action_log (event_id, action_type, action_by, detail)
        VALUES (%s, %s, %s, %s)
        """,
        (
            event_id,
            "SEND_SMS",
            None,
            json.dumps(detail, ensure_ascii=False, separators=(",", ":")),  # ✅ compact
        ),
    )


def send_sms(
    *,
    cur,
    event_id: int,
    mode: str,  # 'AUTO' | 'MANUAL'
    message: str,
    targets: List[dict],
    dry_run: bool,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    ✅ 단일 진입점:
    - (AUTO/ MANUAL) "실제 발송 시도/드라이런 시도"에 대해서만 1회 로그를 남깁니다.
    - 쿨다운 멱등처럼 '요청 자체를 무시'하는 경우(routers에서 차단)는 여기로 들어오지 않습니다.

    안전 스위치:
    - SMS_PROVIDER=stub|real (기본 stub)
    - SMS_REAL_ENABLED=1 이 아닌 한 REAL 호출 금지
    """
    provider = get_sms_provider()
    provider_name = getattr(provider, "name", "UNKNOWN")
    real_enabled = _env_bool("SMS_REAL_ENABLED", "0")

    result: Dict[str, Any] = {
        "provider": provider_name,
        "mode": mode,
        "dry_run": bool(dry_run),
        "real_enabled": bool(real_enabled),
        "target_count": len(targets),
        "sent": 0,
        "items": [],
    }
    if request_id:
        result["request_id"] = request_id

    try:
        # dry_run이면 절대 발송하지 않음 (대신 로그는 남김)
        if dry_run:
            result.update({"blocked": True, "block_reason": "DRY_RUN"})
            return result

        # provider가 REAL이어도, 안전 스위치가 OFF면 차단
        if provider_name == "REAL" and not real_enabled:
            result.update({"blocked": True, "block_reason": "REAL_DISABLED"})
            return result

        # 실제 provider send
        r = provider.send(targets, message)
        if isinstance(r, dict):
            result.update(r)

        # 최소 필드 보정
        result.setdefault("provider", provider_name)
        result.setdefault("items", [])
        result.setdefault("sent", int(result.get("sent") or 0))
        return result

    except Exception as e:
        # provider-level 예외도 result로 흡수해서 로그 남김
        result.update({"ok": False, "error": str(e)})
        return result

    finally:
        # ✅ 여기로 들어온 건 "시도"이므로 1회 로그 남김
        insert_sms_action_log(cur, event_id, mode, result)

def send_sms_no_event(
    *,
    targets: List[dict],
    message: str,
    dry_run: bool,
    request_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    ✅ 이벤트 없는 발송용(0단계)
    - event_action_log를 절대 건드리지 않음
    - provider/dry_run/real_enabled 정책은 send_sms()와 동일
    """
    provider = get_sms_provider()
    provider_name = getattr(provider, "name", "UNKNOWN")
    real_enabled = _env_bool("SMS_REAL_ENABLED", "0")

    result: Dict[str, Any] = {
        "provider": provider_name,
        "mode": "MANUAL",
        "dry_run": bool(dry_run),
        "real_enabled": bool(real_enabled),
        "target_count": len(targets),
        "sent": 0,
        "items": [],
    }
    if request_id:
        result["request_id"] = request_id

    try:
        if dry_run:
            result.update({"blocked": True, "block_reason": "DRY_RUN"})
            return result

        if provider_name == "REAL" and not real_enabled:
            result.update({"blocked": True, "block_reason": "REAL_DISABLED"})
            return result

        r = provider.send(targets, message)
        if isinstance(r, dict):
            result.update(r)

        result.setdefault("provider", provider_name)
        result.setdefault("items", [])
        result.setdefault("sent", int(result.get("sent") or 0))
        return result

    except Exception as e:
        result.update({"ok": False, "error": str(e)})
        return result

# =========================
# X) Templates (DB: kakao_template)
# =========================
def get_sms_template_by_id(cur, template_id: int) -> Optional[dict]:
    cur.execute(
        """
        SELECT id AS template_id, template_no, title, message_format, is_auto_send, active
        FROM kakao_template
        WHERE id=%s
        LIMIT 1
        """,
        (template_id,),
    )
    return cur.fetchone()


def get_active_template_id_by_no(cur, template_no: int) -> Optional[int]:
    """
    2종 정책:
    - template_no=1 : 경고
    - template_no=2 : 화재
    """
    cur.execute(
        """
        SELECT id
        FROM kakao_template
        WHERE template_no=%s AND active=1
        ORDER BY id DESC
        LIMIT 1
        """,
        (template_no,),
    )
    row = cur.fetchone()
    if not row:
        return None
    return row.get("id") if isinstance(row, dict) else row[0]


def render_sms_template(text: str, vars_map: Dict[str, Any]) -> str:
    """
    {location}, {time}, {severity}, {cctv_name} 치환
    - 값이 없으면 "" 로 치환
    """
    out = text or ""
    for k, v in (vars_map or {}).items():
        out = out.replace("{" + str(k) + "}", "" if v is None else str(v))
    return out


def build_sms_vars_from_event(cur, event_id: int) -> Dict[str, Any]:
    """
    event + cctv 조인해서 템플릿 변수 구성
    - 스키마 근거: event.detected_at, event.level, cctv.location, cctv.group_no, cctv.cctv_index
    - {cctv_name}은 DB에 없어서 조합(추측입니다)
    """
    cur.execute(
        """
        SELECT
          e.id AS event_id,
          e.level,
          e.event_type,
          e.detected_at,
          e.cctv_id,
          c.group_no,
          c.cctv_index,
          c.device_id,
          c.location
        FROM event e
        LEFT JOIN cctv c ON c.id = e.cctv_id
        WHERE e.id=%s
        LIMIT 1
        """,
        (event_id,),
    )
    row = cur.fetchone()
    if not row:
        return {}

    level = row.get("level")
    severity = "경고" if int(level or 0) == 1 else ("화재" if int(level or 0) == 2 else str(level))

    detected_at = row.get("detected_at")
    # datetime -> 문자열 (ISO 비슷하게)
    time_str = detected_at.isoformat(sep=" ", timespec="seconds") if detected_at else ""

    group_no = row.get("group_no")
    cctv_index = row.get("cctv_index")

    # {cctv_name}: DB에 없어서 조합(추측입니다)
    cctv_name = ""
    if group_no is not None and cctv_index is not None:
        cctv_name = f"{group_no}-{cctv_index}"

    return {
        "location": row.get("location") or "",
        "time": time_str,
        "severity": severity,
        "cctv_name": cctv_name,
        # 필요 시 확장 가능(현재 UI 변수에 없는 값들은 기본 미사용)
        "event_type": row.get("event_type") or "",
        "event_id": row.get("event_id") or "",
    }


# =========================
# 4) Idempotency helpers
# =========================
def _like_mode(mode: str) -> str:
    """
    과거(공백 포함 JSON) + 신규(공백 없는 compact JSON) 모두 매칭되도록 느슨하게.
    - 예: {"mode":"AUTO"...} / {"mode": "AUTO"...} 둘 다 잡힘
    """
    m = mode.upper()
    return f'%"mode"%{m}%'


def already_auto_sent(cur, event_id: int) -> bool:
    """
    AUTO SEND_SMS 멱등 체크.
    - detail 텍스트에서 mode=AUTO 탐지 (공백 유무 무관)
    """
    cur.execute(
        """
        SELECT id
        FROM event_action_log
        WHERE event_id=%s
          AND action_type='SEND_SMS'
          AND detail LIKE %s
        ORDER BY id DESC
        LIMIT 1
        """,
        (event_id, _like_mode("AUTO")),
    )
    return cur.fetchone() is not None


def get_last_manual_send_at(cur, event_id: int) -> Optional[datetime]:
    """
    MANUAL 마지막 발송 로그의 created_at 반환.
    - detail 텍스트에서 mode=MANUAL 탐지 (공백 유무 무관)
    """
    cur.execute(
        """
        SELECT created_at
        FROM event_action_log
        WHERE event_id=%s
          AND action_type='SEND_SMS'
          AND detail LIKE %s
        ORDER BY id DESC
        LIMIT 1
        """,
        (event_id, _like_mode("MANUAL")),
    )
    row = cur.fetchone()
    if not row:
        return None
    v = row.get("created_at") if isinstance(row, dict) else row[0]
    return v


def manual_cooldown_blocked(cur, event_id: int, cooldown_sec: int) -> Tuple[bool, int, Optional[datetime]]:
    """
    쿨다운 멱등 판단 (DB가 remaining 계산)
    반환: (blocked, remaining_sec, last_at)
    """
    if cooldown_sec <= 0:
        return False, 0, None

    cur.execute(
        """
        SELECT
          created_at,
          GREATEST(0, %s - TIMESTAMPDIFF(SECOND, created_at, NOW())) AS remaining_sec
        FROM event_action_log
        WHERE event_id=%s
          AND action_type='SEND_SMS'
          AND detail LIKE %s
        ORDER BY id DESC
        LIMIT 1
        """,
        (cooldown_sec, event_id, _like_mode("MANUAL")),
    )
    row = cur.fetchone()
    if not row:
        return False, 0, None

    last_at = row.get("created_at") if isinstance(row, dict) else row[0]
    remaining = row.get("remaining_sec") if isinstance(row, dict) else row[1]

    try:
        remaining_i = int(remaining or 0)
    except Exception:
        remaining_i = 0

    if remaining_i > 0:
        return True, remaining_i, last_at
    return False, 0, last_at




# =========================
# 5) Auto send (level2)
# =========================
def auto_send_sms_level2(cur, event_id: int, reason: str) -> dict:
    """
    Level 2 자동 발송
    - 대상 0명이어도 예외 던지지 않음
    - SMS_AUTO_ENABLED=1일 때만 시도
    - 기본은 dry_run=True 유지(실발송 위험 제거)
    - ✅ 멱등: event_id 기준 AUTO는 1회만 시도
    """
    # ✅ DB(system_setting)가 기준, 없으면 ENV로 fallback
    auto_enabled = get_system_setting_bool(cur, "SMS_AUTO_ENABLED", _env_bool("SMS_AUTO_ENABLED", "1"))

    if not auto_enabled:
        return {"auto_enabled": False, "event_id": event_id, "sent": 0, "reason": reason, "dry_run": True}

    # ✅ AUTO 멱등 가드
    if already_auto_sent(cur, event_id):
        return {
            "auto_enabled": True,
            "event_id": event_id,
            "sent": 0,
            "dry_run": True,
            "blocked": True,
            "block_reason": "ALREADY_AUTO_SENT",
            "reason": reason,
        }

    targets_all, targets_enabled = enabled_sms_targets(cur=cur)

    message = f"[AUTO] Fire alert(level2). reason={reason} event_id={event_id}"
    dry_run = _env_bool("SMS_DRY_RUN_DEFAULT", "1")

    r = send_sms(
        cur=cur,
        event_id=event_id,
        mode="AUTO",
        message=message,
        targets=targets_enabled,
        dry_run=dry_run,
        request_id=None,
    )

    r.update(
        {
            "auto_enabled": True,
            "event_id": event_id,
            "target_total": len(targets_all),
            "target_enabled": len(targets_enabled),
            "skipped_disabled": len(targets_all) - len(targets_enabled),
            "reason": reason,
        }
    )
    return r
