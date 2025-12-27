# backend/app/routers/cctv.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import pymysql

from app.db import get_conn

router = APIRouter(prefix="/api/cctv", tags=["cctv"])

SLOTS_PER_GROUP = 12  # ✅ FE(12칸) 정책과 동일


@router.get("")
def list_cctv(limit: int = 50, offset: int = 0, group_no: int | None = None):
    """
    CCTV 목록 조회
    - group_no가 있으면 해당 그룹만 조회 (FE ManageView에서 사용)
    """
    if limit < 1 or limit > 200:
        raise HTTPException(status_code=400, detail="limit must be between 1 and 200")
    if offset < 0:
        raise HTTPException(status_code=400, detail="offset must be >= 0")
    if group_no is not None and (group_no < 1 or group_no > 16):
        raise HTTPException(status_code=400, detail="group_no must be between 1 and 16")

    sql = """
    SELECT
      id, group_no, cctv_index, device_id, location, status, is_primary, created_at, updated_at
    FROM cctv
    {where}
    ORDER BY group_no ASC, cctv_index ASC
    LIMIT %s OFFSET %s
    """

    where = ""
    params: list = []
    if group_no is not None:
        where = "WHERE group_no = %s"
        params.append(group_no)

    params.extend([limit, offset])

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql.format(where=where), tuple(params))
                rows = cur.fetchall()
        finally:
            conn.close()

        return {"ok": True, "data": {"count": len(rows), "items": rows}}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


class CctvCreateIn(BaseModel):
    group_no: int = Field(..., ge=1, le=16)
    cctv_index: int = Field(..., ge=1, le=SLOTS_PER_GROUP)  # ✅ 12로 고정
    device_id: str = Field(..., min_length=1, max_length=100)  # 연동 코드(시연에서는 video 파일명으로 사용)
    location: str | None = Field(None, max_length=255)         # CCTV 위치(표시용)
    status: str = Field("ONLINE", min_length=1, max_length=20) # ONLINE / OFFLINE
    is_primary: int = Field(0, ge=0, le=1)


@router.post("")
def create_cctv(payload: CctvCreateIn):
    """
    CCTV 등록
    - Unique(group_no, cctv_index) 중복이면 409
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


class CctvUpdateIn(BaseModel):
    # ✅ 시연 정책: device_id(연동코드)는 고정(수정 불가), 위치만 수정
    location: str | None = Field(None, max_length=255)
    status: str | None = Field(None, min_length=1, max_length=20)
    is_primary: int | None = Field(None, ge=0, le=1)


@router.patch("/{cctv_id}")
def update_cctv(cctv_id: int, payload: CctvUpdateIn):
    """
    CCTV 수정 (ManageView 저장용)
    - 시연 정책: location(위치)만 수정 가능
    """
    if cctv_id < 1:
        raise HTTPException(status_code=400, detail="cctv_id must be >= 1")

    fields = []
    params: list = []

    if payload.location is not None:
        fields.append("location = %s")
        params.append(payload.location)
    if payload.status is not None:
        fields.append("status = %s")
        params.append(payload.status)
    if payload.is_primary is not None:
        fields.append("is_primary = %s")
        params.append(payload.is_primary)

    if not fields:
        raise HTTPException(
            status_code=400,
            detail={"code": "NO_FIELDS", "message": "no fields to update", "details": {}},
        )

    sql = f"UPDATE cctv SET {', '.join(fields)} WHERE id = %s"
    params.append(cctv_id)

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

                cur.execute(sql, tuple(params))

                cur.execute(
                    """
                    SELECT id, group_no, cctv_index, device_id, location, status, is_primary, created_at, updated_at
                    FROM cctv
                    WHERE id = %s
                    """,
                    (cctv_id,),
                )
                updated = cur.fetchone()
        finally:
            conn.close()

        return {"ok": True, "data": {"item": updated}}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{cctv_id}")
def delete_cctv(cctv_id: int):
    """
    CCTV 삭제 (정책: 비활성화 없이 DELETE만)
    - 단, event 등에서 참조 중이면 FK 때문에 삭제가 거절됨 → 409로 명확히 반환
    """
    if cctv_id < 1:
        raise HTTPException(status_code=400, detail="cctv_id must be >= 1")

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT id, group_no, cctv_index FROM cctv WHERE id=%s", (cctv_id,))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(
                        status_code=404,
                        detail={"code": "CCTV_NOT_FOUND", "message": "cctv not found", "details": {"cctv_id": cctv_id}},
                    )

                try:
                    cur.execute("DELETE FROM cctv WHERE id=%s", (cctv_id,))
                except pymysql.err.IntegrityError:
                    # ✅ FK constraint (event → cctv) 등으로 삭제 불가
                    raise HTTPException(
                        status_code=409,
                        detail={
                            "code": "CCTV_DELETE_CONFLICT",
                            "message": "CCTV is referenced by other records (e.g. events). Delete related records first.",
                            "details": {"cctv_id": cctv_id, "group_no": row.get("group_no"), "cctv_index": row.get("cctv_index")},
                        },
                    )
        finally:
            conn.close()

        return {"ok": True, "deleted_id": cctv_id}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
