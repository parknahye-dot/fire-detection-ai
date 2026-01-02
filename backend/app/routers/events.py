# backend/app/routers/events.py
import os
import uuid
from typing import Optional

from fastapi import APIRouter, HTTPException, UploadFile, File, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.db import get_conn
from app.services.sms import auto_send_sms_level2
from app.services.storage import get_snapshot_path, get_clip_path

router = APIRouter(prefix="/api/events", tags=["events"])


# =========================
# Internal helpers
# =========================
def _ensure_event_exists(event_id: int) -> None:
    """
    이벤트 존재 최소 확인만 수행 (DB 스키마 추측 금지)
    - 존재하지 않으면 404
    """
    conn = None
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM event WHERE id=%s", (event_id,))
            if not cur.fetchone():
                raise HTTPException(
                    status_code=404,
                    detail={
                        "ok": False,
                        "error": {
                            "code": "EVENT_NOT_FOUND",
                            "message": "event not found",
                            "details": {"event_id": event_id},
                        },
                    },
                )
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


def _ensure_snapshot_exists(event_id: int):
    p = get_snapshot_path(event_id)
    if not p.exists():
        raise HTTPException(
            status_code=404,
            detail={
                "ok": False,
                "error": {
                    "code": "SNAPSHOT_NOT_FOUND",
                    "message": "snapshot not found",
                    "details": {"event_id": event_id},
                },
            },
        )
    return p


def _ensure_clip_exists(event_id: int):
    p = get_clip_path(event_id)
    if not p.exists():
        raise HTTPException(
            status_code=404,
            detail={
                "ok": False,
                "error": {
                    "code": "CLIP_NOT_FOUND",
                    "message": "clip not found",
                    "details": {"event_id": event_id},
                },
            },
        )
    return p


def _build_media_payload(event_id: int) -> dict:
    """
    ✅ FE가 media 표시를 '명확하게' 판단할 수 있게 하는 payload
    - 파일 존재 여부 기준으로만 판단(클립 자동생성은 아직 미구현일 수 있음)
    """
    snap_p = get_snapshot_path(event_id)
    clip_p = get_clip_path(event_id)

    has_snapshot = bool(snap_p.exists())
    has_clip = bool(clip_p.exists())

    return {
        "event_id": event_id,
        "has_snapshot": has_snapshot,
        "has_clip": has_clip,
        "snapshot_url": f"/api/events/{event_id}/snapshot" if has_snapshot else None,
        "clip_url": f"/api/events/{event_id}/clip" if has_clip else None,
    }


# =========================
# Active events
# =========================
@router.get("/active/list")
def list_active_events(group_no: int):
    """
    그룹 단위 active 이벤트 목록 조회(E-5)
    - group_no(1~16) 내 CCTV들의 status='NEW' 최신 이벤트만 반환
    - 반환 스키마를 /groups/{group_no}/grid 와 동일하게 고정:
      items: [{ cctv: {...}, active_event: {...} }]

    주의:
    - "active_event"는 반드시 status='NEW' 최신 1건만.
    """
    if group_no < 1 or group_no > 16:
        raise HTTPException(status_code=400, detail="group_no must be between 1 and 16")

    sql = """
    SELECT
      c.id         AS cctv_id,
      c.group_no   AS group_no,
      c.cctv_index AS cctv_index,
      c.device_id  AS device_id,
      c.location   AS location,
      c.status     AS cctv_status,
      c.is_primary AS is_primary,

      e.id          AS event_id,
      e.event_code  AS event_code,
      e.level       AS level,
      e.event_type  AS event_type,
      e.confidence  AS confidence,
      e.detected_at AS detected_at,
      e.status      AS event_status
    FROM (
      SELECT ev.cctv_id, MAX(ev.id) AS max_event_id
      FROM event ev
      JOIN cctv cc ON cc.id = ev.cctv_id
      WHERE cc.group_no = %s AND ev.status = 'NEW'
      GROUP BY ev.cctv_id
    ) t
    JOIN event e ON e.id = t.max_event_id
    JOIN cctv c ON c.id = e.cctv_id
    ORDER BY c.cctv_index ASC
    """

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, (group_no,))
                rows = cur.fetchall() or []
        finally:
            conn.close()

        items = []
        for r in rows:
            cctv_out = {
                "id": int(r["cctv_id"]),
                "group_no": int(r["group_no"]),
                "cctv_index": int(r["cctv_index"]),
                "device_id": r["device_id"],
                "location": r["location"],
                "status": r["cctv_status"],
                "is_primary": int(r["is_primary"]),
            }
            active_out = {
                "id": int(r["event_id"]),
                "event_code": r["event_code"],
                "cctv_id": int(r["cctv_id"]),
                "level": int(r["level"]),
                "event_type": r["event_type"],
                "confidence": r["confidence"],
                "detected_at": r["detected_at"],
                "status": r["event_status"],
            }
            items.append({"cctv": cctv_out, "active_event": active_out})

        return {"ok": True, "data": {"group_no": group_no, "count": len(items), "items": items}}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/active")
