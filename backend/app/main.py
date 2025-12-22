from fastapi import FastAPI, HTTPException
from app.db import ping_db, get_conn

import os
import json

from pydantic import BaseModel, Field

app = FastAPI()

# --- API contract: standard error response ---
from fastapi.responses import JSONResponse
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException


def _code_from_status(status_code: int) -> str:
    return {
        400: "BAD_REQUEST",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
    }.get(status_code, "HTTP_ERROR")


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    # If detail is a dict with {code, message, details}, keep it as-is.
    if isinstance(exc.detail, dict):
        code = exc.detail.get("code") or _code_from_status(exc.status_code)
        message = exc.detail.get("message") or ""
        details = exc.detail.get("details") or {}
        return JSONResponse(
            status_code=exc.status_code,
            content={"ok": False, "error": {"code": code, "message": message, "details": details}},
        )

    code = _code_from_status(exc.status_code)
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "ok": False,
            "error": {
                "code": code,
                "message": str(exc.detail),
                "details": {},
            },
        },
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "ok": False,
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": {"errors": exc.errors()},
            },
        },
    )


@app.get("/")
def root():
    return {"service": "fire-project-backend", "ok": True}


@app.get("/health")
def health():
    return {"ok": True, "data": None}


@app.get("/health/db")
def health_db():
    try:
        ping_db()
        return {"ok": True, "data": None}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/cctv")
def list_cctv(limit: int = 50, offset: int = 0):
    """
    CCTV 목록 조회 (DB 읽기 검증용 최소 API)
    - RTSP/파일/웹캠 등 '영상 소스'와 무관하게, DB 파이프라인이 살아있는지 확인하는 목적
    """
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200")
    if offset < 0:
        raise HTTPException(status_code=400, detail="offset must be >= 0")

    sql = """
    SELECT
      id, group_no, cctv_index, device_id, location, status, is_primary, created_at, updated_at
    FROM cctv
    ORDER BY group_no ASC, cctv_index ASC
    LIMIT %s OFFSET %s
    """

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, (limit, offset))
                rows = cur.fetchall()
        finally:
            conn.close()

        return {"ok": True, "data": {"count": len(rows), "items": rows}}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# Employees (SMS enabled toggle) - DB 기반 구현
# =========================================================

class EmployeeOut(BaseModel):
    employee_id: int
    name: str
    phone_number: str
    sms_enabled: int  # DB tinyint(1) 그대로 사용 (0/1)

class SmsEnabledUpdateIn(BaseModel):
    sms_enabled: bool


@app.get("/api/employees")
def list_employees():
    sql = """
    SELECT id AS employee_id, name, phone_number, sms_enabled
    FROM employees
    ORDER BY id ASC
    """
    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql)
                rows = cur.fetchall() or []
        finally:
            conn.close()

        return {"ok": True, "data": {"count": len(rows), "items": rows}}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.patch("/api/employees/{employee_id}/sms-enabled")
def update_employee_sms_enabled(employee_id: int, body: SmsEnabledUpdateIn):
    if employee_id < 1:
        raise HTTPException(status_code=400, detail="employee_id must be >= 1")

    sql_select = """
    SELECT id AS employee_id, name, phone_number, sms_enabled
    FROM employees
    WHERE id = %s
    """

    sql_update = """
    UPDATE employees
    SET sms_enabled=%s
    WHERE id=%s
    """

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql_select, (employee_id,))
                emp = cur.fetchone()
                if not emp:
                    raise HTTPException(
                        status_code=404,
                        detail={
                            "code": "EMPLOYEE_NOT_FOUND",
                            "message": "employee not found",
                            "details": {"employee_id": employee_id},
                        },
                    )

                new_val = 1 if bool(body.sms_enabled) else 0
                cur.execute(sql_update, (new_val, employee_id))

                cur.execute(sql_select, (employee_id,))
                emp2 = cur.fetchone()

            conn.commit()
        finally:
            conn.close()

        return {"ok": True, "data": {"item": emp2}}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# =========================================================
# SMS targets helpers (DB: employees)
# =========================================================

