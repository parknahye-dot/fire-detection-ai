from fastapi import APIRouter
from app.services.event_session import get_overlay_entry

router = APIRouter(prefix="/api/debug", tags=["debug"])

@router.get("/overlay/{group_no}/{slot_no}")
def debug_overlay(group_no: int, slot_no: int):
    entry = get_overlay_entry(group_no, slot_no)
    return {"ok": True, "data": {"entry": entry}}
