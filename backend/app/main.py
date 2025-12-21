from fastapi import FastAPI, HTTPException
from app.db import ping_db, get_conn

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

        # PyMySQL DictCursor 기준으로 rows는 list[dict]
        return {"ok": True, "data": {"count": len(rows), "items": rows}}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


from pydantic import BaseModel, Field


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
        # MySQL duplicate key 에러는 보통 메시지에 'Duplicate entry'가 포함됨
        msg = str(e)
        if "Duplicate entry" in msg:
            raise HTTPException(status_code=409, detail={"code":"CCTV_SLOT_CONFLICT","message":"CCTV slot already exists (group_no, cctv_index)","details":{}})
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
                    # ✅ payload가 없으므로 cctv_id로 반환해야 정상
                    raise HTTPException(
                        status_code=404,
                        detail={"code":"CCTV_NOT_FOUND","message":"cctv not found","details": {"cctv_id": cctv_id}},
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
    # 어떤 CCTV에서 발생했는지 (현재는 cctv_id 기반으로만 받음)
    cctv_id: int = Field(..., ge=1)

    # 운영 정책: 1=경고, 2=화재
    level: int = Field(..., ge=1, le=2)

    # FIRE / SMOKE
    event_type: str = Field(..., min_length=1, max_length=20)

    # AI 신뢰도(선택)
    confidence: float | None = Field(None, ge=0.0, le=1.0)

    # ISO8601 문자열로 받음(예: "2025-12-18T12:00:00")
    detected_at: str = Field(..., min_length=1)

    # 박스 목록(선택)
    boxes: list[dict] = Field(default_factory=list)


@app.post("/events")
def create_event(payload: EventCreateIn):
    """
    이벤트 생성(최소)
    - [추가] 동일 CCTV에 status='NEW' 이벤트가 있으면 신규 INSERT 하지 않음(중복 방지)
    - event 1건 INSERT
    - boxes가 있으면 event_box에 INSERT
    - 반환: 생성된 event id
    """
    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                # CCTV 존재 확인
                cur.execute("SELECT id FROM cctv WHERE id=%s", (payload.cctv_id,))
                if not cur.fetchone():
                    raise HTTPException(
                        status_code=404,
                        detail={"code":"CCTV_NOT_FOUND","message":"cctv not found","details": {"cctv_id": payload.cctv_id}},
                    )

                # ✅ [중복 방지] 동일 CCTV의 활성 이벤트(status='NEW')가 있으면 기존 이벤트 재사용
                cur.execute(
                    """
                    SELECT id, level
                    FROM event
                    WHERE cctv_id=%s AND status='NEW'
                    ORDER BY id DESC
                    LIMIT 1
                    """,
                    (payload.cctv_id,),
                )
                active = cur.fetchone()
                if active:
                    # DictCursor면 dict, 아니면 tuple일 수 있으니 둘 다 처리
                    active_event_id = active["id"] if isinstance(active, dict) else active[0]
                    active_level = active["level"] if isinstance(active, dict) else active[1]

                    # [승격] incoming level이 더 높으면 기존 이벤트 level만 업데이트
                    if payload.level > int(active_level):
                        cur.execute(
                            "UPDATE event SET level=%s WHERE id=%s",
                            (payload.level, active_event_id),
                        )

                    conn.commit()
                    return {"ok": True, "data": {"event_id": active_event_id}}

                # event_code는 최소로 UUID 대체 (DB에서 UNIQUE 요구)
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

                # event_box 저장(선택)
                for b in payload.boxes:
                    # 최소 키만 기대: x1,y1,x2,y2,label,score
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
        finally:
            conn.close()

        return {"ok": True, "data": {"event_id": event_id, "event_code": event_code}}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/events")
def list_events(limit: int = 50, offset: int = 0):
    """
    이벤트 목록 조회(최소)
    - event 최신순
    """
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200")
    if offset < 0:
        raise HTTPException(status_code=400, detail="offset must be >= 0")

    sql = """
    SELECT
      id, event_code, cctv_id, level, event_type, confidence, detected_at, status, created_at
    FROM event
    ORDER BY id DESC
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
