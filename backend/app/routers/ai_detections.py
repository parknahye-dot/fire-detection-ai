# backend/app/routers/ai_detections.py
import os
from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from app.services.event_session import upsert_detection

router = APIRouter(prefix="/api/ai", tags=["ai"])


class AiDetectionIn(BaseModel):
    cctv_id: int = Field(..., ge=1)
    level: int = Field(..., ge=1, le=2)
    event_type: str = Field(..., min_length=1, max_length=20)
    detected_at: str = Field(..., min_length=1)
    confidence: float | None = Field(None, ge=0.0, le=1.0)
    boxes: list[dict] = Field(default_factory=list)


@router.post("/detections")
def post_detection(payload: AiDetectionIn, response: Response):
    try:
        r = upsert_detection(
            cctv_id=payload.cctv_id,
            level=payload.level,
            event_type=payload.event_type,
            detected_at=payload.detected_at,
            confidence=payload.confidence,
            boxes=payload.boxes,
            source="POST /ai/detections",
        )
        # ✅ 어떤 프로세스가 POST를 처리했는지 헤더로 박아두기
        response.headers["X-AI-PID"] = str(os.getpid())
        response.headers["X-AI-CCTV"] = str(payload.cctv_id)
        if not r.get("ok"):
            raise HTTPException(status_code=500, detail=r.get("error"))
        return r
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