def _enabled_sms_targets(cur=None):
    """
    B안 정책:
    - employees.sms_enabled = 1 인 직원만 발송 대상
    - 자동/수동 공통 사용
    - cur가 주어지면 동일 트랜잭션에서 조회
    """
    own_conn = None
    try:
        if cur is None:
            own_conn = get_conn()
            cur = own_conn.cursor()  # get_conn()이 DictCursor 반환

        cur.execute("""
            SELECT id, name, phone_number, sms_enabled
            FROM employees
            ORDER BY id ASC
        """)
        rows = cur.fetchall() or []

        targets_all = rows
        targets_enabled = [r for r in rows if bool(r["sms_enabled"])]

        return targets_all, targets_enabled

    finally:
        if own_conn is not None:
            try:
                own_conn.close()
            except Exception:
                pass


def _sms_provider_send_stub(targets: list[dict], message: str) -> dict:
    """
    실제 SMS API 대신 Stub 발송 처리.
    - 현재 단계에서는 실패 없이 전부 성공 처리
    - 추후 상용 API 붙일 때 이 함수만 교체하면 됨
    """
    sent = 0
    items = []

    for t in targets:
        phone = t.get("phone_number")
        name = t.get("name")
        sent += 1
        items.append(
            {
                "employee_id": t.get("id"),
                "name": name,
                "phone_number": phone,
                "ok": True,
                "provider": "STUB",
            }
        )

    return {
        "provider": "STUB",
        "sent": sent,
        "items": items,
    }


def _auto_send_sms_level2(cur, event_id: int, reason: str):
    """
    Level 2 자동 발송 (현재는 dry-run)
    - 자동 발송은 이벤트 처리 흐름을 깨면 안 되므로, 대상 0명이어도 예외를 던지지 않음
    - 실제 발송/발송로그 DB는 다음 단계에서 확장
    """
    auto_enabled = os.getenv("SMS_AUTO_ENABLED", "1") == "1"  # backend-dev 기본 ON
    if not auto_enabled:
        return {"auto_enabled": False, "event_id": event_id, "sent": 0, "reason": reason}

    targets_all, targets_enabled = _enabled_sms_targets(cur=cur)

    return {
        "auto_enabled": True,
        "event_id": event_id,
        "target_total": len(targets_all),
        "target_enabled": len(targets_enabled),
        "sent": 0,  # dry_run
        "skipped_disabled": len(targets_all) - len(targets_enabled),
        "reason": reason,
    }


def _insert_sms_action_log(cur, event_id: int, mode: str, result: dict):
    """
    mode: 'AUTO' | 'MANUAL'
    result: {target_total, target_enabled, sent, skipped_disabled, reason, dry_run, ...}
    """
    detail = {"source": "sms", "mode": mode, **(result or {})}
    cur.execute(
        """
        INSERT INTO event_action_log (event_id, action_type, action_by, detail)
        VALUES (%s, %s, %s, %s)
        """,
        (event_id, "SEND_SMS", None, json.dumps(detail, ensure_ascii=False)),
    )


class CctvCreateIn(BaseModel):
    group_no: int = Field(..., ge=1, le=16)
    cctv_index: int = Field(..., ge=1, le=16)
    device_id: str = Field(..., min_length=1, max_length=100)
    location: str | None = Field(None, max_length=255)
    status: str = Field("ONLINE", min_length=1, max_length=20)  # ONLINE / OFFLINE
    is_primary: int = Field(0, ge=0, le=1)


@app.post("/cctv")
def create_cctv(payload: CctvCreateIn):
    """
    CCTV 등록 (DB 쓰기 검증용 최소 API)
    - Unique(group_no, cctv_index) 제약이 있으므로 중복이면 409로 반환
    """
    sql = """
    INSERT INTO cctv (group_no, cctv_index, device_id, location, status, is_primary)
    VALUES (%s, %s, %s, %s, %s, %s)
    """

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    sql,
                    (
                        payload.group_no,
                        payload.cctv_index,
                        payload.device_id,
                        payload.location,
                        payload.status,
                        payload.is_primary,
                    ),
                )
                new_id = cur.lastrowid
                cur.execute(
                    """
                    SELECT id, group_no, cctv_index, device_id, location, status, is_primary, created_at, updated_at
                    FROM cctv
                    WHERE id = %s
                    """,
                    (new_id,),
                )
                row = cur.fetchone()
        finally:
            conn.close()

        return {"ok": True, "data": {"item": row}}

    except Exception as e:
        msg = str(e)
        if "Duplicate entry" in msg:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "CCTV_SLOT_CONFLICT",
                    "message": "CCTV slot already exists (group_no, cctv_index)",
                    "details": {},
                },
            )
        raise HTTPException(status_code=500, detail=msg)


