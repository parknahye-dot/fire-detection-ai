# backend/app/services/frame_buffer.py
from __future__ import annotations

import os
import time
import threading
from collections import deque
from dataclasses import dataclass, field
from typing import Deque, Dict, List, Optional, Tuple, Any


def _env_int(key: str, default: str) -> int:
    try:
        return int(os.getenv(key, default).strip())
    except Exception:
        return int(default)


# 링버퍼 최대 유지 시간(초)
# - pre-roll 20초 + 여유를 위해 기본 45초
FRAMEBUF_MAX_SEC = float(_env_int("CLIP_RING_MAX_SEC", "45"))

# 링버퍼 기준 FPS(프레임 수 제한 계산용)
# - 실제 supplier fps를 쓰지만, 안전장치로 상한을 둠
FRAMEBUF_FPS_CAP = float(_env_int("CLIP_RING_FPS_CAP", "10"))


@dataclass
class FrameRing:
    """
    path(비디오 소스) 단위 프레임 링버퍼.
    - item: (ts_epoch, frame_bgr_640x360)
    """
    max_sec: float = FRAMEBUF_MAX_SEC
    fps_cap: float = FRAMEBUF_FPS_CAP
    _buf: Deque[Tuple[float, Any]] = field(default_factory=deque)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def _trim_locked(self, now_ts: float) -> None:
        if self.max_sec <= 0:
            self._buf.clear()
            return
        cutoff = now_ts - float(self.max_sec)

        # 시간 기준 trim
        while self._buf:
            ts, _ = self._buf[0]
            if ts >= cutoff:
                break
            self._buf.popleft()

        # 프레임 수 기준 안전장치 trim (너무 쌓이면 메모리 폭주 방지)
        # 대략 max_sec * fps_cap + 여유
        max_frames = int(self.max_sec * self.fps_cap) + 20
        while len(self._buf) > max_frames:
            self._buf.popleft()

    def push(self, frame_bgr_640x360) -> None:
        if frame_bgr_640x360 is None:
            return
        now_ts = time.time()
        with self._lock:
            self._buf.append((now_ts, frame_bgr_640x360))
            self._trim_locked(now_ts)

    def get_range(self, start_ts: float, end_ts: float) -> List[Any]:
        """
        [start_ts, end_ts] 구간의 frame 리스트만 반환 (ts는 버림)
        """
        if start_ts > end_ts:
            return []
        out: List[Any] = []
        with self._lock:
            # 이미 trim되어 있으므로 선형 스캔으로 충분
            for ts, frm in self._buf:
                if ts < start_ts:
                    continue
                if ts > end_ts:
                    break
                out.append(frm)
        return out

    def get_recent(self, sec: float) -> List[Any]:
        now_ts = time.time()
        return self.get_range(now_ts - float(sec), now_ts)

    def get_recent_with_ts(self, sec: float) -> List[Tuple[float, Any]]:
        now_ts = time.time()
        start_ts = now_ts - float(sec)
        out: List[Tuple[float, Any]] = []
        with self._lock:
            for ts, frm in self._buf:
                if ts >= start_ts:
                    out.append((ts, frm))
        return out


# 전역 저장소: path -> FrameRing
_LOCK = threading.Lock()
_RINGS: Dict[str, FrameRing] = {}


def get_ring(path: str) -> FrameRing:
    key = str(path or "").strip()
    if not key:
        # 빈 키는 링을 만들지 않음
        raise ValueError("empty path")
    with _LOCK:
        r = _RINGS.get(key)
        if r is None:
            r = FrameRing()
            _RINGS[key] = r
        return r


def push_frame(path: str, frame_bgr_640x360) -> None:
    try:
        r = get_ring(path)
        r.push(frame_bgr_640x360)
    except Exception:
        return


def get_recent_frames(path: str, sec: float) -> List[Any]:
    try:
        r = get_ring(path)
        return r.get_recent(sec)
    except Exception:
        return []


def get_range_frames(path: str, start_ts: float, end_ts: float) -> List[Any]:
    try:
        r = get_ring(path)
        return r.get_range(start_ts, end_ts)
    except Exception:
        return []
