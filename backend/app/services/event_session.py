# backend/app/services/event_session.py
import os
import json
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Optional, List, Tuple, Any

from urllib import request as _urlrequest
from urllib.error import URLError as _URLError, HTTPError as _HTTPError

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


def _project_root() -> str:
    # .../backend/app/services -> .../backend
    here = os.path.abspath(os.path.dirname(__file__))
    services_dir = here  # .../app/services
    app_dir = os.path.abspath(os.path.join(services_dir, ".."))      # .../app
    backend_dir = os.path.abspath(os.path.join(app_dir, ".."))       # .../backend
    return backend_dir


def _videos_dir() -> str:
    # 컨테이너에서 ./videos 가 /app/videos 로 마운트되어 있으므로,
    # backend 기준으로 ../videos 는 컨테이너에서도 /app/videos 와 동일하게 잡힙니다.
    # (현재 compose: - ./videos:/app/videos:ro, 그리고 app 소스는 /app/app)
    # 안전하게 절대경로 우선:
    p = "/app/videos"
    if os.path.isdir(p):
        return p
    return os.path.abspath(os.path.join(_project_root(), "..", "videos"))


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
def _now_ts() -> float:
    return time.time()


_DEFAULT_TTL_SEC = float(_env_int("EVENT_END_HOLD_SEC", "10") + 5)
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
    with _BOX_LOCK:
        key = (group_no, slot_no)
        cur = _BOX_BY_SLOT.get(key)
        if not cur:
            return
        if event_id is not None and int(cur.get("event_id", -1)) != int(event_id):
            return
        _BOX_BY_SLOT.pop(key, None)


def get_overlay_boxes(group_no: int, slot_no: int) -> List[dict]:
    with _BOX_LOCK:
        cur = _BOX_BY_SLOT.get((group_no, slot_no))
        if not cur:
            return []

        try:
            age = _now_ts() - float(cur.get("ts", 0.0))
        except Exception:
            age = 999999.0

        if _BOX_TTL_SEC > 0 and age > _BOX_TTL_SEC:
            return []

        return list(cur.get("boxes") or [])


# =========================
# ✅ Snapshot helper (CREATE 시 1회 저장)
# =========================
def _is_normalized_coord(v: float) -> bool:
    return 0.0 <= v <= 1.5


