# backend/app/routers/users.py
from __future__ import annotations

from typing import Any, Dict, Optional

import hashlib
import secrets

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.db import get_conn

router = APIRouter(prefix="/api/users", tags=["users"])


# =========================
# Row helpers (dict/tuple 안전)
# =========================
def _row_get(row, key: str, idx: int | None = None, default=None):
    """
    DictCursor(row: dict) / TupleCursor(row: tuple) 모두 안전 처리
    """
    if row is None:
        return default

    if isinstance(row, dict):
        return row.get(key, default)

    if idx is not None:
        try:
            return row[idx]
        except Exception:
            return default

    return default


# =========================
# Password hashing (stdlib only)
# =========================
_PBKDF2_ITER = 210_000  # 프로젝트 기준 고정


def _hash_password_pbkdf2_hex(password: str) -> str:
    """
    users.password_hash 저장 포맷(현재 users.py가 생성하는 방식으로 통일)
    포맷: pbkdf2_sha256$<iter>$<salt_hex>$<hash_hex>
    """
    salt = secrets.token_bytes(16)  # 16 bytes
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITER)
    return f"pbkdf2_sha256${_PBKDF2_ITER}${salt.hex()}${dk.hex()}"


# =========================
# Schemas
# =========================
class UserMeUpdateIn(BaseModel):
    company_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    department_name: Optional[str] = Field(default=None, min_length=1, max_length=100)
    phone_number: Optional[str] = Field(default=None, min_length=1, max_length=20)
    # ✅ 정책 B: 정보수정 탭에서도 new_password 허용
    new_password: Optional[str] = Field(default=None, min_length=8, max_length=255)


class ResetPasswordIn(BaseModel):
    # FE 주석: { userId, password }
    userId: str = Field(..., min_length=1, max_length=50)
    password: str = Field(..., min_length=8, max_length=255)


# =========================
# DB helpers
# =========================
def _fetch_first_user(cur) -> Optional[Dict[str, Any]]:
    """
    이 프로젝트 DB 기준(확정):
    - users 테이블만 존재
    - 컬럼: id, username, password_hash, company_name, department_name, phone_number
    """
    try:
        cur.execute(
            """
            SELECT id, username, company_name, department_name, phone_number
            FROM users
            ORDER BY id ASC
            LIMIT 1
            """
        )
        row = cur.fetchone()
        if row:
            return {"row": row}
    except Exception:
        return None
    return None


def _build_me_payload(row) -> Dict[str, Any]:
    return {
        "id": int(_row_get(row, "id", 0, 0)),
        "username": _row_get(row, "username", 1, None),
        "company_name": _row_get(row, "company_name", 2, None),
        "department_name": _row_get(row, "department_name", 3, None),
        "phone_number": _row_get(row, "phone_number", 4, None),
    }


# =========================
# Routes
# =========================
@router.get("/me")
def get_me():
    """
    FE용: 현재 사용자 1명 반환 (데모)
    - users 테이블 1건 반환
    - 없으면 ok=true, data=null (500 금지)
    """
    with get_conn() as conn:
        cur = conn.cursor()
        found = _fetch_first_user(cur)
        if not found:
            return {"ok": True, "data": None}
        return {"ok": True, "data": _build_me_payload(found["row"])}


@router.patch("/me")
def patch_me(payload: UserMeUpdateIn):
    """
    FE '정보 수정' 저장용
    - ID/username은 수정 불가
    - company_name/department_name/phone_number 업데이트
    - new_password가 오면 users.password_hash에 해시 저장(정책 B)
    - 어떤 경우든 500으로 FE UX 깨지지 않게 처리
    """
    with get_conn() as conn:
        cur = conn.cursor()

        found = _fetch_first_user(cur)
        if not found:
            return {"ok": True, "data": None}

        row = found["row"]
        user_id = int(_row_get(row, "id", 0, 0))

        sets = []
        params = []

        if payload.company_name is not None:
            sets.append("company_name=%s")
            params.append(payload.company_name)

        if payload.department_name is not None:
            sets.append("department_name=%s")
            params.append(payload.department_name)

        if payload.phone_number is not None:
            sets.append("phone_number=%s")
            params.append(payload.phone_number)

        if payload.new_password is not None:
            pw_hash = _hash_password_pbkdf2_hex(payload.new_password)
            sets.append("password_hash=%s")
            params.append(pw_hash)

        if not sets:
            return get_me()

        params.append(user_id)

        try:
            cur.execute(
                f"""
                UPDATE users
                SET {", ".join(sets)}
                WHERE id=%s
                """,
                tuple(params),
            )
            conn.commit()
        except Exception:
            return {"ok": True, "data": None}

        return get_me()


@router.post("/reset-password")
def reset_password(payload: ResetPasswordIn):
    """
    ResetPW.vue 연동용
    - POST /api/users/reset-password
      { userId, password }

    userId 처리:
    - 숫자면 users.id
    - 아니면 users.username
    """
    with get_conn() as conn:
        cur = conn.cursor()

        pw_hash = _hash_password_pbkdf2_hex(payload.password)

        try:
            uid_str = payload.userId.strip()
            if uid_str.isdigit():
                cur.execute(
                    """
                    UPDATE users
                    SET password_hash=%s
                    WHERE id=%s
                    """,
                    (pw_hash, int(uid_str)),
                )
            else:
                cur.execute(
                    """
                    UPDATE users
                    SET password_hash=%s
                    WHERE username=%s
                    """,
                    (pw_hash, uid_str),
                )

            conn.commit()
        except Exception:
            return {"ok": True, "data": {"updated": False}}

        updated = bool(getattr(cur, "rowcount", 0))
        return {"ok": True, "data": {"updated": updated}}