def get_active_event(cctv_id: int):
    """
    active event 조회(B단계-1)
    - cctv_id 기준 status='NEW' 최신 이벤트 1개 반환
    - 없으면 data: { item: null }

    [E-3]
    - FE 친화 스키마 고정: item을 {cctv, active_event} 형태로 내려줌
    """
    if cctv_id < 1:
        raise HTTPException(status_code=400, detail="cctv_id must be >= 1")

    sql = """
    SELECT
      c.id           AS cctv_id,
      c.group_no     AS group_no,
      c.cctv_index   AS cctv_index,
      c.device_id    AS device_id,
      c.location     AS location,
      c.status       AS cctv_status,
      c.is_primary   AS is_primary,

      e.id           AS event_id,
      e.event_code   AS event_code,
      e.level        AS level,
      e.event_type   AS event_type,
      e.confidence   AS confidence,
      e.detected_at  AS detected_at,
      e.status       AS event_status
    FROM event e
    JOIN cctv c ON c.id = e.cctv_id
    WHERE e.cctv_id=%s AND e.status='NEW'
    ORDER BY e.id DESC
    LIMIT 1
    """

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, (cctv_id,))
                r = cur.fetchone()
        finally:
            conn.close()

        if not r:
            return {"ok": True, "data": {"item": None}}

        item = {
            "cctv": {
                "id": r.get("cctv_id"),
                "group_no": r.get("group_no"),
                "cctv_index": r.get("cctv_index"),
                "device_id": r.get("device_id"),
                "location": r.get("location"),
                "status": r.get("cctv_status"),
                "is_primary": r.get("is_primary"),
            },
            "active_event": {
                "id": r.get("event_id"),
                "event_code": r.get("event_code"),
                "cctv_id": r.get("cctv_id"),
                "level": r.get("level"),
                "event_type": r.get("event_type"),
                "confidence": r.get("confidence"),
                "detected_at": r.get("detected_at"),
                "status": r.get("event_status"),
            },
        }

        return {"ok": True, "data": {"item": item}}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================
