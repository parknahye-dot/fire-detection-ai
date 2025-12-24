# backend/app/routers/ws_events.py
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.ws_events import register_ws, unregister_ws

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
