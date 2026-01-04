# backend/app/routers/employees.py
import re
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import get_conn

router = APIRouter(tags=["employees"])


class SmsEnabledUpdateIn(BaseModel):
    sms_enabled: bool


class EmployeeCreateIn(BaseModel):
    name: str = Field(min_length=1, max_length=50)
    phone_number: str = Field(min_length=8, max_length=20)
    sms_enabled: bool = True
    department: str | None = Field(default=None, max_length=100)
    position: str | None = Field(default=None, max_length=100)


class EmployeeUpdateIn(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=50)
    phone_number: str | None = Field(default=None, min_length=8, max_length=20)
    sms_enabled: bool | None = None
    department: str | None = Field(default=None, max_length=100)
    position: str | None = Field(default=None, max_length=100)


def _normalize_phone(phone: str) -> str:
    # 통일: 숫자만 저장 (010-1234-5678 -> 01012345678)
    digits = re.sub(r"\D", "", phone or "")
    if not (8 <= len(digits) <= 20):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "invalid phone_number format",
                "details": {"phone_number": phone},
            },
        )
    return digits


def _normalize_text(v: str | None, *, max_len: int) -> str | None:
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    if len(s) > max_len:
        return s[:max_len]
    return s


SELECT_BASE = """
SELECT
  id AS employee_id,
  name,
  phone_number,
  sms_enabled,
  department,
  position
FROM employees
"""


@router.get("/api/employees")
def list_employees():
    sql = SELECT_BASE + " ORDER BY id ASC"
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


@router.get("/api/employees/{employee_id}")
def get_employee(employee_id: int):
    if employee_id < 1:
        raise HTTPException(status_code=400, detail="employee_id must be >= 1")

    sql = SELECT_BASE + " WHERE id = %s"
    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, (employee_id,))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(
                        status_code=404,
                        detail={
                            "code": "EMPLOYEE_NOT_FOUND",
                            "message": "employee not found",
                            "details": {"employee_id": employee_id},
                        },
                    )
        finally:
            conn.close()

        return {"ok": True, "data": {"item": row}}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/api/employees")
def create_employee(body: EmployeeCreateIn):
    name = (body.name or "").strip()
    if not name:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "VALIDATION_ERROR",
                "message": "name must not be empty",
                "details": {},
            },
        )

    phone = _normalize_phone(body.phone_number)
    sms_enabled_val = 1 if bool(body.sms_enabled) else 0
    dept = _normalize_text(body.department, max_len=100)
    pos = _normalize_text(body.position, max_len=100)

    sql_dup = "SELECT id FROM employees WHERE phone_number=%s LIMIT 1"
    sql_ins = """
    INSERT INTO employees (name, phone_number, sms_enabled, department, position)
    VALUES (%s, %s, %s, %s, %s)
    """
    sql_sel = SELECT_BASE + " WHERE id=%s"

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql_dup, (phone,))
                if cur.fetchone():
                    raise HTTPException(
                        status_code=409,
                        detail={
                            "code": "EMPLOYEE_PHONE_DUPLICATE",
                            "message": "phone_number already exists",
                            "details": {"phone_number": phone},
                        },
                    )

                cur.execute(sql_ins, (name, phone, sms_enabled_val, dept, pos))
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


@router.patch("/api/employees/{employee_id}/sms-enabled")
def update_employee_sms_enabled(employee_id: int, body: SmsEnabledUpdateIn):
    if employee_id < 1:
        raise HTTPException(status_code=400, detail="employee_id must be >= 1")

    sql_select = SELECT_BASE + " WHERE id = %s"
    sql_update = "UPDATE employees SET sms_enabled=%s WHERE id=%s"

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


@router.patch("/api/employees/{employee_id}")
def update_employee(employee_id: int, body: EmployeeUpdateIn):
    if employee_id < 1:
        raise HTTPException(status_code=400, detail="employee_id must be >= 1")

    sql_select = SELECT_BASE + " WHERE id=%s"

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql_select, (employee_id,))
                current = cur.fetchone()
                if not current:
                    raise HTTPException(
                        status_code=404,
                        detail={
                            "code": "EMPLOYEE_NOT_FOUND",
                            "message": "employee not found",
                            "details": {"employee_id": employee_id},
                        },
                    )

                new_name = current["name"]
                new_phone = current["phone_number"]
                new_sms = current["sms_enabled"]
                new_dept = current.get("department")
                new_pos = current.get("position")

                if body.name is not None:
                    nn = body.name.strip()
                    if not nn:
                        raise HTTPException(
                            status_code=422,
                            detail={
                                "code": "VALIDATION_ERROR",
                                "message": "name must not be empty",
                                "details": {},
                            },
                        )
                    new_name = nn

                if body.phone_number is not None:
                    new_phone = _normalize_phone(body.phone_number)

                    sql_dup = "SELECT id FROM employees WHERE phone_number=%s AND id<>%s LIMIT 1"
                    cur.execute(sql_dup, (new_phone, employee_id))
                    if cur.fetchone():
                        raise HTTPException(
                            status_code=409,
                            detail={
                                "code": "EMPLOYEE_PHONE_DUPLICATE",
                                "message": "phone_number already exists",
                                "details": {"phone_number": new_phone},
                            },
                        )

                if body.sms_enabled is not None:
                    new_sms = 1 if bool(body.sms_enabled) else 0

                # ✅ department/position: 빈 문자열이면 NULL로 저장
                if body.department is not None:
                    new_dept = _normalize_text(body.department, max_len=100)
                if body.position is not None:
                    new_pos = _normalize_text(body.position, max_len=100)

                sql_update = """
                UPDATE employees
                SET name=%s, phone_number=%s, sms_enabled=%s, department=%s, position=%s
                WHERE id=%s
                """
                cur.execute(sql_update, (new_name, new_phone, new_sms, new_dept, new_pos, employee_id))

                cur.execute(sql_select, (employee_id,))
                updated = cur.fetchone()

            conn.commit()
        finally:
            conn.close()

        return {"ok": True, "data": {"item": updated}}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/api/employees/{employee_id}")
def delete_employee(employee_id: int):
    if employee_id < 1:
        raise HTTPException(status_code=400, detail="employee_id must be >= 1")

    sql_exists = "SELECT id FROM employees WHERE id=%s"
    sql_del = "DELETE FROM employees WHERE id=%s"

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql_exists, (employee_id,))
                if not cur.fetchone():
                    raise HTTPException(
                        status_code=404,
                        detail={
                            "code": "EMPLOYEE_NOT_FOUND",
                            "message": "employee not found",
                            "details": {"employee_id": employee_id},
                        },
                    )

                cur.execute(sql_del, (employee_id,))
            conn.commit()
        finally:
            conn.close()

        return {"ok": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