# Event detail / list
# =========================
def _fetch_event_detail(event_id: int, log_limit: int = 20) -> dict:
    """
    내부 공용: 이벤트 상세 payload 생성(/{event_id} 와 /{event_id}/detail 에서 공유)
    """
    if event_id < 1:
        raise HTTPException(status_code=400, detail="event_id must be >= 1")
    if log_limit < 1 or log_limit > 200:
        raise HTTPException(status_code=400, detail="log_limit must be between 1 and 200")

    event_sql = """
    SELECT
      e.id          AS event_id,
      e.event_code  AS event_code,
      e.cctv_id     AS cctv_id,
      e.level       AS level,
      e.event_type  AS event_type,
      e.confidence  AS confidence,
      e.detected_at AS detected_at,
      e.status      AS status,
      e.created_at  AS created_at,

      c.group_no    AS group_no,
      c.cctv_index  AS cctv_index,
      c.device_id   AS device_id,
      c.location    AS location,
      c.status      AS cctv_status,
      c.is_primary  AS is_primary
    FROM event e
    JOIN cctv c ON c.id = e.cctv_id
    WHERE e.id = %s
    LIMIT 1
    """

    log_sql = """
    SELECT
      id, event_id, action_type, action_by, created_at, detail
    FROM event_action_log
    WHERE event_id = %s
    ORDER BY id DESC
    LIMIT %s
    """

    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(event_sql, (event_id,))
            r = cur.fetchone()
            if not r:
                raise HTTPException(
                    status_code=404,
                    detail={
                        "ok": False,
                        "error": {
                            "code": "EVENT_NOT_FOUND",
                            "message": "event not found",
                            "details": {"event_id": event_id},
                        },
                    },
                )

            cur.execute(log_sql, (event_id, log_limit))
            logs = cur.fetchall() or []
    finally:
        try:
            conn.close()
        except Exception:
            pass

    cctv_out = {
        "id": int(r["cctv_id"]),
        "group_no": int(r["group_no"]),
        "cctv_index": int(r["cctv_index"]),
        "device_id": r["device_id"],
        "location": r["location"],
        "status": r["cctv_status"],
        "is_primary": int(r["is_primary"]),
    }
    event_out = {
        "id": int(r["event_id"]),
        "event_code": r["event_code"],
        "cctv_id": int(r["cctv_id"]),
        "level": int(r["level"]),
        "event_type": r["event_type"],
        "confidence": r["confidence"],
        "detected_at": r["detected_at"],
        "status": r["status"],
        "created_at": r["created_at"],
    }

    # ✅ media: 기존 스키마 깨지지 않게 "추가 필드"로만 제공
    media = _build_media_payload(event_id)

    return {"cctv": cctv_out, "event": event_out, "action_logs": logs, "media": media}


@router.get("/{event_id}")
def get_event_detail(event_id: int, log_limit: int = 20):
    """
    이벤트 상세(E-7)
    - event + cctv 조인
    - event_action_log 최신순 N개(log_limit) 같이 반환
    - 응답 스키마:
      data: { item: { cctv, event, action_logs, media } } / 없으면 404
    """
    try:
        item = _fetch_event_detail(event_id, log_limit=log_limit)
        return {"ok": True, "data": {"item": item}}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{event_id}/detail")
def get_event_detail_alias(event_id: int, log_limit: int = 20):
    """
    ✅ FE 호환용 alias
    - 기존에 FE가 /api/events/{id}/detail 로 호출하는 경우가 있어 404 방지
    - 응답은 /api/events/{id} 와 동일
    """
    try:
        item = _fetch_event_detail(event_id, log_limit=log_limit)
        return {"ok": True, "data": {"item": item}}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{event_id}/media")
def get_event_media(event_id: int):
    """
    ✅ FE 호환용 media 엔드포인트
    - 클립 자동생성 여부와 무관하게 "존재 여부"를 확실히 전달
    """
    if event_id < 1:
        raise HTTPException(status_code=400, detail="event_id must be >= 1")

    _ensure_event_exists(event_id)
    media = _build_media_payload(event_id)
    return {"ok": True, "data": {"item": media}}


