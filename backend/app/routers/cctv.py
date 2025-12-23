# backend/app/routers/cctv.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import get_conn

router = APIRouter(prefix="/api/cctv", tags=["cctv"])


@router.get("")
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


class CctvCreateIn(BaseModel):
    group_no: int = Field(..., ge=1, le=16)
    cctv_index: int = Field(..., ge=1, le=16)
    device_id: str = Field(..., min_length=1, max_length=100)
    location: str | None = Field(None, max_length=255)
    status: str = Field("ONLINE", min_length=1, max_length=20)  # ONLINE / OFFLINE
    is_primary: int = Field(0, ge=0, le=1)


@router.post("")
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
            conn.commit()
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


@router.delete("/{cctv_id}")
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
            conn.commit()
        finally:
            conn.close()

        return {"ok": True, "deleted_id": cctv_id}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
