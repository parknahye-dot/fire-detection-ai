# backend/app/routers/sms_send.py
from __future__ import annotations

import os
import uuid
import json
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import get_conn
from app.services.sms import (
    enabled_sms_targets,
    send_sms,
    manual_cooldown_blocked,
    render_sms_template,
    build_sms_vars_from_event,
    send_sms_no_event,
)

router = APIRouter(prefix="/api/sms", tags=["sms"])


def _env_int(key: str, default: str = "0") -> int:
    try:
        return int(os.getenv(key, default).strip())
    except Exception:
        return int(default)


def _as_json(v) -> str:
    # MySQL JSON 컬럼에 넣기 위한 안전한 문자열화
    try:
        return json.dumps(v, ensure_ascii=False, separators=(",", ":"))
    except Exception:
        return json.dumps({"_raw": str(v)}, ensure_ascii=False, separators=(",", ":"))


def _has_column(cur, table: str, column: str) -> bool:
    """
    DB 테이블에 특정 컬럼이 존재하는지 런타임에 확인.
    - request_id 컬럼이 없는 환경에서도 500 없이 동작시키기 위한 최소 장치
    """
    cur.execute(
        """
        SELECT 1
        FROM INFORMATION_SCHEMA.COLUMNS
        WHERE TABLE_SCHEMA = DATABASE()
          AND TABLE_NAME = %s
          AND COLUMN_NAME = %s
        LIMIT 1
        """.strip(),
        (table, column),
    )
    return cur.fetchone() is not None


def _severity_text(level: int | None) -> str:
    """
    정책 고정:
    - 0단계(이벤트 없음 / 또는 level=0): 이상없음
    - 1단계: 화재의심
    - 2단계: 화재경보
    """
    lv = int(level or 0)
    if lv <= 0:
        return "이상없음"
    if lv == 1:
        return "화재의심"
    return "화재경보"


def _normalize_template_text(tpl: str) -> str:
    """
    템플릿 치환 실패 방지:
    - CR(\r) 제거: DB에 \r이 섞이면 "{severity}\r" 같은 형태가 되어 replace가 실패할 수 있음
    - "\\n" 문자열을 실제 개행 "\n"으로 변환: 템플릿이 escape된 채 저장된 케이스 방지
    """
    s = tpl or ""
    s = s.replace("\r", "")
    s = s.replace("\\n", "\n")
    return s


def _get_active_kakao_template_id_by_no(cur, template_no: int) -> int:
    """
    kakao_template(template_no, active=1)에서 현재 활성 템플릿 id를 가져온다.
    - 없으면 404
    """
    cur.execute(
        """
        SELECT id
        FROM kakao_template
        WHERE template_no=%s AND active=1
        ORDER BY id DESC
        LIMIT 1
        """.strip(),
        (template_no,),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "TEMPLATE_NOT_FOUND",
                "message": "active template not found",
                "details": {"template_no": template_no},
            },
        )
    # DictCursor 기준
    return int(row.get("id"))


def _get_kakao_template_by_id(cur, template_id: int) -> dict:
    cur.execute(
        """
        SELECT id, template_no, title, message_format, is_auto_send, active
        FROM kakao_template
        WHERE id=%s
        LIMIT 1
        """.strip(),
        (template_id,),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "TEMPLATE_NOT_FOUND",
                "message": "template not found",
                "details": {"template_id": template_id},
            },
        )
    return row


def _pick_template_no_by_level(level: int) -> int:
    # 정책(변경 금지): 0~1 => 경고(1), 2 => 화재(2)
    return 2 if int(level) == 2 else 1


def _build_sms_vars_from_cctv(cur, cctv_id: int) -> dict:
    """
    0단계 manual-send: cctv_id 기반 변수 생성.

    ✅ 템플릿 치환 안정화를 위해 최소 핵심 키를 반드시 제공:
    - {location}
    - {time}      (HH:MM:SS)
    - {severity}  (0단계=이상없음)
    - {cctv_name} (group_no-cctv_index)
    """
    cur.execute(
        """
        SELECT id, group_no, cctv_index, device_id, location, status
        FROM cctv
        WHERE id=%s
        LIMIT 1
        """.strip(),
        (cctv_id,),
    )
    row = cur.fetchone()
    if not row:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "CCTV_NOT_FOUND",
                "message": "cctv not found",
                "details": {"cctv_id": cctv_id},
            },
        )

    now = datetime.now()
    group_no = row.get("group_no")
    cctv_index = row.get("cctv_index")
    cctv_name = ""
    if group_no is not None and cctv_index is not None:
        cctv_name = f"{int(group_no)}-{int(cctv_index)}"

    return {
        # 템플릿 핵심키
        "location": row.get("location") or "",
        "time": now.strftime("%H:%M:%S"),
        "severity": _severity_text(0),  # 0단계는 이상없음
        "cctv_name": cctv_name,
        # 확장 키(향후 템플릿에서 쓸 수 있음)
        "cctv_id": int(row["id"]),
        "group_no": int(group_no) if group_no is not None else 0,
        "cctv_index": int(cctv_index) if cctv_index is not None else 0,
        "device_id": row.get("device_id") or "",
        "status": row.get("status") or "",
        "ts": now.strftime("%Y-%m-%d %H:%M:%S"),
        "date": now.strftime("%Y-%m-%d"),
    }