@router.get("/")
def list_events(
    limit: int = 50,
    offset: int = 0,
    status: Optional[str] = None,
    level: Optional[int] = None,
    cctv_id: Optional[int] = None,
):
    """
    이벤트 목록 조회(E-6)
    - 최신순(id DESC)
    - FE 안정화를 위해 cctv 조인 포함
    - 응답 스키마 고정:
      data: { count, items: [ { cctv: {...}, event: {...} } ] }
    - (확장) 필터:
      - status: e.status
      - level: 0~2
      - cctv_id: e.cctv_id
    """
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200")
    if offset < 0:
        raise HTTPException(status_code=400, detail="offset must be >= 0")

    base_sql = """
    SELECT
      e.id          AS event_id,
      e.event_code  AS event_code,
      e.cctv_id     AS cctv_id,
      e.level       AS level,
      e.event_type  AS event_type,
      e.confidence  AS confidence,
      e.detected_at AS detected_at,
      e.status      AS status,
      e.created_at  AS created_at,

      c.group_no    AS group_no,
      c.cctv_index  AS cctv_index,
      c.device_id   AS device_id,
      c.location    AS location,
      c.status      AS cctv_status,
      c.is_primary  AS is_primary
    FROM event e
    JOIN cctv c ON c.id = e.cctv_id
    """

    where_clauses: list[str] = []
    params: list = []

    if status is not None:
        s = status.strip()
        if not s:
            raise HTTPException(status_code=400, detail="status must not be empty")
        where_clauses.append("e.status=%s")
        params.append(s)

    if level is not None:
        if level < 0 or level > 2:
            raise HTTPException(status_code=400, detail="level must be between 0 and 2")
        where_clauses.append("e.level=%s")
        params.append(level)

    if cctv_id is not None:
        if cctv_id < 1:
            raise HTTPException(status_code=400, detail="cctv_id must be >= 1")
        where_clauses.append("e.cctv_id=%s")
        params.append(cctv_id)

    sql = base_sql
    if where_clauses:
        sql += " WHERE " + " AND ".join(where_clauses)

    sql += " ORDER BY e.id DESC LIMIT %s OFFSET %s"
    params.extend([limit, offset])

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, tuple(params))
                rows = cur.fetchall() or []
        finally:
            conn.close()

        items = []
        for r in rows:
            cctv_out = {
                "id": int(r["cctv_id"]),
                "group_no": int(r["group_no"]),
                "cctv_index": int(r["cctv_index"]),
                "device_id": r["device_id"],
                "location": r["location"],
                "status": r["cctv_status"],
                "is_primary": int(r["is_primary"]),
            }
            event_out = {
                "id": int(r["event_id"]),
                "event_code": r["event_code"],
                "cctv_id": int(r["cctv_id"]),
                "level": int(r["level"]),
                "event_type": r["event_type"],
                "confidence": r["confidence"],
                "detected_at": r["detected_at"],
                "status": r["status"],
                "created_at": r["created_at"],
            }
            items.append({"cctv": cctv_out, "event": event_out})

        return {"ok": True, "data": {"count": len(items), "items": items}}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================
# Create event (legacy/manual) - 유지
# =========================
class EventCreateIn(BaseModel):
    cctv_id: int = Field(..., ge=1)
    level: int = Field(..., ge=1, le=2)  # 1=경고, 2=화재
    event_type: str = Field(..., min_length=1, max_length=20)  # FIRE / SMOKE
    confidence: float | None = Field(None, ge=0.0, le=1.0)
    detected_at: str = Field(..., min_length=1)  # ISO8601 문자열
    boxes: list[dict] = Field(default_factory=list)


