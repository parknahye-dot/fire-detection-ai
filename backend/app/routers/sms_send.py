import os
import uuid
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import get_conn
from app.services.sms import (
    enabled_sms_targets,
    send_sms,
    manual_cooldown_blocked,
)

router = APIRouter(prefix="/api/sms", tags=["sms"])


def _env_int(key: str, default: str = "0") -> int:
    try:
        return int(os.getenv(key, default).strip())
    except Exception:
        return int(default)


class SmsSendIn(BaseModel):
    event_id: int = Field(..., ge=1)
    template_id: int | None = Field(None, ge=1)
    message: str = Field(..., min_length=1, max_length=500)
    dry_run: bool = Field(True)


@router.post("/send")
def send_sms_api(payload: SmsSendIn):
    """
    수동 SMS 발송

    ✅ 목표 동작:
    - 첫 요청(쿨다운 밖): dry_run이라도 SEND_SMS 로그 1개 남김
    - 쿨다운 내 중복 요청: send_sms() 호출 자체를 막아 "중복 로그" 방지
    """
    cooldown_sec = _env_int("SMS_MANUAL_COOLDOWN_SEC", "0")
    request_id = str(uuid.uuid4())

    conn = None
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            # event 존재 확인
            cur.execute("SELECT id FROM event WHERE id=%s", (payload.event_id,))
            if not cur.fetchone():
                raise HTTPException(
                    status_code=404,
                    detail={
                        "code": "EVENT_NOT_FOUND",
                        "message": "event not found",
                        "details": {"event_id": payload.event_id},
                    },
                )

            # ✅ 쿨다운 멱등(중복 로그 방지)
            blocked, remaining, last_at = manual_cooldown_blocked(cur, payload.event_id, cooldown_sec)
            if blocked:
                # 여기서는 DB에 아무것도 쓰지 않음(중복 로그 방지 목적)
                return {
                    "ok": True,
                    "data": {
                        "request_id": request_id,
                        "mode": "MANUAL",
                        "blocked": True,
                        "block_reason": "MANUAL_COOLDOWN",
                        "cooldown_sec": cooldown_sec,
                        "remaining_sec": remaining,
                        "last_sent_at": str(last_at) if last_at else None,
                        "event_id": payload.event_id,
                        "template_id": payload.template_id,
                    },
                }

            # ✅ 여기까지 왔으면 "첫 시도" → dry_run이어도 send_sms()를 호출해서 로그를 1개 남긴다
            targets_all, targets_enabled = enabled_sms_targets(cur=cur)

            result = send_sms(
                cur=cur,
                event_id=payload.event_id,
                mode="MANUAL",
                message=payload.message,
                targets=targets_enabled,
                dry_run=payload.dry_run,
                request_id=request_id,
            )

        # ✅ send_sms()가 INSERT를 했으니 commit은 반드시 수행
        conn.commit()

        # FE 메타
        result.update(
            {
                "event_id": payload.event_id,
                "template_id": payload.template_id,
                "target_total": len(targets_all),
                "target_enabled": len(targets_enabled),
                "skipped_disabled": len(targets_all) - len(targets_enabled),
                "cooldown_sec": cooldown_sec,
            }
        )
        return {"ok": True, "data": result}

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
