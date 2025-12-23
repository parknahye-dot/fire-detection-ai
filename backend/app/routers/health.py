from fastapi import APIRouter, HTTPException
from app.db import ping_db

router = APIRouter(tags=["health"])

@router.get("/health")
def health():
    return {"ok": True, "data": None}

@router.get("/health/db")
def health_db():
    try:
        ping_db()
        return {"ok": True, "data": None}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