@app.delete("/cctv/{cctv_id}")
def delete_cctv(cctv_id: int):
    """
    CCTV 삭제 (정책: 비활성화 없이 DELETE만)
    - 존재하지 않으면 404
    """
    if cctv_id < 1:
        raise HTTPException(status_code=400, detail="cctv_id must be >= 1")

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM cctv WHERE id=%s", (cctv_id,))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(
                        status_code=404,
                        detail={"code": "CCTV_NOT_FOUND", "message": "cctv not found", "details": {"cctv_id": cctv_id}},
                    )

                cur.execute("DELETE FROM cctv WHERE id=%s", (cctv_id,))
        finally:
            conn.close()

        return {"ok": True, "deleted_id": cctv_id}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class EventCreateIn(BaseModel):
    cctv_id: int = Field(..., ge=1)
    level: int = Field(..., ge=1, le=2)  # 1=경고, 2=화재
    event_type: str = Field(..., min_length=1, max_length=20)  # FIRE / SMOKE
    confidence: float | None = Field(None, ge=0.0, le=1.0)
    detected_at: str = Field(..., min_length=1)  # ISO8601 문자열
    boxes: list[dict] = Field(default_factory=list)


@app.post("/events")
def create_event(payload: EventCreateIn):
    """
    이벤트 생성(A단계: 세션 최소 로직)
    - CCTV 기준 active(=status='NEW') 이벤트 1개만 유지
    - active가 있으면 신규 INSERT 금지
    - level 승격만 허용 (1->2 가능 / 2->1 불가)
    - status는 기존 값 유지(NEW)

    [관측 강화]
    - action: CREATED / NOOP / PROMOTED
    - level/status를 응답에 포함

    [C-1]
    - event_action_log 최소 기록: CREATE / PROMOTE
    - (확장) SEND_SMS: AUTO/MANUAL 발송 시도 기록
    """
    conn = None
    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                # A단계 레이스 방지: CCTV 단위 직렬화
                cur.execute("START TRANSACTION")

                # CCTV 존재 확인 (+ row lock)
                cur.execute("SELECT id FROM cctv WHERE id=%s FOR UPDATE", (payload.cctv_id,))
                if not cur.fetchone():
                    raise HTTPException(
                        status_code=404,
                        detail={
                            "code": "CCTV_NOT_FOUND",
                            "message": "cctv not found",
                            "details": {"cctv_id": payload.cctv_id},
                        },
                    )

                # CCTV 기준 active 이벤트 조회 (+ lock)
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

                    # level 승격만 허용
                    if payload.level > active_level:
                        # ✅ 승격 시 level만 업데이트 (detected_at/confidence 갱신 금지)
                        cur.execute(
                            "UPDATE event SET level=%s WHERE id=%s",
                            (payload.level, active_event_id),
                        )

                        # action log: PROMOTE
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

                        # ✅ Level2에서만 자동 발송 트리거 + SEND_SMS 로그
                        if payload.level == 2:
                            r = _auto_send_sms_level2(cur, active_event_id, reason="PROMOTED_TO_LEVEL2")
                            _insert_sms_action_log(cur, active_event_id, "AUTO", r)

                        conn.commit()
                        return {
                            "ok": True,
                            "data": {
                                "event_id": active_event_id,
                                "action": "PROMOTED",
                                "level": payload.level,
                                "status": "NEW",
                            },
                        }

                    # ✅ NOOP: DB 업데이트 없음 (detected_at/confidence 갱신 금지)
                    conn.commit()
                    return {
                        "ok": True,
                        "data": {
                            "event_id": active_event_id,
                            "action": "NOOP",
                            "level": active_level,
                            "status": "NEW",
                        },
                    }

                # active 없음 → 신규 이벤트 생성
                import uuid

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

                # action log: CREATE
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

                # event_box (선택)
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
                            str(b.get("label", "FIRE"))[:20],
                            float(b.get("score", 0.0)),
                        ),
                    )

                # ✅ Level2에서만 자동 발송 트리거 + SEND_SMS 로그
                if payload.level == 2:
                    r = _auto_send_sms_level2(cur, event_id, reason="CREATED_AS_LEVEL2")
                    _insert_sms_action_log(cur, event_id, "AUTO", r)

                conn.commit()
                return {
                    "ok": True,
                    "data": {
                        "event_id": event_id,
                        "event_code": event_code,
                        "action": "CREATED",
                        "level": payload.level,
                        "status": "NEW",
                    },
                }

        except HTTPException:
            try:
                conn.rollback()
            except Exception:
                pass
            raise
        except Exception:
            try:
                conn.rollback()
            except Exception:
                pass
            raise

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


