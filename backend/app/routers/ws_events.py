# backend/app/routers/ws_events.py
from typing import Any, Dict, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Body

from app.services.ws_events import register_ws, unregister_ws, broadcast_event

router = APIRouter(prefix="/api/ws", tags=["ws"])


@router.websocket("/events")
async def ws_events(websocket: WebSocket):
    await websocket.accept()
    await register_ws(websocket)
    try:
        # 연결 유지용: 클라이언트가 보내는 메시지는 사용하지 않음
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await unregister_ws(websocket)


@router.post("/test-broadcast")
async def test_broadcast(payload: Dict[str, Any] = Body(...)) -> Dict[str, Any]:
    """
    ✅ WS 검증 1회용 테스트 브로드캐스트

    FE(CCTVView)가 /api/ws/events로 연결된 상태에서,
    이 엔드포인트로 payload를 1회 보내면 WS로 그대로 브로드캐스트됩니다.

    payload 예시:
    {
      "type": "EVENT_CREATED",
      "group_no": 1,
      "slot_no": 1,
      "cctv_id": 101,
      "event_id": 999,
      "level": 1,
      "event_type": "SMOKE",
      "status": "ACTIVE"
    }
    """
    broadcast_event(payload)
    return {"ok": True, "sent": payload}
