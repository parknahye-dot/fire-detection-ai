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

@router.get("/resolve")
def resolve_cctv(group_no: int, slot_no: int):
    """
    (group_no, slot_no) -> cctv_id resolve
    - slot_no는 cctv_index로 매핑한다.
    - 있으면: {"ok": True, "data": {"cctv_id": <id>}}
    - 없으면: {"ok": False, "error": {...}}
    """
    if group_no < 1 or group_no > 16:
        raise HTTPException(status_code=400, detail="group_no must be between 1 and 16")
    if slot_no < 1 or slot_no > SLOTS_PER_GROUP:
        raise HTTPException(status_code=400, detail=f"slot_no must be between 1 and {SLOTS_PER_GROUP}")

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT id
                    FROM cctv
                    WHERE group_no=%s AND cctv_index=%s
                    """,
                    (group_no, slot_no),
                )
                row = cur.fetchone()
        finally:
            conn.close()

        if not row:
            return {
                "ok": False,
                "error": {
                    "code": "CCTV_NOT_FOUND",
                    "message": "cctv not found",
                    "details": {"group_no": group_no, "slot_no": slot_no},
                },
            }

        cctv_id = int(row["id"] if isinstance(row, dict) else row[0])
        return {"ok": True, "data": {"cctv_id": cctv_id}}

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("")
def create_cctv(payload: CctvCreateIn):
    """
    CCTV 등록 (UPSERT)
    - (group_no, cctv_index) 슬롯 row가 없으면 INSERT
    - 슬롯 row가 이미 있으면:
      - device_id가 비어있으면(CLEAR된 슬롯) UPDATE로 재등록 허용
      - device_id가 비어있지 않으면(이미 등록된 슬롯) 409
    """
    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                # ✅ 같은 슬롯이 있나 먼저 잠그고 확인
                cur.execute(
                    """
                    SELECT id, device_id
                    FROM cctv
                    WHERE group_no=%s AND cctv_index=%s
                    FOR UPDATE
                    """,
                    (payload.group_no, payload.cctv_index),
                )
                exist = cur.fetchone()

                if exist:
                    exist_id = int(exist["id"] if isinstance(exist, dict) else exist[0])
                    exist_device = (exist.get("device_id") if isinstance(exist, dict) else exist[1]) if exist else None
                    exist_device = (str(exist_device).strip() if exist_device is not None else "")

                    # ✅ 이미 등록된 슬롯이면 409 유지
                    if exist_device:
                        raise HTTPException(
                            status_code=409,
                            detail={
                                "code": "CCTV_SLOT_CONFLICT",
                                "message": "CCTV slot already exists (group_no, cctv_index)",
                                "details": {"group_no": payload.group_no, "cctv_index": payload.cctv_index},
                            },
                        )

                    # ✅ CLEAR된 슬롯이면 UPDATE로 “재등록” 처리
                    cur.execute(
                        """
                        UPDATE cctv
                        SET device_id=%s,
                            location=%s,
                            status=%s,
                            is_primary=%s
                        WHERE id=%s
                        """,
                        (
                            payload.device_id,
                            payload.location,
                            payload.status,
                            payload.is_primary,
                            exist_id,
                        ),
                    )

                    cur.execute(
                        """
                        SELECT id, group_no, cctv_index, device_id, location, status, is_primary, created_at, updated_at
                        FROM cctv
                        WHERE id=%s
                        """,
                        (exist_id,),
                    )
                    row = cur.fetchone()
                    return {"ok": True, "data": {"item": row, "action": "UPSERTED"}}

                # ✅ 슬롯 row가 없으면 INSERT
                cur.execute(
                    """
                    INSERT INTO cctv (group_no, cctv_index, device_id, location, status, is_primary)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    """,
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
                    WHERE id=%s
                    """,
                    (new_id,),
                )
                row = cur.fetchone()
                return {"ok": True, "data": {"item": row, "action": "CREATED"}}

        finally:
            conn.close()

    except HTTPException:
        raise
    except Exception as e:
        msg = str(e)
        # 혹시라도 유니크 충돌이 나면 409로 정리
        if "Duplicate entry" in msg:
            raise HTTPException(
                status_code=409,
                detail={
                    "code": "CCTV_SLOT_CONFLICT",
                    "message": "CCTV slot already exists (group_no, cctv_index)",
                    "details": {"group_no": payload.group_no, "cctv_index": payload.cctv_index},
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
    - 시연 정책: location(위치)만 수정 가능 (+ 상태/primary)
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
    CCTV 삭제 (슬롯 고정 정책: row 삭제 금지)
    - 실제 DELETE 대신 '빈 슬롯'으로 초기화(UPDATE)
    - 이렇게 해야 cctv.id가 고정되어, AI 이벤트/로그/파일 저장이 안정적으로 연결됨
    """
    if cctv_id < 1:
        raise HTTPException(status_code=400, detail="cctv_id must be >= 1")

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id, group_no, cctv_index, device_id FROM cctv WHERE id=%s FOR UPDATE",
                    (cctv_id,),
                )
                row = cur.fetchone()
                if not row:
                    raise HTTPException(
                        status_code=404,
                        detail={"code": "CCTV_NOT_FOUND", "message": "cctv not found", "details": {"cctv_id": cctv_id}},
                    )

                # ✅ 슬롯은 유지, 내용만 비움 (id 고정)
                cur.execute(
                    """
                    UPDATE cctv
                    SET device_id='', location=NULL, status='OFFLINE', is_primary=0
                    WHERE id=%s
                    """,
                    (cctv_id,),
                )
        finally:
            conn.close()

        return {"ok": True, "deleted_id": cctv_id, "action": "CLEARED"}

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))