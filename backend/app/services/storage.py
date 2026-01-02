# backend/app/services/storage.py
import os
import json
from pathlib import Path
from typing import Any, Optional


def get_data_root() -> Path:
    """
    데이터 루트 경로.
    - 컨테이너 기본값: /data (docker compose에서 ./data:/data 마운트)
    - 필요 시 환경변수 DATA_ROOT로 변경 가능
    """
    return Path(os.getenv("DATA_ROOT", "/data"))


def ensure_event_dir(event_id: int) -> Path:
    """
    event_id 기준 데이터 저장 디렉토리 보장.
    - {DATA_ROOT}/events/{event_id}/
    """
    root = get_data_root()
    d = root / "events" / str(int(event_id))
    d.mkdir(parents=True, exist_ok=True)
    return d


def write_json_if_absent(path: Path, obj: Any) -> bool:
    """
    파일이 없으면 생성하고 True.
    이미 있으면 아무것도 안 하고 False. (멱등)
    """
    if path.exists():
        return False

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tmp.replace(path)
    return True


def _write_bytes_atomic(path: Path, data: bytes) -> None:
    """
    원자적(atomic) 쓰기:
    - tmp에 쓴 뒤 replace로 교체
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def write_jpg_if_absent(path: Path, jpg_bytes: bytes) -> bool:
    """
    jpg 파일이 없으면 생성하고 True.
    이미 있으면 False. (멱등)
    """
    if path.exists():
        return False
    _write_bytes_atomic(path, jpg_bytes)
    return True


def save_snapshot_meta_if_absent(event_id: int, meta: dict) -> bool:
    """
    snapshot meta 저장(멱등).
    - {DATA_ROOT}/events/{event_id}/snapshot.meta.json
    """
    d = ensure_event_dir(event_id)
    return write_json_if_absent(d / "snapshot.meta.json", meta)


def save_clip_meta_if_absent(event_id: int, meta: dict) -> bool:
    """
    clip meta 저장(멱등).
    - {DATA_ROOT}/events/{event_id}/clip.meta.json
    """
    d = ensure_event_dir(event_id)
    return write_json_if_absent(d / "clip.meta.json", meta)


def get_snapshot_path(event_id: int) -> Path:
    """
    snapshot 파일 경로.
    - {DATA_ROOT}/events/{event_id}/snapshot.jpg
    """
    d = ensure_event_dir(event_id)
    return d / "snapshot.jpg"


def get_clip_path(event_id: int) -> Path:
    """
    clip 파일 경로.
    - {DATA_ROOT}/events/{event_id}/clip.mp4
    """
    d = ensure_event_dir(event_id)
    return d / "clip.mp4"


def save_snapshot_jpg_if_absent(event_id: int, frame_bgr) -> bool:
    """
    ✅ snapshot.jpg 실제 저장 (멱등)
    - frame_bgr: OpenCV(BGR) numpy array
    """
    # OpenCV는 optional dependency처럼 다루되, 프로젝트에서는 이미 streams에서 사용 중
    import cv2  # type: ignore

    p = get_snapshot_path(event_id)
    if p.exists():
        return False

    # JPEG 인코딩
    ok, buf = cv2.imencode(".jpg", frame_bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
    if not ok:
        return False

    return write_jpg_if_absent(p, buf.tobytes())
