# backend/app/services/event_session.py
import os
import json
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Optional, List, Tuple, Any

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
# ✅ Overlay box cache (in-memory, stream reads this)
# =========================
# key: (group_no, slot_no)
# value: {"ts": float, "event_id": int, "level": int, "event_type": str, "boxes": List[dict]}
#
# ✅ 목표:
# - "AI가 상시 추론 중이 아닐 때"도, 1회 POST로 박스가 바로 사라지지 않게 유지
# - 이벤트 종료 시(clear_overlay_boxes 호출)에는 잔상 제거
#
# ✅ 정책:
# - TTL 기본값을 "EVENT_END_HOLD_SEC + 여유"로 크게 잡는다.
# - TTL은 안전장치(비정상 종료/clear 미호출 대비)로만 사용한다.
#   즉, 정상 경로에서는 clear_overlay_boxes()가 종료 시점에 처리한다.
#
def _now_ts() -> float:
    return time.time()


# TTL 기본값: EVENT_END_HOLD_SEC(기본 10초) + 5초 여유
_DEFAULT_TTL_SEC = float(_env_int("EVENT_END_HOLD_SEC", "10") + 5)

# env로 강제 가능. (예: OVERLAY_BOX_TTL_SEC=60)
# 너무 길게 잡아도 종료 시 clear가 되므로 "정상 종료"에서는 문제 없음.
_BOX_TTL_SEC = float(os.getenv("OVERLAY_BOX_TTL_SEC", str(_DEFAULT_TTL_SEC)))

_BOX_LOCK = threading.Lock()
_BOX_BY_SLOT: Dict[Tuple[int, int], Dict[str, Any]] = {}

def get_overlay_entry(group_no: int, slot_no: int) -> Optional[dict]:
    """
    실행 중인 서버 프로세스 메모리에 있는 overlay entry 원본을 반환.
    (docker exec로 새 python 실행하면 이 값은 절대 못 봅니다.)
    """
    with _BOX_LOCK:
        cur = _BOX_BY_SLOT.get((group_no, slot_no))
        if not cur:
            return None
        # TTL 만료면 None 처리(안전장치)
        try:
            age = _now_ts() - float(cur.get("ts", 0.0))
        except Exception:
            age = 999999.0
        if _BOX_TTL_SEC > 0 and age > _BOX_TTL_SEC:
            return None
        return dict(cur)

def set_overlay_boxes(
    *,
    group_no: int,
    slot_no: int,
    event_id: int,
    level: int,
    event_type: str,
    boxes: List[dict],
) -> None:
    """
    스트림 overlay용 최신 박스 상태를 메모리에 저장.
    - boxes는 AI 인입 payload 기준 (x1,y1,x2,y2,label,score/confidence 등)
    - ✅ AI가 상시 추론이 아니어도 "이벤트가 끝날 때까지" 유지되도록 TTL을 길게 운용.
    """
    if group_no < 1 or group_no > 16:
        return
    if slot_no < 1 or slot_no > 12:
        return

    cleaned: List[dict] = []
    for b in boxes or []:
        try:
            x1 = float(b.get("x1"))
            y1 = float(b.get("y1"))
            x2 = float(b.get("x2"))
            y2 = float(b.get("y2"))
        except Exception:
            continue

        label = b.get("label") or event_type or ""
        score = b.get("score", None)
        if score is None:
            score = b.get("confidence", None)

        cleaned.append(
            {
                "x1": x1,
                "y1": y1,
                "x2": x2,
                "y2": y2,
                "label": str(label)[:20],
                "score": score,
            }
        )

    with _BOX_LOCK:
        _BOX_BY_SLOT[(group_no, slot_no)] = {
            "ts": _now_ts(),
            "event_id": int(event_id),
            "level": int(level),
            "event_type": str(event_type or ""),
            "boxes": cleaned,
        }


def clear_overlay_boxes(*, group_no: int, slot_no: int, event_id: Optional[int] = None) -> None:
    """
    세션 종료/해제 시 overlay 잔상 방지.
    event_id가 주어지면 같은 이벤트일 때만 삭제.
    """
    with _BOX_LOCK:
        key = (group_no, slot_no)
        cur = _BOX_BY_SLOT.get(key)
        if not cur:
            return
        if event_id is not None and int(cur.get("event_id", -1)) != int(event_id):
            return
        _BOX_BY_SLOT.pop(key, None)


def get_overlay_boxes(group_no: int, slot_no: int) -> List[dict]:
    """
    streams.py가 호출하는 읽기 API.
    ✅ TTL은 안전장치로만 사용:
    - TTL 지난 데이터는 빈 박스로 처리(비정상 종료/clear 미호출 대비)
    - 정상 흐름에서는 hold 만료 시 clear_overlay_boxes가 호출되어 삭제됨
    """
    with _BOX_LOCK:
        cur = _BOX_BY_SLOT.get((group_no, slot_no))
        if not cur:
            return []

        # TTL 만료(안전장치): 너무 오래된 박스는 제거
        try:
            age = _now_ts() - float(cur.get("ts", 0.0))
        except Exception:
            age = 999999.0

        if _BOX_TTL_SEC > 0 and age > _BOX_TTL_SEC:
            return []

        return list(cur.get("boxes") or [])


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
    - ✅ overlay용 boxes는 in-memory cache에 저장 (스트림이 바로 그림)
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

                    # ✅ overlay 최신 박스 갱신
                    set_overlay_boxes(
                        group_no=group_no,
                        slot_no=cctv_index,
                        event_id=active_event_id,
                        level=level,
                        event_type=active_type,
                        boxes=boxes,
                    )

                    # 🔔 WS broadcast (PROMOTED)
                    try:
                        broadcast_event(
                            {
                                "type": "EVENT_PROMOTED",
                                "group_no": group_no,
                                "slot_no": cctv_index,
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

                # NOOP (레벨 변화 없음)이어도 boxes가 들어오면 overlay 갱신은 해주는 게 자연스럽습니다.
                conn.commit()

                set_overlay_boxes(
                    group_no=group_no,
                    slot_no=cctv_index,
                    event_id=active_event_id,
                    level=active_level,
                    event_type=active_type,
                    boxes=boxes,
                )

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

            # 박스 저장(있으면) - DB 저장은 유지(리플레이/로그용)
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
                        float(b.get("score", b.get("confidence", 0.0))),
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
                pass

            conn.commit()

            # ✅ overlay 최신 박스 갱신
            set_overlay_boxes(
                group_no=group_no,
                slot_no=cctv_index,
                event_id=event_id,
                level=level,
                event_type=event_type,
                boxes=boxes,
            )

            # 🔔 WS broadcast (CREATED)
            try:
                broadcast_event(
                    {
                        "type": "EVENT_CREATED",
                        "group_no": group_no,
                        "slot_no": cctv_index,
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

                # 🔔 WS broadcast (RESOLVED) + ✅ overlay clear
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

                    clear_overlay_boxes(group_no=s.group_no, slot_no=s.cctv_index, event_id=s.active_event_id)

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
