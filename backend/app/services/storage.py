# backend/app/services/storage.py
import os
import json
from pathlib import Path
from typing import Any


def get_data_root() -> Path:
    # 컨테이너 기준 기본값 /data (compose에서 ./data:/data 마운트)
    return Path(os.getenv("DATA_ROOT", "/data"))


def ensure_event_dir(event_id: int) -> Path:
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


def save_snapshot_meta_if_absent(event_id: int, meta: dict) -> bool:
    """
    현재 events 입력에 이미지가 없으므로 placeholder(meta)만 저장.
    추후 이미지 확보 방식 확정 후 snapshot.jpg 저장으로 교체.
    """
    d = ensure_event_dir(event_id)
    return write_json_if_absent(d / "snapshot.meta.json", meta)


def save_clip_meta_if_absent(event_id: int, meta: dict) -> bool:
    """
    클립도 입력 방식이 아직 확정되지 않았으므로 placeholder(meta)만 저장.
    추후 clip.mp4 저장으로 교체.
    """
    d = ensure_event_dir(event_id)
    return write_json_if_absent(d / "clip.meta.json", meta)

def get_snapshot_path(event_id: int) -> Path:
    d = ensure_event_dir(event_id)
    return d / "snapshot.jpg"
