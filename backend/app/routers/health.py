# backend/app/routers/health.py
from fastapi import APIRouter, HTTPException
from app.db import ping_db

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("")
def health():
    return {"ok": True, "data": None}


@router.get("/db")
def health_db():
    try:
        ping_db()
        return {"ok": True, "data": None}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