@app.get("/events/active")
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


@app.get("/events/active/list")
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


@app.get("/groups/{group_no}/grid")
def get_group_grid(group_no: int):
    """
    그룹 4x4(16칸) 그리드 조회(E-8)
    - 항상 16칸 반환 (cctv_index=1..16)
    - 각 칸:
      - CCTV가 있으면 cctv + active_event(status='NEW' 최신 1건)
      - 없으면 cctv:null, active_event:null
    - 추가 필드:
      - slot_status: EMPTY | CONNECTED
      - no_signal: bool (FE NO SIGNAL 표시용)
    """
    if group_no < 1 or group_no > 16:
        raise HTTPException(status_code=400, detail="group_no must be between 1 and 16")

    cctv_sql = """
    SELECT
      id, group_no, cctv_index, device_id, location, status, is_primary, created_at, updated_at
    FROM cctv
    WHERE group_no=%s
    ORDER BY cctv_index ASC
    """

    active_sql = """
    SELECT
      e.id, e.event_code, e.cctv_id, e.level, e.event_type, e.confidence, e.detected_at, e.status, e.created_at
    FROM (
      SELECT ev.cctv_id, MAX(ev.id) AS max_event_id
      FROM event ev
      JOIN cctv cc ON cc.id = ev.cctv_id
      WHERE cc.group_no = %s AND ev.status = 'NEW'
      GROUP BY ev.cctv_id
    ) t
    JOIN event e ON e.id = t.max_event_id
    """

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(cctv_sql, (group_no,))
                cctvs = cur.fetchall() or []

                cur.execute(active_sql, (group_no,))
                actives = cur.fetchall() or []
        finally:
            conn.close()

        cctv_by_index: dict[int, dict] = {}
        for c in cctvs:
            idx = int(c["cctv_index"])
            cctv_by_index[idx] = c

        active_by_cctv_id: dict[int, dict] = {}
        for e in actives:
            cid = int(e["cctv_id"])
            active_by_cctv_id[cid] = e

        slots = []
        for i in range(1, 17):
            c = cctv_by_index.get(i)
            if not c:
                slots.append(
                    {
                        "slot": i,
                        "slot_status": "EMPTY",
                        "no_signal": True,
                        "cctv": None,
                        "active_event": None,
                    }
                )
                continue

            cctv_id = int(c["id"])
            slots.append(
                {
                    "slot": i,
                    "slot_status": "CONNECTED",
                    "no_signal": False,
                    "cctv": c,
                    "active_event": active_by_cctv_id.get(cctv_id),
                }
            )

        return {"ok": True, "data": {"group_no": group_no, "count": 16, "items": slots}}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/events/active/resolve")
