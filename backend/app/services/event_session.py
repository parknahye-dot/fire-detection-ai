# backend/app/services/event_session.py
import os
import json
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Optional, List

from app.db import get_conn
from app.services.sms import auto_send_sms_level2
from app.services.ws_events import broadcast_event  # ✅ WS broadcast


# =========================
# Env helpers
# =========================
def _env_int(key: str, default: str = "0") -> int:
    try:
        return int(os.getenv(key, default).strip())
    except Exception:
        return int(default)


def _utcnow() -> datetime:
    return datetime.utcnow()


# =========================
# Session state (in-memory)
# =========================
@dataclass
class CctvSession:
    cctv_id: int
    group_no: int
    cctv_index: int
    last_seen_at: datetime
    active_event_id: int
    active_level: int
    active_event_type: str


_sessions: Dict[int, CctvSession] = {}
_lock = threading.Lock()

_running = False
_thread: Optional[threading.Thread] = None


# =========================
# DB helpers (logs)
# =========================
def _insert_action_log(cur, event_id: int, action_type: str, detail: dict) -> None:
    cur.execute(
        """
        INSERT INTO event_action_log (event_id, action_type, action_by, detail)
        VALUES (%s, %s, %s, %s)
        """,
        (event_id, action_type, None, json.dumps(detail, ensure_ascii=False)),
    )


def _resolve_event(cur, event_id: int, reason: str) -> None:
    # 이미 RESOLVED면 멱등
    cur.execute("SELECT status FROM event WHERE id=%s", (event_id,))
    row = cur.fetchone()
    if not row:
        return
    status = row.get("status") if isinstance(row, dict) else row[0]
    if status == "RESOLVED":
        return

    cur.execute("UPDATE event SET status='RESOLVED' WHERE id=%s", (event_id,))
    _insert_action_log(cur, event_id, "RESOLVE", {"source": "session", "reason": reason})


def _summary_event(cur, event_id: int, payload: dict) -> None:
    # 1) SUMMARY 로그는 기존대로 남김
    _insert_action_log(cur, event_id, "SUMMARY", {"source": "session", **payload})

    # 2) 파일 저장(클립) placeholder(meta) 1회 저장
    # - 파일 저장 실패가 세션 처리(RESOLVE/SUMMARY)를 깨면 안 되므로 예외는 삼킴
    try:
        from app.services.storage import save_clip_meta_if_absent

        hold_sec = _env_int("EVENT_END_HOLD_SEC", "10")

        meta = {
            "source": "session",
            "reason": payload.get("reason", "SESSION_END"),
            "hold_sec": hold_sec,
            "storage_policy": "clip_20s_before_after_extend",
            "note": "placeholder_only_until_clip_input_is_ready",
        }
        save_clip_meta_if_absent(event_id, meta)
    except Exception:
        # 의도: 저장 실패는 운영/시연 안전을 위해 세션 로직에 영향 주지 않음
        pass


