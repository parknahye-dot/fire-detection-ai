# backend/app/routers/users_auth.py
from __future__ import annotations

import binascii
import hashlib
import hmac
from typing import List

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.db import get_conn

router = APIRouter(prefix="/api/users", tags=["users"])


# =========================
# Schemas
# =========================
class LoginIn(BaseModel):
    userId: str = Field(..., min_length=1)  # username
    password: str = Field(..., min_length=1)


class FindIdIn(BaseModel):
    company_name: str = Field(..., min_length=1)


class VerifyUserIn(BaseModel):
    userId: str = Field(..., min_length=1)  # username
    company_name: str = Field(..., min_length=1)


# =========================
# Response helpers
# =========================
def _ok(data=None):
    return {"ok": True, "data": data}


def _err(message: str, code: str = "BAD_REQUEST", details: dict | None = None):
    return {"ok": False, "error": {"code": code, "message": message, "details": details or {}}}


# =========================
# Password verify (hex format)
# =========================
def _verify_pbkdf2_sha256_hex(raw_password: str, stored_hash: str) -> bool:
    """
    ✅ users.py가 저장하는 포맷 검증(표준라이브러리만 사용)

    포맷: pbkdf2_sha256$<iter>$<salt_hex>$<hash_hex>

    - 실패/예외는 모두 False (500 금지)
    """
    try:
        s = (stored_hash or "").strip()
        if not s.startswith("pbkdf2_sha256$"):
            return False

        parts = s.split("$", 3)
        if len(parts) != 4:
            return False

        _, iter_s, salt_hex, hash_hex = parts
        iterations = int(iter_s)

        salt = binascii.unhexlify(salt_hex)
        expected = binascii.unhexlify(hash_hex)

        dk = hashlib.pbkdf2_hmac(
            "sha256",
            raw_password.encode("utf-8"),
            salt,
            iterations,
        )

        return hmac.compare_digest(dk, expected)
    except Exception:
        return False


# =========================
# Routes
# =========================
@router.post("/login")
def login(payload: LoginIn):
    """
    ✅ 최소 로그인 API
    - users.username + users.password_hash 검증
    - 토큰/세션은 도입하지 않음(요구사항 범위 밖)
    """
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT username, password_hash FROM users WHERE username=%s LIMIT 1",
                (payload.userId,),
            )
            row = cur.fetchone()
            if not row:
                return _err("아이디 또는 비밀번호가 올바르지 않습니다.", "INVALID_CREDENTIALS")

            pw_hash = row["password_hash"] if isinstance(row, dict) else row[1]

            if not _verify_pbkdf2_sha256_hex(payload.password, pw_hash):
                return _err("아이디 또는 비밀번호가 올바르지 않습니다.", "INVALID_CREDENTIALS")

            return _ok({"username": payload.userId})
    finally:
        conn.close()


@router.post("/find-id")
def find_id(payload: FindIdIn):
    """
    ✅ ID 찾기(회사명 기준)
    - company_name으로 username 목록 반환
    """
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT username FROM users WHERE company_name=%s ORDER BY id ASC",
                (payload.company_name,),
            )
            rows = cur.fetchall() or []

            usernames: List[str] = []
            for r in rows:
                usernames.append(r["username"] if isinstance(r, dict) else r[0])

            if not usernames:
                return _err("일치하는 회사 정보를 찾을 수 없습니다.", "NOT_FOUND")

            return _ok({"usernames": usernames})
    finally:
        conn.close()


@router.post("/verify")
def verify_user(payload: VerifyUserIn):
    """
    ✅ PW 찾기에서 사용자 확인(아이디 + 회사명)
    - 일치하면 ok:true 반환(ResetPW로 이동 허용)
    """
    conn = get_conn()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id FROM users WHERE username=%s AND company_name=%s LIMIT 1",
                (payload.userId, payload.company_name),
            )
            row = cur.fetchone()
            if not row:
                return _err("입력한 정보와 일치하는 회원이 없습니다.", "NOT_FOUND")
            return _ok(None)
    finally:
        conn.close()
