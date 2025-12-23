# backend/app/services/sms.py
import os
import json
from typing import Tuple, List, Dict, Any

from app.db import get_conn


def enabled_sms_targets(cur=None) -> Tuple[List[dict], List[dict]]:
    """
    정책(B안):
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
        # ✅ Row 타입/키 누락/NULL 대비: get() 사용
        targets_enabled = [r for r in rows if bool(r.get("sms_enabled"))]

        return targets_all, targets_enabled

    finally:
        if own_conn is not None:
            try:
                own_conn.close()
            except Exception:
                pass


def sms_provider_send_stub(targets: List[dict], message: str) -> dict:
    """
    실제 SMS API 대신 Stub 발송 처리.
    - 현재 단계에서는 실패 없이 전부 성공 처리
    - 추후 상용 API 붙일 때 이 함수만 교체하면 됨
    """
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
                "provider": "STUB",
            }
        )

    return {"provider": "STUB", "sent": sent, "items": items}


def insert_sms_action_log(cur, event_id: int, mode: str, result: Dict[str, Any]):
    """
    mode: 'AUTO' | 'MANUAL'
    result: 로그에 저장할 상세 dict
    """
    detail = {"source": "sms", "mode": mode, **(result or {})}
    cur.execute(
        """
        INSERT INTO event_action_log (event_id, action_type, action_by, detail)
        VALUES (%s, %s, %s, %s)
        """,
        (event_id, "SEND_SMS", None, json.dumps(detail, ensure_ascii=False)),
    )


def auto_send_sms_level2(cur, event_id: int, reason: str) -> dict:
    """
    Level 2 자동 발송 (현재는 dry-run)
    - 대상 0명이어도 예외 던지지 않음(이벤트 처리 흐름 보존)
    - 실제 발송/발송로그 DB는 다음 단계에서 확장
    """
    auto_enabled = os.getenv("SMS_AUTO_ENABLED", "1") == "1"
    if not auto_enabled:
        return {"auto_enabled": False, "event_id": event_id, "sent": 0, "reason": reason, "dry_run": True}

    targets_all, targets_enabled = enabled_sms_targets(cur=cur)

    return {
        "auto_enabled": True,
        "event_id": event_id,
        "target_total": len(targets_all),
        "target_enabled": len(targets_enabled),
        "sent": 0,  # dry-run
        "skipped_disabled": len(targets_all) - len(targets_enabled),
        "reason": reason,
        "dry_run": True,  # ✅ 명시
    }