# =========================
# Public API
# =========================
def upsert_detection(
    *,
    cctv_id: int,
    level: int,
    event_type: str,
    detected_at: str,
    confidence: Optional[float] = None,
    boxes: Optional[List[dict]] = None,
    source: str = "POST /ai/detections",
) -> dict:
    """
    AI 인입 전용:
    - CCTV 당 active(status='NEW') 1개 유지
    - active 있으면: level 승격(1->2)만 허용 / 아니면 NOOP
    - active 없으면: 신규 CREATE
    - Level2 진입 시: auto_send_sms_level2() 1회만 (sms.py 내부 멱등)
    - 세션 last_seen_at 갱신 (hold=EVENT_END_HOLD_SEC로 종료 판단)
    """
    if boxes is None:
        boxes = []

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("START TRANSACTION")

            # ✅ CCTV 존재 확인 + group_no/cctv_index 확보 (payload/세션용)
            cur.execute(
                "SELECT id, group_no, cctv_index FROM cctv WHERE id=%s FOR UPDATE",
                (cctv_id,),
            )
            cctv_row = cur.fetchone()
            if not cctv_row:
                conn.rollback()
                return {
                    "ok": False,
                    "error": {"code": "CCTV_NOT_FOUND", "message": "cctv not found", "details": {"cctv_id": cctv_id}},
                }

            group_no = int(cctv_row["group_no"] if isinstance(cctv_row, dict) else cctv_row[1])
            cctv_index = int(cctv_row["cctv_index"] if isinstance(cctv_row, dict) else cctv_row[2])

            # 최신 active 1건 lock
            cur.execute(
                """
                SELECT id, level, event_type
                FROM event
                WHERE cctv_id=%s AND status='NEW'
                ORDER BY id DESC
                LIMIT 1
                FOR UPDATE
                """,
                (cctv_id,),
            )
            active = cur.fetchone()

            now = _utcnow()

            if active:
                active_event_id = active["id"] if isinstance(active, dict) else active[0]
                active_level = int(active["level"] if isinstance(active, dict) else active[1])
                active_type = (active["event_type"] if isinstance(active, dict) else active[2]) or event_type

                if level > active_level:
                    # 승격: level만 업데이트
                    cur.execute("UPDATE event SET level=%s WHERE id=%s", (level, active_event_id))
                    _insert_action_log(
                        cur,
                        active_event_id,
                        "PROMOTE",
                        {"source": source, "from_level": active_level, "to_level": level},
                    )

                    if level == 2:
                        auto_send_sms_level2(cur, active_event_id, reason="PROMOTED_TO_LEVEL2")

                    conn.commit()

                    # 🔔 WS broadcast (PROMOTED)
                    try:
                        broadcast_event(
                            {
                                "type": "EVENT_PROMOTED",
                                "group_no": group_no,
                                "slot_no": cctv_index,  # FE 슬롯 번호
                                "cctv_id": cctv_id,
                                "event_id": active_event_id,
                                "from_level": active_level,
                                "to_level": level,
                                "event_type": active_type,
                                "status": "NEW",
                            }
                        )
                    except Exception:
                        pass

                    # 세션 갱신
                    with _lock:
                        _sessions[cctv_id] = CctvSession(
                            cctv_id=cctv_id,
                            group_no=group_no,
                            cctv_index=cctv_index,
                            last_seen_at=now,
                            active_event_id=active_event_id,
                            active_level=level,
                            active_event_type=active_type,
                        )

                    return {
                        "ok": True,
                        "data": {"event_id": active_event_id, "action": "PROMOTED", "level": level, "status": "NEW"},
                    }

                # NOOP
                conn.commit()
                with _lock:
                    _sessions[cctv_id] = CctvSession(
                        cctv_id=cctv_id,
                        group_no=group_no,
                        cctv_index=cctv_index,
                        last_seen_at=now,
                        active_event_id=active_event_id,
                        active_level=active_level,
                        active_event_type=active_type,
                    )
                return {
                    "ok": True,
                    "data": {"event_id": active_event_id, "action": "NOOP", "level": active_level, "status": "NEW"},
                }

            # active 없음 -> CREATE
            import uuid as _uuid

            event_code = str(_uuid.uuid4())
            cur.execute(
                """
                INSERT INTO event (event_code, cctv_id, level, event_type, confidence, detected_at, status)
                VALUES (%s, %s, %s, %s, %s, %s, 'NEW')
                """,
                (event_code, cctv_id, level, event_type, confidence, detected_at.replace("T", " ")),
            )
            event_id = cur.lastrowid

            _insert_action_log(cur, event_id, "CREATE", {"source": source, "level": level, "event_type": event_type})

            # 박스 저장(있으면)
            for b in boxes:
                cur.execute(
                    """
                    INSERT INTO event_box (event_id, x1, y1, x2, y2, label, score)
                    VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """,
                    (
                        event_id,
                        int(b.get("x1", 0)),
                        int(b.get("y1", 0)),
                        int(b.get("x2", 0)),
                        int(b.get("y2", 0)),
                        str(b.get("label", event_type))[:20],
                        float(b.get("score", 0.0)),
                    ),
                )

            if level == 2:
                auto_send_sms_level2(cur, event_id, reason="CREATED_AS_LEVEL2")

            # ✅ 대표 이미지(placeholder meta) 1회 저장 (멱등)
            try:
                from app.services.storage import save_snapshot_meta_if_absent

                save_snapshot_meta_if_absent(
                    event_id,
                    {
                        "source": "session",
                        "reason": "CREATED",
                        "storage_policy": "representative_image_1_placeholder_only",
                        "note": "placeholder_only_until_image_input_is_ready",
                    },
                )
            except Exception:
                # 저장 실패가 이벤트 생성 자체를 깨면 안 됨
                pass

            conn.commit()

            # 🔔 WS broadcast (CREATED)
            try:
                broadcast_event(
                    {
                        "type": "EVENT_CREATED",
                        "group_no": group_no,
                        "slot_no": cctv_index,  # FE 슬롯 번호
                        "cctv_id": cctv_id,
                        "event_id": event_id,
                        "event_code": event_code,
                        "level": level,
                        "event_type": event_type,
                        "status": "NEW",
                    }
                )
            except Exception:
                pass

            with _lock:
                _sessions[cctv_id] = CctvSession(
                    cctv_id=cctv_id,
                    group_no=group_no,
                    cctv_index=cctv_index,
                    last_seen_at=now,
                    active_event_id=event_id,
                    active_level=level,
                    active_event_type=event_type,
                )

            return {
                "ok": True,
                "data": {
                    "event_id": event_id,
                    "event_code": event_code,
                    "action": "CREATED",
                    "level": level,
                    "status": "NEW",
                },
            }

    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass
        return {"ok": False, "error": {"code": "INTERNAL", "message": str(e), "details": {}}}
    finally:
        try:
            conn.close()
        except Exception:
            pass


