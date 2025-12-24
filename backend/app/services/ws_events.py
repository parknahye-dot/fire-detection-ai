# backend/app/services/ws_events.py
from __future__ import annotations

import asyncio
from typing import Any, Dict, Set, Optional

from fastapi import WebSocket

_lock = asyncio.Lock()
_clients: Set[WebSocket] = set()

_main_loop: Optional[asyncio.AbstractEventLoop] = None


def set_main_loop(loop: asyncio.AbstractEventLoop) -> None:
    """
    앱이 돌아가는 메인 이벤트 루프를 저장해두고,
    sync 코드에서도 thread-safe하게 전송 스케줄링이 가능하게 한다.
    """
    global _main_loop
    _main_loop = loop


async def register_ws(ws: WebSocket) -> None:
    # WS 핸들러는 async 컨텍스트이므로 여기서 루프를 캡처해둔다
    try:
        set_main_loop(asyncio.get_running_loop())
    except Exception:
        pass

    async with _lock:
        _clients.add(ws)


async def unregister_ws(ws: WebSocket) -> None:
    async with _lock:
        _clients.discard(ws)


def broadcast_event(payload: Dict[str, Any]) -> None:
    """
    sync 코드에서 호출됨(event_session.py).
    - 메인 루프가 확보되어 있으면 call_soon_threadsafe로 전송 task를 건다.
    - 루프가 없으면(아직 WS 연결 없음 등) 그냥 무시한다.
    """
    loop = _main_loop
    if loop is None:
        return

    try:
        loop.call_soon_threadsafe(asyncio.create_task, _broadcast_async(payload))
    except Exception:
        return


async def _broadcast_async(payload: Dict[str, Any]) -> None:
    async with _lock:
        clients = list(_clients)

    if not clients:
        return

    dead: list[WebSocket] = []
    for ws in clients:
        try:
            await ws.send_json(payload)
        except Exception:
            dead.append(ws)

    if dead:
        async with _lock:
            for ws in dead:
                _clients.discard(ws)
