# backend/app/routers/sms_templates.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import get_conn

router = APIRouter(tags=["sms-templates"])


class SmsTemplateCreateIn(BaseModel):
    template_no: int = Field(ge=1, le=999999999)
    title: str = Field(min_length=1, max_length=50)
    message_format: str = Field(min_length=1)
    is_auto_send: bool = False
    active: bool = True


class SmsTemplateUpdateIn(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=50)
    message_format: str | None = Field(default=None, min_length=1)
    is_auto_send: bool | None = None
    active: bool | None = None


@router.get("/api/sms/templates")
def list_sms_templates(active: int | None = None):
    # active: 1/0 필터 (옵션)
    sql = """
    SELECT
      id AS template_id,
      template_no,
      title,
      message_format,
      is_auto_send,
      active
    FROM kakao_template
    """
    params = []
    if active is not None:
        if active not in (0, 1):
            raise HTTPException(status_code=400, detail="active must be 0 or 1")
        sql += " WHERE active=%s"
        params.append(active)

    sql += " ORDER BY template_no ASC"

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, tuple(params))
                rows = cur.fetchall() or []
        finally:
            conn.close()

        return {"ok": True, "data": {"count": len(rows), "items": rows}}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/sms/templates")
def create_sms_template(body: SmsTemplateCreateIn):
    title = (body.title or "").strip()
    if not title:
        raise HTTPException(
            status_code=422,
            detail={"code": "VALIDATION_ERROR", "message": "title must not be empty", "details": {}},
        )

    msg = (body.message_format or "").strip()
    if not msg:
        raise HTTPException(
            status_code=422,
            detail={"code": "VALIDATION_ERROR", "message": "message_format must not be empty", "details": {}},
        )

    is_auto_send_val = 1 if bool(body.is_auto_send) else 0
    active_val = 1 if bool(body.active) else 0

    sql_dup = "SELECT id FROM kakao_template WHERE template_no=%s LIMIT 1"
    sql_ins = """
    INSERT INTO kakao_template (template_no, title, message_format, is_auto_send, active)
    VALUES (%s, %s, %s, %s, %s)
    """
    sql_sel = """
    SELECT
      id AS template_id,
      template_no,
      title,
      message_format,
      is_auto_send,
      active
    FROM kakao_template
    WHERE id=%s
    """

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql_dup, (body.template_no,))
                if cur.fetchone():
                    raise HTTPException(
                        status_code=409,
                        detail={
                            "code": "TEMPLATE_NO_DUPLICATE",
                            "message": "template_no already exists",
                            "details": {"template_no": body.template_no},
                        },
                    )

                cur.execute(sql_ins, (body.template_no, title, msg, is_auto_send_val, active_val))
                new_id = cur.lastrowid

                cur.execute(sql_sel, (new_id,))
                item = cur.fetchone()

            conn.commit()
        finally:
            conn.close()

        return {"ok": True, "data": {"item": item}}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/api/sms/templates/{template_id}")
def update_sms_template(template_id: int, body: SmsTemplateUpdateIn):
    if template_id < 1:
        raise HTTPException(status_code=400, detail="template_id must be >= 1")

    sql_sel = """
    SELECT
      id AS template_id,
      template_no,
      title,
      message_format,
      is_auto_send,
      active
    FROM kakao_template
    WHERE id=%s
    """

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql_sel, (template_id,))
                current = cur.fetchone()
                if not current:
                    raise HTTPException(
                        status_code=404,
                        detail={
                            "code": "TEMPLATE_NOT_FOUND",
                            "message": "template not found",
                            "details": {"template_id": template_id},
                        },
                    )

                new_title = current["title"]
                new_msg = current["message_format"]
                new_auto = current["is_auto_send"]
                new_active = current["active"]

                if body.title is not None:
                    t = body.title.strip()
                    if not t:
                        raise HTTPException(
                            status_code=422,
                            detail={"code": "VALIDATION_ERROR", "message": "title must not be empty", "details": {}},
                        )
                    new_title = t

                if body.message_format is not None:
                    m = body.message_format.strip()
                    if not m:
                        raise HTTPException(
                            status_code=422,
                            detail={"code": "VALIDATION_ERROR", "message": "message_format must not be empty", "details": {}},
                        )
                    new_msg = m

                if body.is_auto_send is not None:
                    new_auto = 1 if bool(body.is_auto_send) else 0

                if body.active is not None:
                    new_active = 1 if bool(body.active) else 0

                sql_upd = """
                UPDATE kakao_template
                SET title=%s, message_format=%s, is_auto_send=%s, active=%s
                WHERE id=%s
                """
                cur.execute(sql_upd, (new_title, new_msg, new_auto, new_active, template_id))

                cur.execute(sql_sel, (template_id,))
                updated = cur.fetchone()

            conn.commit()
        finally:
            conn.close()

        return {"ok": True, "data": {"item": updated}}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/sms/templates/{template_id}")
def delete_sms_template(template_id: int):
    if template_id < 1:
        raise HTTPException(status_code=400, detail="template_id must be >= 1")

    sql_exists = "SELECT id FROM kakao_template WHERE id=%s"
    sql_del = "DELETE FROM kakao_template WHERE id=%s"

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql_exists, (template_id,))
                if not cur.fetchone():
                    raise HTTPException(
                        status_code=404,
                        detail={
                            "code": "TEMPLATE_NOT_FOUND",
                            "message": "template not found",
                            "details": {"template_id": template_id},
                        },
                    )
                cur.execute(sql_del, (template_id,))
            conn.commit()
        finally:
            conn.close()

        return {"ok": True, "data": None}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
