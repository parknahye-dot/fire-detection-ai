#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI (YOLO/Ultralytics) inference -> POST /api/ai/detections sender (Normalized boxes)

- input: MJPEG/JPG snapshot API (/api/streams/{group}/{slot}.jpg)
- output: POST {BASE}/api/ai/detections with AiDetectionIn schema

Key point:
- boxes are sent as NORMALIZED coords (0~1) => resolution-independent
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime as dt
import json
import os
import re
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

import cv2
import requests

# Ultralytics (YOLO)
try:
    from ultralytics import YOLO
except Exception as e:
    YOLO = None  # type: ignore


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def parse_slots(s: str) -> List[int]:
    """
    "1-12" / "1,2,3" / "1-4,7,9-12"
    """
    s = s.strip()
    if not s:
        return []
    out: List[int] = []
    for part in s.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            a = a.strip()
            b = b.strip()
            if not a.isdigit() or not b.isdigit():
                raise ValueError(f"invalid slots range: {part}")
            ia = int(a)
            ib = int(b)
            if ia <= ib:
                out.extend(list(range(ia, ib + 1)))
            else:
                out.extend(list(range(ia, ib - 1, -1)))
        else:
            if not part.isdigit():
                raise ValueError(f"invalid slot: {part}")
            out.append(int(part))
    # dedup + keep order
    seen = set()
    res = []
    for x in out:
        if x not in seen:
            seen.add(x)
            res.append(x)
    return res


def http_get_jpg(url: str, timeout_sec: float) -> Optional[bytes]:
    try:
        r = requests.get(url, timeout=timeout_sec)
        if r.status_code != 200:
            return None
        ct = (r.headers.get("content-type") or "").lower()
        if "image/jpeg" not in ct:
            return None
        return r.content
    except Exception:
        return None


