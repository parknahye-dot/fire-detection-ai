# backend/app/routers/ai_detections.py
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services.event_session import upsert_detection

router = APIRouter(prefix="/api/ai", tags=["ai"])


class AiDetectionIn(BaseModel):
    cctv_id: int = Field(..., ge=1)
    level: int = Field(..., ge=1, le=2)  # 1=경고, 2=화재
    event_type: str = Field(..., min_length=1, max_length=20)  # FIRE / SMOKE
    detected_at: str = Field(..., min_length=1)  # ISO8601 문자열
    confidence: float | None = Field(None, ge=0.0, le=1.0)
    boxes: list[dict] = Field(default_factory=list)


@router.post("/detections")
def post_detection(payload: AiDetectionIn):
    """
    AI 인입 전용 엔드포인트
    - 이벤트 생성/승격/NOOP까지 한 번에 처리
    - 세션 last_seen 갱신
    - hold(=EVENT_END_HOLD_SEC) 만료 시 background monitor가 RESOLVE+SUMMARY 처리
    """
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
        if not r.get("ok"):
            raise HTTPException(status_code=500, detail=r.get("error"))
        return r
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