def resolve_active_event(cctv_id: int):
    """
    CCTV 기준 active 이벤트 종료(B단계-3)
    - cctv_id의 status='NEW' 최신 1건을 RESOLVED로 변경
    - active가 없으면 멱등(NOOP)

    [C-1]
    - event_action_log 최소 기록: RESOLVE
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
                return {
                    "ok": True,
                    "data": {"cctv_id": cctv_id, "event_id": event_id, "status": "RESOLVED", "action": "RESOLVED"},
                }
        finally:
            conn.close()

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/events/{event_id}/resolve")
def resolve_event(event_id: int):
    """
    이벤트 종료(B단계-2, 최소)
    - status: NEW -> RESOLVED
    - 이미 RESOLVED면 멱등(그대로 반환)
    - 쿨다운/로그/파일 확장 없음

    [C-1]
    - event_action_log 최소 기록: RESOLVE
    """
    if event_id < 1:
        raise HTTPException(status_code=400, detail="event_id must be >= 1")

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id, status
                    FROM event
                    WHERE id=%s
                    """,
                    (event_id,),
                )
                row = cur.fetchone()
                if not row:
                    raise HTTPException(
                        status_code=404,
                        detail={"code": "EVENT_NOT_FOUND", "message": "event not found", "details": {"event_id": event_id}},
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


@app.get("/events/{event_id}")
def get_event_detail(event_id: int, log_limit: int = 20):
    """
    이벤트 상세(E-7)
    - event + cctv 조인
    - event_action_log 최신순 N개(log_limit) 같이 반환
    - 응답 스키마:
      data: { item: { cctv, event, action_logs } } / 없으면 404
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

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(event_sql, (event_id,))
                r = cur.fetchone()
                if not r:
                    raise HTTPException(
                        status_code=404,
                        detail={"code": "EVENT_NOT_FOUND", "message": "event not found", "details": {"event_id": event_id}},
                    )

                cur.execute(log_sql, (event_id, log_limit))
                logs = cur.fetchall() or []
        finally:
            conn.close()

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

        return {"ok": True, "data": {"item": {"cctv": cctv_out, "event": event_out, "action_logs": logs}}}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/events")
def list_events(limit: int = 50, offset: int = 0):
    """
    이벤트 목록 조회(E-6)
    - 최신순(id DESC)
    - FE 안정화를 위해 cctv 조인 포함
    - 응답 스키마 고정:
      data: { count, items: [ { cctv: {...}, event: {...} } ] }
    """
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200")
    if offset < 0:
        raise HTTPException(status_code=400, detail="offset must be >= 0")

    sql = """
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
    ORDER BY e.id DESC
    LIMIT %s OFFSET %s
    """

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, (limit, offset))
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


class SmsSendIn(BaseModel):
    event_id: int = Field(..., ge=1)
    message: str = Field(..., min_length=1, max_length=500)
    dry_run: bool = Field(True)


@app.post("/api/sms/send")
def send_sms(payload: SmsSendIn):
    """
    수동 SMS 발송 (CCTV 상세화면 버튼용)
    - B안 정책: sms_enabled=0 직원은 자동/수동 모두 발송 대상 제외
    - 현재 단계에서는 실제 발송 대신 dry_run 기본 true로 검증만 수행
    - (확장) SEND_SMS 로그는 항상 event_action_log에 남김(성공/실패 모두)
    """
    conn = None
    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                # 1) 이벤트 존재 확인 (없으면 404)
                cur.execute("SELECT id, cctv_id, level, status FROM event WHERE id=%s", (payload.event_id,))
                ev = cur.fetchone()
                if not ev:
                    raise HTTPException(
                        status_code=404,
                        detail={"code": "EVENT_NOT_FOUND", "message": "event not found", "details": {"event_id": payload.event_id}},
                    )

                # 2) 발송 대상 필터링 (sms_enabled=1만)
                targets_all, targets_enabled = _enabled_sms_targets(cur=cur)

                # 3) 결과 구성 (로그에 남길 내용 포함)
                result = {
                    "event_id": payload.event_id,
                    "dry_run": bool(payload.dry_run),
                    "target_total": len(targets_all),
                    "target_enabled": len(targets_enabled),
                    "sent": 0,
                    "skipped_disabled": len(targets_all) - len(targets_enabled),
                    "reason": "MANUAL_SEND",
                }

                # 5) 대상 0명이면 409 (정책상 "발송 불가"를 명확히)
                if len(targets_enabled) == 0:
                    _insert_sms_action_log(cur, payload.event_id, "MANUAL", result)
                    conn.commit()
                    raise HTTPException(
                        status_code=409,
                        detail={
                            "code": "NO_TARGET_ENABLED",
                            "message": "No employees are enabled for SMS sending",
                            "details": {"enabled_count": 0},
                        },
                    )

                # ✅ dry_run=false면 Stub 발송 처리
                if not payload.dry_run:
                    provider_res = _sms_provider_send_stub(targets_enabled, payload.message)
                    result["provider"] = provider_res.get("provider", "STUB")
                    result["sent"] = int(provider_res.get("sent", 0))
                    result["provider_items"] = provider_res.get("items", [])
                else:
                    result["provider"] = "DRY_RUN"
                    result["sent"] = 0

                # 4) 로그 기록은 항상 남김
                _insert_sms_action_log(cur, payload.event_id, "MANUAL", result)

                conn.commit()
                return {"ok": True, "data": result}

        finally:
            if conn is not None:
                conn.close()

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