@router.post("/")
def create_event(payload: EventCreateIn):
    """
    이벤트 생성(A단계: 세션 최소 로직)
    - CCTV 기준 active(=status='NEW') 이벤트 1개만 유지
    - active가 있으면 신규 INSERT 금지
    - level 승격만 허용 (1->2 가능 / 2->1 불가)
    - status는 기존 값 유지(NEW)
    """
    conn = None
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            cur.execute("START TRANSACTION")

            cur.execute("SELECT id FROM cctv WHERE id=%s FOR UPDATE", (payload.cctv_id,))
            if not cur.fetchone():
                raise HTTPException(
                    status_code=404,
                    detail={
                        "ok": False,
                        "error": {
                            "code": "CCTV_NOT_FOUND",
                            "message": "cctv not found",
                            "details": {"cctv_id": payload.cctv_id},
                        },
                    },
                )

            cur.execute(
                """
                SELECT id, level
                FROM event
                WHERE cctv_id=%s AND status='NEW'
                ORDER BY id DESC
                LIMIT 1
                FOR UPDATE
                """,
                (payload.cctv_id,),
            )
            active = cur.fetchone()

            if active:
                active_event_id = active["id"] if isinstance(active, dict) else active[0]
                active_level = int(active["level"] if isinstance(active, dict) else active[1])

                if payload.level > active_level:
                    cur.execute("UPDATE event SET level=%s WHERE id=%s", (payload.level, active_event_id))
                    cur.execute(
                        """
                        INSERT INTO event_action_log (event_id, action_type, action_by, detail)
                        VALUES (%s, %s, %s, %s)
                        """,
                        (
                            active_event_id,
                            "PROMOTE",
                            None,
                            f'{{"source":"POST /events","from_level":{active_level},"to_level":{payload.level}}}',
                        ),
                    )

                    if payload.level == 2:
                        auto_send_sms_level2(cur, active_event_id, reason="PROMOTED_TO_LEVEL2")

                    conn.commit()
                    return {
                        "ok": True,
                        "data": {"event_id": active_event_id, "action": "PROMOTED", "level": payload.level, "status": "NEW"},
                    }

                conn.commit()
                return {"ok": True, "data": {"event_id": active_event_id, "action": "NOOP", "level": active_level, "status": "NEW"}}

            event_code = str(uuid.uuid4())
            cur.execute(
                """
                INSERT INTO event (event_code, cctv_id, level, event_type, confidence, detected_at, status)
                VALUES (%s, %s, %s, %s, %s, %s, 'NEW')
                """,
                (
                    event_code,
                    payload.cctv_id,
                    payload.level,
                    payload.event_type,
                    payload.confidence,
                    payload.detected_at.replace("T", " "),
                ),
            )
            event_id = cur.lastrowid

            cur.execute(
                """
                INSERT INTO event_action_log (event_id, action_type, action_by, detail)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    event_id,
                    "CREATE",
                    None,
                    f'{{"source":"POST /events","level":{payload.level},"event_type":"{payload.event_type}"}}',
                ),
            )

            for b in payload.boxes:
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
                        str(b.get("label", payload.event_type))[:20],
                        float(b.get("score", 0.0)),
                    ),
                )

            if payload.level == 2:
                auto_send_sms_level2(cur, event_id, reason="CREATED_AS_LEVEL2")

            conn.commit()
            return {"ok": True, "data": {"event_id": event_id, "event_code": event_code, "action": "CREATED", "level": payload.level, "status": "NEW"}}

    except HTTPException:
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        raise
    except Exception as e:
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


# =========================
# Resolve
# =========================
@router.post("/active/resolve")
def resolve_active_event(cctv_id: int):
    """
    CCTV 기준 active 이벤트 종료
    - cctv_id의 status='NEW' 최신 1건을 RESOLVED로 변경
    - active가 없으면 멱등(NOOP)
    - event_action_log: RESOLVE 기록
    """
    if cctv_id < 1:
        raise HTTPException(status_code=400, detail="cctv_id must be >= 1")

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id
                    FROM event
                    WHERE cctv_id=%s AND status='NEW'
                    ORDER BY id DESC
                    LIMIT 1
                    """,
                    (cctv_id,),
                )
                row = cur.fetchone()
                if not row:
                    return {"ok": True, "data": {"cctv_id": cctv_id, "action": "NOOP"}}

                event_id = row["id"] if isinstance(row, dict) else row[0]

                cur.execute("UPDATE event SET status='RESOLVED' WHERE id=%s", (event_id,))
                cur.execute(
                    """
                    INSERT INTO event_action_log (event_id, action_type, action_by, detail)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (event_id, "RESOLVE", None, f'{{"source":"POST /events/active/resolve","cctv_id":{cctv_id}}}'),
                )

                conn.commit()
                return {"ok": True, "data": {"cctv_id": cctv_id, "event_id": event_id, "status": "RESOLVED", "action": "RESOLVED"}}
        finally:
            conn.close()

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{event_id}/resolve")
def resolve_event(event_id: int):
    """
    이벤트 종료(B단계-2, 최소)
    - status: NEW -> RESOLVED
    - 이미 RESOLVED면 멱등(그대로 반환)
    - event_action_log: RESOLVE
    """
    if event_id < 1:
        raise HTTPException(status_code=400, detail="event_id must be >= 1")

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id, status FROM event WHERE id=%s", (event_id,))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(
                        status_code=404,
                        detail={"ok": False, "error": {"code": "EVENT_NOT_FOUND", "message": "event not found", "details": {"event_id": event_id}}},
                    )

                cur_status = row["status"] if isinstance(row, dict) else row[1]
                if cur_status == "RESOLVED":
                    return {"ok": True, "data": {"event_id": event_id, "status": "RESOLVED", "action": "NOOP"}}

                cur.execute("UPDATE event SET status='RESOLVED' WHERE id=%s", (event_id,))
                cur.execute(
                    """
                    INSERT INTO event_action_log (event_id, action_type, action_by, detail)
                    VALUES (%s, %s, %s, %s)
                    """,
                    (event_id, "RESOLVE", None, '{"source":"POST /events/{event_id}/resolve"}'),
                )
                conn.commit()
                return {"ok": True, "data": {"event_id": event_id, "status": "RESOLVED", "action": "RESOLVED"}}
        finally:
            conn.close()
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================
# Snapshot (GET/HEAD/POST)
# =========================
@router.get("/{event_id}/snapshot")
def get_event_snapshot(event_id: int):
    if event_id < 1:
        raise HTTPException(status_code=400, detail="event_id must be >= 1")

    _ensure_event_exists(event_id)
    p = _ensure_snapshot_exists(event_id)

    return FileResponse(str(p), media_type="image/jpeg", filename="snapshot.jpg")


@router.head("/{event_id}/snapshot", include_in_schema=False)
def head_event_snapshot(event_id: int):
    """
    HEAD 허용(405 제거)
    - 존재: 200
    - 없음: 404
    """
    if event_id < 1:
        raise HTTPException(status_code=400, detail="event_id must be >= 1")

    _ensure_event_exists(event_id)
    _ensure_snapshot_exists(event_id)

    return Response(status_code=200, media_type="image/jpeg")


@router.post("/{event_id}/snapshot")
def upload_event_snapshot(event_id: int, file: UploadFile = File(...)):
    if event_id < 1:
        raise HTTPException(status_code=400, detail="event_id must be >= 1")

    _ensure_event_exists(event_id)

    ct = (file.content_type or "").lower().strip()
    if ct not in ("image/jpeg", "image/jpg"):
        raise HTTPException(
            status_code=400,
            detail={
                "ok": False,
                "error": {
                    "code": "UNSUPPORTED_MEDIA_TYPE",
                    "message": "only image/jpeg is supported",
                    "details": {"content_type": file.content_type},
                },
            },
        )

    try:
        p = get_snapshot_path(event_id)
        tmp = str(p) + ".tmp"

        with open(tmp, "wb") as f:
            while True:
                chunk = file.file.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)

        os.replace(tmp, str(p))
        return {"ok": True, "data": {"event_id": event_id, "saved": True}}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================
# Clip (GET/HEAD/POST)
# =========================
@router.get("/{event_id}/clip")
def get_event_clip(event_id: int):
    if event_id < 1:
        raise HTTPException(status_code=400, detail="event_id must be >= 1")

    _ensure_event_exists(event_id)
    p = _ensure_clip_exists(event_id)

    return FileResponse(str(p), media_type="video/mp4", filename="clip.mp4")


@router.head("/{event_id}/clip", include_in_schema=False)
def head_event_clip(event_id: int):
    """
    HEAD 허용(405 제거)
    - 존재: 200
    - 없음: 404
    """
    if event_id < 1:
        raise HTTPException(status_code=400, detail="event_id must be >= 1")

    _ensure_event_exists(event_id)
    _ensure_clip_exists(event_id)

    return Response(status_code=200, media_type="video/mp4")


@router.post("/{event_id}/clip")
def upload_event_clip(event_id: int, file: UploadFile = File(...)):
    if event_id < 1:
        raise HTTPException(status_code=400, detail="event_id must be >= 1")

    _ensure_event_exists(event_id)

    ct = (file.content_type or "").lower().strip()
    if ct not in ("video/mp4", "application/mp4"):
        raise HTTPException(
            status_code=400,
            detail={
                "ok": False,
                "error": {
                    "code": "UNSUPPORTED_MEDIA_TYPE",
                    "message": "only video/mp4 is supported",
                    "details": {"content_type": file.content_type},
                },
            },
        )

    try:
        p = get_clip_path(event_id)
        tmp = str(p) + ".tmp"

        with open(tmp, "wb") as f:
            while True:
                chunk = file.file.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)

        os.replace(tmp, str(p))
        return {"ok": True, "data": {"event_id": event_id, "saved": True}}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
