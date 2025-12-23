# backend/app/routers/sms_send.py
import json
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import get_conn
from app.services.sms import (
    enabled_sms_targets,
    sms_provider_send_stub,
    insert_sms_action_log,
)

router = APIRouter(tags=["sms"])


class SmsSendIn(BaseModel):
    event_id: int = Field(..., ge=1)
    template_id: int | None = Field(default=None, ge=1)
    message: str = Field(..., min_length=1, max_length=500)
    dry_run: bool = Field(True)


@router.post("/api/sms/send")
def send_sms(payload: SmsSendIn):
    """
    수동 SMS 발송 (CCTV 상세화면 버튼용)
    - 정책(B안): employees.sms_enabled=1 직원만 발송 대상(자동/수동 공통)
    - dry_run 기본 true
    - SEND_SMS 로그는 항상 event_action_log에 남김(성공/실패 모두)
    """
    conn = None
    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                # 1) 이벤트 존재 확인 (없으면 404)
                cur.execute(
                    "SELECT id, cctv_id, level, status FROM event WHERE id=%s",
                    (payload.event_id,),
                )
                ev = cur.fetchone()
                if not ev:
                    raise HTTPException(
                        status_code=404,
                        detail={
                            "code": "EVENT_NOT_FOUND",
                            "message": "event not found",
                            "details": {"event_id": payload.event_id},
                        },
                    )

                # 1-1) 메시지 확정: template_id 있으면 DB 템플릿 사용(active=1만)
                final_message = payload.message
                if payload.template_id is not None:
                    cur.execute(
                        "SELECT id, message_format, active FROM kakao_template WHERE id=%s",
                        (payload.template_id,),
                    )
                    tpl = cur.fetchone()
                    if not tpl:
                        raise HTTPException(
                            status_code=404,
                            detail={
                                "code": "TEMPLATE_NOT_FOUND",
                                "message": "template not found",
                                "details": {"template_id": payload.template_id},
                            },
                        )
                    if int(tpl["active"]) != 1:
                        raise HTTPException(
                            status_code=409,
                            detail={
                                "code": "TEMPLATE_INACTIVE",
                                "message": "template is inactive",
                                "details": {"template_id": payload.template_id},
                            },
                        )
                    final_message = tpl["message_format"]

                # 2) 발송 대상 필터링 (sms_enabled=1만)
                targets_all, targets_enabled = enabled_sms_targets(cur=cur)

                # 3) 결과 구성(로그 포함)
                result = {
                    "event_id": payload.event_id,
                    "dry_run": bool(payload.dry_run),
                    "target_total": len(targets_all),
                    "target_enabled": len(targets_enabled),
                    "sent": 0,
                    "skipped_disabled": len(targets_all) - len(targets_enabled),
                    "reason": "MANUAL_SEND",
                    "template_id": payload.template_id,
                    "message_used": final_message,
                }

                # 4) 대상 0명이면 409 (정책상 발송 불가) + 로그는 남김
                if len(targets_enabled) == 0:
                    insert_sms_action_log(cur, payload.event_id, "MANUAL", result)
                    conn.commit()
                    raise HTTPException(
                        status_code=409,
                        detail={
                            "code": "NO_TARGET_ENABLED",
                            "message": "No employees are enabled for SMS sending",
                            "details": {"enabled_count": 0},
                        },
                    )

                # 5) dry_run=false면 Stub 발송 처리
                if not payload.dry_run:
                    provider_res = sms_provider_send_stub(targets_enabled, final_message)
                    result["provider"] = provider_res.get("provider", "STUB")
                    result["sent"] = int(provider_res.get("sent", 0))
                    result["provider_items"] = provider_res.get("items", [])
                else:
                    result["provider"] = "DRY_RUN"
                    result["sent"] = 0

                # 6) 로그 기록은 항상 남김
                insert_sms_action_log(cur, payload.event_id, "MANUAL", result)

                conn.commit()
                return {"ok": True, "data": result}

        finally:
            if conn is not None:
                conn.close()

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