# =========================
# Background monitor (hold 종료)
# =========================
def _monitor_loop() -> None:
    hold_sec = _env_int("EVENT_END_HOLD_SEC", "10")
    tick = 1

    while _running:
        time.sleep(tick)
        now = _utcnow()

        # 만료 세션 찾기
        expired: List[CctvSession] = []
        with _lock:
            for cctv_id, s in list(_sessions.items()):
                if now - s.last_seen_at >= timedelta(seconds=hold_sec):
                    expired.append(s)
                    # 세션 제거(중복 종료 방지)
                    _sessions.pop(cctv_id, None)

        if not expired:
            continue

        # DB 종료 처리
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("START TRANSACTION")
                for s in expired:
                    _resolve_event(cur, s.active_event_id, reason=f"HOLD_EXPIRED_{hold_sec}s")
                    _summary_event(
                        cur,
                        s.active_event_id,
                        {
                            "reason": "SESSION_END",
                            "hold_sec": hold_sec,
                            "cctv_id": s.cctv_id,
                            "final_level": s.active_level,
                            "final_event_type": s.active_event_type,
                            "storage_policy": {
                                "representative_image": 1,
                                "clip": "20s_before_after_extend",
                            },
                        },
                    )
                conn.commit()

                # 🔔 WS broadcast (RESOLVED)
                for s in expired:
                    try:
                        broadcast_event(
                            {
                                "type": "EVENT_RESOLVED",
                                "group_no": s.group_no,
                                "slot_no": s.cctv_index,
                                "cctv_id": s.cctv_id,
                                "event_id": s.active_event_id,
                                "final_level": s.active_level,
                                "event_type": s.active_event_type,
                                "status": "RESOLVED",
                                "hold_sec": hold_sec,
                            }
                        )
                    except Exception:
                        pass
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
        finally:
            try:
                conn.close()
            except Exception:
                pass


def start_session_monitor() -> None:
    global _running, _thread
    if _running:
        return
    _running = True
    _thread = threading.Thread(target=_monitor_loop, name="event-session-monitor", daemon=True)
    _thread.start()


def stop_session_monitor() -> None:
    global _running
    _running = False