def _draw_boxes_inplace(frame, boxes: List[dict]) -> None:
    """
    (레거시) snapshot.jpg에도 동일한 박스/라벨을 그립니다. (label only)
    - 현재 스냅샷 저장은 overlay.jpg를 그대로 가져오는 방식으로 변경되어
      이 함수는 기본적으로 사용되지 않습니다.
    """
    if frame is None or not boxes:
        return

    import cv2  # type: ignore

    h, w = frame.shape[:2]
    for b in boxes:
        try:
            x1 = float(b.get("x1"))
            y1 = float(b.get("y1"))
            x2 = float(b.get("x2"))
            y2 = float(b.get("y2"))
        except Exception:
            continue

        normalized = (
            _is_normalized_coord(x1)
            and _is_normalized_coord(y1)
            and _is_normalized_coord(x2)
            and _is_normalized_coord(y2)
        )

        if normalized:
            px1 = int(x1 * w)
            py1 = int(y1 * h)
            px2 = int(x2 * w)
            py2 = int(y2 * h)
        else:
            px1 = int(x1)
            py1 = int(y1)
            px2 = int(x2)
            py2 = int(y2)

        px1 = max(0, min(px1, w - 1))
        px2 = max(0, min(px2, w - 1))
        py1 = max(0, min(py1, h - 1))
        py2 = max(0, min(py2, h - 1))
        if px2 <= px1 or py2 <= py1:
            continue

        label = (b.get("label") or "").strip()

        cv2.rectangle(frame, (px1, py1), (px2, py2), (0, 0, 255), 2)

        if label:
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            bx1 = px1
            by1 = max(0, py1 - th - 8)
            bx2 = min(w - 1, px1 + tw + 6)
            by2 = py1
            cv2.rectangle(frame, (bx1, by1), (bx2, by2), (0, 0, 255), -1)
            cv2.putText(
                frame,
                label,
                (px1 + 3, py1 - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2,
            )


def _sanitize_filename(name: str) -> str:
    # 경로 주입 방지: 파일명만 허용
    import os as _os
    return _os.path.basename(str(name).strip())


def _self_base_url_default() -> str:
    """
    컨테이너 내부에서 '자기 자신'의 HTTP 주소를 만들기 위한 기본값.
    - SELF_BASE_URL이 있으면 그걸 최우선 사용
    - 없으면 SELF_HTTP_PORT(없으면 8000) 사용
    """
    base = (os.getenv("SELF_BASE_URL") or "").strip()
    if base:
        return base.rstrip("/")

    port = (os.getenv("SELF_HTTP_PORT") or "").strip() or "8000"
    return f"http://127.0.0.1:{port}"


def _try_save_snapshot_on_create(*, event_id: int, group_no: int, slot_no: int) -> None:
    """
    ✅ 이벤트 최초 CREATE 직후 snapshot.jpg를 1회 저장(멱등)

    우선순위:
    1) /api/streams/{group}/{slot}.overlay.jpg  (있으면 이게 "현재 프레임+박스"라 제일 정확)
    2) /api/streams/{group}/{slot}.jpg          (overlay 라우트가 없거나 실패하면 현재 프레임이라도 저장)

    - 실패해도 이벤트 흐름은 절대 깨지지 않음(베스트 에포트)
    - 멱등: snapshot.jpg가 이미 존재하면 저장하지 않음
    """
    try:
        event_id = int(event_id)
        group_no = int(group_no)
        slot_no = int(slot_no)
    except Exception:
        return

    if event_id < 1:
        return
    if group_no < 1 or group_no > 16:
        return
    if slot_no < 1 or slot_no > 12:
        return

    try:
        from app.services.storage import save_snapshot_jpg_if_absent

        base = _self_base_url_default()

        # 1) overlay 우선, 2) 없으면 jpg fallback
        urls = [
            f"{base}/api/streams/{group_no}/{slot_no}.overlay.jpg",
            f"{base}/api/streams/{group_no}/{slot_no}.jpg",
        ]

        jpg_bytes = None
        for url in urls:
            try:
                req = _urlrequest.Request(url, method="GET")
                with _urlrequest.urlopen(req, timeout=2.5) as resp:
                    status = getattr(resp, "status", 200)
                    if int(status) != 200:
                        continue
                    data = resp.read()
                    # 너무 작은 응답은 jpg가 아닐 가능성이 높음(JSON 에러 등)
                    if data and len(data) >= 512:
                        jpg_bytes = data
                        break
            except (_HTTPError, _URLError):
                continue
            except Exception:
                continue

        if not jpg_bytes:
            return

        import numpy as np  # type: ignore
        import cv2  # type: ignore

        arr = np.frombuffer(jpg_bytes, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            return

        # 너무 큰 프레임이면 적당히 다운스케일(안전)
        max_w = _env_int("SNAPSHOT_MAX_W", "1280")
        try:
            h, w = frame.shape[:2]
            if max_w > 0 and w > max_w:
                new_h = int(h * (max_w / float(w)))
                frame = cv2.resize(frame, (max_w, max(1, new_h)), interpolation=cv2.INTER_AREA)
        except Exception:
            pass

        save_snapshot_jpg_if_absent(event_id, frame)

    except Exception:
        return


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
    _insert_action_log(cur, event_id, "SUMMARY", {"source": "session", **payload})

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
    - ✅ 이벤트 최초 CREATE 시 snapshot.jpg 저장(멱등, best-effort) - '현재 프레임(overlay.jpg)' 기준
    """
    if boxes is None:
        boxes = []

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute("START TRANSACTION")

            # ✅ CCTV 존재 확인 + group_no/cctv_index/device_id 확보
            cur.execute(
                "SELECT id, group_no, cctv_index, device_id FROM cctv WHERE id=%s FOR UPDATE",
                (cctv_id,),
            )
            cctv_row = cur.fetchone()
            if not cctv_row:
                conn.rollback()
                return {
                    "ok": False,
                    "error": {"code": "CCTV_NOT_FOUND", "message": "cctv not found", "details": {"cctv_id": cctv_id}},
                }

            if isinstance(cctv_row, dict):
                group_no = int(cctv_row.get("group_no") or 0)
                cctv_index = int(cctv_row.get("cctv_index") or 0)
                device_id = cctv_row.get("device_id")
            else:
                group_no = int(cctv_row[1])
                cctv_index = int(cctv_row[2])
                device_id = cctv_row[3] if len(cctv_row) > 3 else None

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

                    set_overlay_boxes(
                        group_no=group_no,
                        slot_no=cctv_index,
                        event_id=active_event_id,
                        level=level,
                        event_type=active_type,
                        boxes=boxes,
                    )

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

            # ✅ 대표 이미지 meta 1회 저장(멱등)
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

            # ✅ CREATE 시 snapshot.jpg 실제 저장 (best-effort, 멱등)
            #    - 기존: videos/{device_id}에서 임의 프레임 캡처 (정합성 깨짐)
            #    - 변경: 현재 스트림 프레임(overlay.jpg) 가져와 저장
            _try_save_snapshot_on_create(event_id=event_id, group_no=group_no, slot_no=cctv_index)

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

        expired: List[CctvSession] = []
        with _lock:
            for cctv_id, s in list(_sessions.items()):
                if now - s.last_seen_at >= timedelta(seconds=hold_sec):
                    expired.append(s)
                    _sessions.pop(cctv_id, None)

        if not expired:
            continue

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