class SmsSendIn(BaseModel):
    event_id: int = Field(..., ge=1)
    # ⚠️ FE가 보내더라도 Backend에서 무시(정책: Backend 강제)
    template_id: int | None = Field(None, ge=1)
    message: str | None = Field(default=None, min_length=1, max_length=500)
    dry_run: bool = Field(True)


class SmsManualSendIn(BaseModel):
    """
    ✅ 이벤트 없이 수동 발송(0단계)
    - 정책: cctv_id 기반 + 경고 템플릿(template_no=1) 강제
    - FE가 message/template_id를 보내더라도 Backend에서 무시
    """
    cctv_id: int = Field(..., ge=1)
    template_id: int | None = Field(None, ge=1)  # 무시
    message: str | None = Field(default=None, min_length=1, max_length=500)  # 무시
    dry_run: bool = Field(True)


@router.post("/send")
def send_sms_api(payload: SmsSendIn):
    """
    수동 SMS 발송 (이벤트 기반)

    ✅ 정책(변경 금지):
    - template 선택은 Backend가 강제한다.
      - event.level 0~1 => 경고(template_no=1)
      - event.level 2   => 화재(template_no=2)
    - FE가 보내는 template_id/message는 무시한다.
    - event.selected_template_id는 사용/갱신하지 않는다.
    """
    cooldown_sec = _env_int("SMS_MANUAL_COOLDOWN_SEC", "0")
    request_id = str(uuid.uuid4())

    conn = None
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            # 1) event 존재 확인 (level만 필요)
            cur.execute("SELECT id, level FROM event WHERE id=%s", (payload.event_id,))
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

            level = int(ev.get("level") or 0)

            # 2) 쿨다운 멱등(중복 로그 방지)
            blocked, remaining, last_at = manual_cooldown_blocked(cur, payload.event_id, cooldown_sec)
            if blocked:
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
                        "template_no": _pick_template_no_by_level(level),
                        "severity": _severity_text(level),
                    },
                }

            # 3) 템플릿 강제 선택
            template_no = _pick_template_no_by_level(level)
            chosen_template_id = _get_active_kakao_template_id_by_no(cur, template_no)
            used_template = _get_kakao_template_by_id(cur, chosen_template_id)

            # 4) 메시지 생성(이벤트 vars 기반) + ✅ severity 강제 주입
            vars_map = build_sms_vars_from_event(cur, payload.event_id) or {}

            # time 포맷 보정: "YYYY-MM-DD HH:MM:SS" -> "HH:MM:SS" (있을 때만)
            t = str(vars_map.get("time") or "")
            if " " in t:
                vars_map["time"] = t.split(" ")[-1]

            # ✅ 단계 문구 강제
            vars_map["severity"] = _severity_text(level)

            # ✅ 템플릿 문자열 정규화
            tpl = _normalize_template_text(used_template.get("message_format") or "")
            final_message = render_sms_template(tpl, vars_map).strip()

            if not final_message:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "code": "TEMPLATE_RENDER_EMPTY",
                        "message": "rendered message is empty",
                        "details": {"template_id": chosen_template_id, "template_no": template_no},
                    },
                )

            if len(final_message) > 500:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "code": "MESSAGE_TOO_LONG",
                        "message": "rendered message exceeds 500 chars",
                        "details": {"length": len(final_message), "template_id": chosen_template_id},
                    },
                )

            # 5) 대상 조회(정책: sms_enabled=1만)
            targets_all, targets_enabled = enabled_sms_targets(cur=cur)

            # 6) send_sms() 호출 (dry_run이어도 1회 로그 남김: event_action_log)
            result = send_sms(
                cur=cur,
                event_id=payload.event_id,
                mode="MANUAL",
                message=final_message,
                targets=targets_enabled,
                dry_run=payload.dry_run,
                request_id=request_id,
            )

            # 7) kakao_send_log 기록 (event_id NOT NULL)
            log_table = "kakao_send_log"
            if _has_column(cur, log_table, "request_id"):
                cur.execute(
                    """
                    INSERT INTO kakao_send_log
                      (event_id, template_id, user_id, request_id, send_type, is_force_send, result_json)
                    VALUES
                      (%s, %s, %s, %s, %s, %s, %s)
                    """.strip(),
                    (
                        payload.event_id,
                        int(chosen_template_id),
                        None,
                        request_id,
                        "MANUAL",
                        1,
                        _as_json(result),
                    ),
                )
            else:
                # ✅ request_id 컬럼이 없으면 제외하고 INSERT
                cur.execute(
                    """
                    INSERT INTO kakao_send_log
                      (event_id, template_id, user_id, send_type, is_force_send, result_json)
                    VALUES
                      (%s, %s, %s, %s, %s, %s)
                    """.strip(),
                    (
                        payload.event_id,
                        int(chosen_template_id),
                        None,
                        "MANUAL",
                        1,
                        _as_json(result),
                    ),
                )

        conn.commit()

        result.update(
            {
                "event_id": payload.event_id,
                "template_id": int(chosen_template_id),
                "template_no": template_no,
                "severity": _severity_text(level),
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


@router.post("/manual-send")
def manual_send_no_event(payload: SmsManualSendIn):
    """
    ✅ 이벤트 없이 수동발송 (0단계)

    ✅ 정책(변경 금지):
    - cctv_id 기반
    - 경고 템플릿(template_no=1) 강제
    - FE의 message/template_id는 무시
    - kakao_send_log에 event_id NULL로 기록
    """
    request_id = str(uuid.uuid4())

    conn = None
    try:
        conn = get_conn()
        with conn.cursor() as cur:
            # 1) 템플릿 강제 선택: 경고(template_no=1)
            template_no = 1
            chosen_template_id = _get_active_kakao_template_id_by_no(cur, template_no)
            used_template = _get_kakao_template_by_id(cur, chosen_template_id)

            # 2) cctv_id 기반 vars 생성 후 렌더 (✅ severity=이상없음 강제 포함)
            vars_map = _build_sms_vars_from_cctv(cur, int(payload.cctv_id))

            # ✅ 템플릿 문자열 정규화
            tpl = _normalize_template_text(used_template.get("message_format") or "")
            final_message = render_sms_template(tpl, vars_map).strip()

            if not final_message:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "code": "TEMPLATE_RENDER_EMPTY",
                        "message": "rendered message is empty",
                        "details": {"template_id": chosen_template_id, "template_no": template_no},
                    },
                )

            if len(final_message) > 500:
                raise HTTPException(
                    status_code=422,
                    detail={
                        "code": "MESSAGE_TOO_LONG",
                        "message": "rendered message exceeds 500 chars",
                        "details": {"length": len(final_message), "template_id": chosen_template_id},
                    },
                )

            # 3) 대상 조회(정책: sms_enabled=1만)
            targets_all, targets_enabled = enabled_sms_targets(cur=cur)

            # 4) 실제 처리 (dry_run 포함)
            result = send_sms_no_event(
                targets=targets_enabled,
                message=final_message,
                dry_run=payload.dry_run,
                request_id=request_id,
            )

            # 5) kakao_send_log 기록 (event_id NULL)
            log_table = "kakao_send_log"
            if _has_column(cur, log_table, "request_id"):
                cur.execute(
                    """
                    INSERT INTO kakao_send_log
                      (event_id, template_id, user_id, request_id, send_type, is_force_send, result_json)
                    VALUES
                      (%s, %s, %s, %s, %s, %s, %s)
                    """.strip(),
                    (
                        None,
                        int(chosen_template_id),
                        None,
                        request_id,
                        "MANUAL",
                        1,
                        _as_json(result),
                    ),
                )
            else:
                # ✅ request_id 컬럼이 없으면 제외하고 INSERT
                cur.execute(
                    """
                    INSERT INTO kakao_send_log
                      (event_id, template_id, user_id, send_type, is_force_send, result_json)
                    VALUES
                      (%s, %s, %s, %s, %s, %s)
                    """.strip(),
                    (
                        None,
                        int(chosen_template_id),
                        None,
                        "MANUAL",
                        1,
                        _as_json(result),
                    ),
                )

        conn.commit()

        result.update(
            {
                "event_id": None,
                "cctv_id": int(payload.cctv_id),
                "template_id": int(chosen_template_id),
                "template_no": template_no,
                "severity": _severity_text(0),
                "target_total": len(targets_all),
                "target_enabled": len(targets_enabled),
                "skipped_disabled": len(targets_all) - len(targets_enabled),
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