def decode_jpg_bytes(b: bytes) -> Optional[Any]:
    try:
        import numpy as np

        arr = np.frombuffer(b, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        return img
    except Exception:
        return None


def clamp01(v: float) -> float:
    if v < 0.0:
        return 0.0
    if v > 1.0:
        return 1.0
    return v


def normalize_box_xyxy(
    x1: float, y1: float, x2: float, y2: float, w: int, h: int
) -> Tuple[float, float, float, float]:
    # guard
    if w <= 0 or h <= 0:
        return 0.0, 0.0, 0.0, 0.0

    nx1 = clamp01(x1 / float(w))
    ny1 = clamp01(y1 / float(h))
    nx2 = clamp01(x2 / float(w))
    ny2 = clamp01(y2 / float(h))

    # ensure ordering
    if nx2 < nx1:
        nx1, nx2 = nx2, nx1
    if ny2 < ny1:
        ny1, ny2 = ny2, ny1

    return nx1, ny1, nx2, ny2


@dataclasses.dataclass
class Box:
    x1: float
    y1: float
    x2: float
    y2: float
    label: str
    score: float

    def to_dict(self) -> Dict[str, Any]:
        return {
            "x1": float(self.x1),
            "y1": float(self.y1),
            "x2": float(self.x2),
            "y2": float(self.y2),
            "label": self.label,
            "score": float(self.score),
        }


def infer_yolo(
    model: Any,
    frame_bgr: Any,
    imgsz: int,
    conf: float,
) -> List[Box]:
    """
    Return boxes in PIXEL coords for the given frame.
    """
    if model is None:
        return []

    # Ultralytics expects BGR OK
    res = model.predict(
        source=frame_bgr,
        imgsz=imgsz,
        conf=conf,
        verbose=False,
    )
    if not res:
        return []

    r0 = res[0]
    boxes_out: List[Box] = []

    try:
        names = r0.names  # class id -> name
    except Exception:
        names = {}

    try:
        b = r0.boxes
        if b is None:
            return []
        xyxy = b.xyxy.cpu().numpy()  # (n,4)
        cls = b.cls.cpu().numpy()    # (n,)
        probs = b.conf.cpu().numpy() # (n,)
    except Exception:
        return []

    for i in range(len(xyxy)):
        x1, y1, x2, y2 = [float(v) for v in xyxy[i]]
        c = int(cls[i]) if i < len(cls) else -1
        score = float(probs[i]) if i < len(probs) else 0.0
        label = str(names.get(c, c))
        boxes_out.append(Box(x1=x1, y1=y1, x2=x2, y2=y2, label=label, score=score))

    return boxes_out


def choose_event_type_and_level(
    boxes: List[Box],
    fire_score_min: float,
    smoke_score_min: float,
) -> Optional[Tuple[str, int, float]]:
    """
    Decide event_type + level based on max score among labels.
    Returns (event_type, level, confidence)
    """
    if not boxes:
        return None

    fire_max = 0.0
    smoke_max = 0.0

    for b in boxes:
        lab = (b.label or "").upper()
        if "FIRE" in lab:
            fire_max = max(fire_max, b.score)
        if "SMOKE" in lab:
            smoke_max = max(smoke_max, b.score)

    # Prefer FIRE if both pass
    if fire_max >= fire_score_min:
        # level 2 if strong
        level = 2 if fire_max >= max(0.90, fire_score_min) else 1
        return ("FIRE", level, fire_max)

    if smoke_max >= smoke_score_min:
        level = 2 if smoke_max >= max(0.90, smoke_score_min) else 1
        return ("SMOKE", level, smoke_max)

    return None


def resolve_cctv_id_via_api(base_api: str, group_no: int, slot_no: int, timeout_sec: float) -> Optional[int]:
    """
    If you have an API to map (group,slot)->cctv_id, use it here.
    For now, we try:
      GET {base}/api/cctv/resolve?group_no=...&slot_no=...
    and fallback to None.
    """
    url = f"{base_api.rstrip('/')}/api/cctv/resolve"
    try:
        r = requests.get(url, params={"group_no": group_no, "slot_no": slot_no}, timeout=timeout_sec)
        if r.status_code != 200:
            return None
        js = r.json()
        # expected: {"ok":true,"data":{"cctv_id":123}}
        if isinstance(js, dict):
            data = js.get("data") or {}
            cid = data.get("cctv_id")
            if isinstance(cid, int):
                return cid
            if isinstance(cid, str) and cid.isdigit():
                return int(cid)
        return None
    except Exception:
        return None


def post_detection(
    base_api: str,
    payload: Dict[str, Any],
    timeout_sec: float,
    debug: bool,
) -> bool:
    url = f"{base_api.rstrip('/')}/api/ai/detections"
    try:
        r = requests.post(url, json=payload, timeout=timeout_sec)
        if debug:
            print(f"[DEBUG] POST {url} -> {r.status_code}")
            if r.status_code >= 400:
                print(r.text[:400])
        return r.status_code < 400
    except Exception as e:
        if debug:
            print(f"[DEBUG] POST failed: {e}")
        return False


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True, help="Backend base URL e.g. http://localhost:8001")
    ap.add_argument("--source-mode", default="mjpeg", choices=["mjpeg"], help="uses /api/streams/.../*.jpg snapshots")
    ap.add_argument("--weights", required=True)
    ap.add_argument("--group-no", type=int, required=True)
    ap.add_argument("--slots", default="1-12")
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--every", type=int, default=2, help="run inference every N frames (per slot polling)")
    ap.add_argument("--streak", type=int, default=4, help="require consecutive hits to trigger")
    ap.add_argument("--cooldown-sec", type=int, default=10)
    ap.add_argument("--fire-score-min", type=float, default=0.80)
    ap.add_argument("--smoke-score-min", type=float, default=0.70)
    ap.add_argument("--poll-sleep", type=float, default=0.05)
    ap.add_argument("--timeout-sec", type=float, default=2.5)
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()

    group_no = int(args.group_no)
    slots = parse_slots(args.slots)

    if YOLO is None:
        print("[ERROR] ultralytics not available in this venv.")
        return 2

    model = YOLO(args.weights)

    # state per slot
    hit_streak: Dict[int, int] = {s: 0 for s in slots}
    last_sent_at: Dict[int, float] = {s: 0.0 for s in slots}
    tick: int = 0

    # Resolve cctv_id once (best-effort)
    slot_to_cctv_id: Dict[int, Optional[int]] = {}
    for s in slots:
        cid = resolve_cctv_id_via_api(args.api, group_no, s, timeout_sec=args.timeout_sec)
        slot_to_cctv_id[s] = cid

    print(f"[INFO] jpg mode group_no  = {group_no}")
    print(f"[INFO] jpg slots          = {slots}")
    print(f"[INFO] slot->cctv_id       = {slot_to_cctv_id}")
    if slots:
        ex = f"{args.api.rstrip('/')}/api/streams/{group_no}/{slots[0]}.jpg"
        print(f"[INFO] stream url example  = {ex}")

    while True:
        tick += 1

        for s in slots:
            # poll snapshot
            snap_url = f"{args.api.rstrip('/')}/api/streams/{group_no}/{s}.jpg"
            b = http_get_jpg(snap_url, timeout_sec=args.timeout_sec)
            if b is None:
                if args.debug:
                    print(f"[WARN] GET {snap_url} -> (no jpeg)")
                hit_streak[s] = 0
                continue

            frame = decode_jpg_bytes(b)
            if frame is None:
                hit_streak[s] = 0
                continue

            # run inference every N ticks
            if (tick % max(1, int(args.every))) != 0:
                continue

            boxes_px = infer_yolo(model, frame, imgsz=int(args.imgsz), conf=float(args.conf))

            decision = choose_event_type_and_level(
                boxes_px,
                fire_score_min=float(args.fire_score_min),
                smoke_score_min=float(args.smoke_score_min),
            )

            if decision is None:
                hit_streak[s] = 0
                continue

            event_type, level, confidence = decision
            hit_streak[s] += 1

            if hit_streak[s] < int(args.streak):
                continue

            # cooldown
            now_t = time.time()
            if now_t - last_sent_at[s] < float(args.cooldown_sec):
                continue

            # normalize boxes (0~1) based on CURRENT frame size
            h, w = frame.shape[:2]
            boxes_norm: List[Dict[str, Any]] = []
            for b0 in boxes_px:
                nx1, ny1, nx2, ny2 = normalize_box_xyxy(b0.x1, b0.y1, b0.x2, b0.y2, w=w, h=h)
                boxes_norm.append(
                    Box(x1=nx1, y1=ny1, x2=nx2, y2=ny2, label=b0.label, score=b0.score).to_dict()
                )

            cctv_id = slot_to_cctv_id.get(s)
            if cctv_id is None:
                # if no mapping API, still send with a synthetic value? -> better to skip
                if args.debug:
                    print(f"[WARN] slot {s}: cctv_id unresolved -> skip POST")
                last_sent_at[s] = now_t
                hit_streak[s] = 0
                continue

            payload: Dict[str, Any] = {
                "cctv_id": int(cctv_id),
                "level": int(level),
                "event_type": str(event_type),
                "detected_at": now_iso(),
                "confidence": float(confidence),
                "boxes": boxes_norm,  # ✅ normalized
            }

            ok = post_detection(args.api, payload, timeout_sec=args.timeout_sec, debug=args.debug)
            if ok:
                print(f"[INFO] sent: slot={s} cctv_id={cctv_id} type={event_type} level={level} conf={confidence:.3f} boxes={len(boxes_norm)}")
            else:
                print(f"[WARN] send failed: slot={s} cctv_id={cctv_id}")

            last_sent_at[s] = now_t
            hit_streak[s] = 0

        time.sleep(float(args.poll_sleep))


if __name__ == "__main__":
    raise SystemExit(main())
