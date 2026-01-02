# backend/app/routers/system_setting.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.db import get_conn

router = APIRouter(prefix="/api/settings", tags=["system-setting"])

KEY_SMS_AUTO_ENABLED = "SMS_AUTO_ENABLED"


class SmsAutoEnabledOut(BaseModel):
    enabled: bool


class SmsAutoEnabledUpdateIn(BaseModel):
    enabled: bool


def _to_bool(v: str) -> bool:
    return str(v).strip().lower() in ("1", "true", "yes", "y", "on")


@router.get("/sms-auto-enabled")
def get_sms_auto_enabled():
    """
    system_setting에서 SMS_AUTO_ENABLED 값을 조회한다.
    - 없으면 기본값 True(1)로 간주 (현재 compose 기본도 1)
    """
    sql = "SELECT `value` FROM system_setting WHERE `key`=%s LIMIT 1"
    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(sql, (KEY_SMS_AUTO_ENABLED,))
                row = cur.fetchone()
                if not row:
                    # 기본값: True
                    return {"ok": True, "data": SmsAutoEnabledOut(enabled=True).model_dump()}

                val = row.get("value") if isinstance(row, dict) else row[0]
                return {"ok": True, "data": SmsAutoEnabledOut(enabled=_to_bool(val)).model_dump()}
        finally:
            conn.close()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.patch("/sms-auto-enabled")
def update_sms_auto_enabled(body: SmsAutoEnabledUpdateIn):
    """
    system_setting에 SMS_AUTO_ENABLED 값을 UPSERT 한다.
    - enabled=True  -> value='1'
    - enabled=False -> value='0'
    """
    upsert = """
    INSERT INTO system_setting (`key`, `value`, `description`)
    VALUES (%s, %s, %s)
    ON DUPLICATE KEY UPDATE
      `value`=VALUES(`value`),
      `description`=VALUES(`description`)
    """
    val = "1" if bool(body.enabled) else "0"
    desc = "SMS auto send enabled (1=true, 0=false)"

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(upsert, (KEY_SMS_AUTO_ENABLED, val, desc))
            conn.commit()
        finally:
            conn.close()

        return {"ok": True, "data": SmsAutoEnabledOut(enabled=bool(body.enabled)).model_dump()}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
