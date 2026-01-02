# backend/app/services/clip_writer.py
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional, Tuple

import cv2  # type: ignore

from app.services.frame_buffer import get_range_frames
from app.services.storage import get_clip_path


def _env_int(key: str, default: str) -> int:
    try:
        return int(os.getenv(key, default).strip())
    except Exception:
        return int(default)


def _env_float(key: str, default: str) -> float:
    try:
        return float(os.getenv(key, default).strip())
    except Exception:
        return float(default)


CLIP_FPS_DEFAULT = float(_env_float("CLIP_FPS", "10"))
CLIP_MIN_FRAMES = int(_env_int("CLIP_MIN_FRAMES", "10"))  # 너무 짧으면 저장 의미 없음


@dataclass
class ClipBuildResult:
    ok: bool
    reason: str
    out_path: Optional[str] = None
    frames: int = 0
    fps: float = 0.0
    start_ts: float = 0.0
    end_ts: float = 0.0


def _atomic_replace(tmp: Path, final: Path) -> None:
    final.parent.mkdir(parents=True, exist_ok=True)
    tmp.replace(final)


def _ensure_640x360(frame) -> Any:
    try:
        h, w = frame.shape[:2]
        if (w, h) == (640, 360):
            return frame
        return cv2.resize(frame, (640, 360), interpolation=cv2.INTER_AREA)
    except Exception:
        return frame


def build_clip_mp4_from_ring_if_absent(
    *,
    event_id: int,
    source_path: str,
    start_ts: float,
    end_ts: float,
    fps: Optional[float] = None,
) -> ClipBuildResult:
    """
    링버퍼에서 [start_ts, end_ts] 구간 프레임을 모아 clip.mp4를 1회 생성(멱등).

    - source_path: FrameSupplier.path 와 동일한 키(/app/videos/xxx.mp4)
    - start_ts/end_ts: time.time() epoch 기준 (ringbuf ts 기준과 동일해야 함)
    - fps: 없으면 CLIP_FPS(기본 10)

    주의:
    - 여기서는 overlay를 "프레임 자체에 그리지 않습니다".
      링버퍼에 들어가는 프레임이 이미 640x360 base 프레임이므로
      overlay 포함 클립이 필요하면 (다음 단계에서) overlay 프레임을 링버퍼에 넣는 구조로 확장해야 합니다.
      현재 요구사항은 "overlay 기준"이므로, 다음 단계에서 event_session과 연결할 때
      어떤 프레임을 push할지(overlay vs raw)를 최종 확정합니다.
    """
    try:
        event_id = int(event_id)
    except Exception:
        return ClipBuildResult(ok=False, reason="INVALID_EVENT_ID")

    key = str(source_path or "").strip()
    if not key:
        return ClipBuildResult(ok=False, reason="EMPTY_SOURCE_PATH")

    try:
        start_ts = float(start_ts)
        end_ts = float(end_ts)
    except Exception:
        return ClipBuildResult(ok=False, reason="INVALID_TS")

    if start_ts >= end_ts:
        return ClipBuildResult(ok=False, reason="INVALID_RANGE", start_ts=start_ts, end_ts=e
