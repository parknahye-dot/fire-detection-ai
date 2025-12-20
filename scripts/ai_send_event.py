#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AI (YOLO/Ultralytics) inference -> POST /events (backend-dev) sender
- input: video file (test1.mp4) or webcam/rtsp (ultralytics source)
- output: POST http://localhost:8001/events with EventCreateIn schema
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import requests
from ultralytics import YOLO


def iso_now_local_seconds() -> str:
    # backend가 문자열이면 받으므로, 로컬 시간 ISO 문자열로 고정(초 단위)
    return datetime.now().replace(microsecond=0).isoformat()


def normalize_label(name: str) -> str:
    return name.strip().upper().replace(" ", "_")


def pick_event_type_and_level(labels: List[str]) -> Tuple[Optional[str], Optional[int]]:
    """
    정책(기본):
    - FIRE 감지: event_type=FIRE, level=2
    - SMOKE 감지: event_type=SMOKE, level=1
    - 둘 다 있으면 FIRE 우선
    """
    s = set(labels)
    if "FIRE" in s:
        return "FIRE", 2
    if "SMOKE" in s:
        return "SMOKE", 1
    return None, None


def build_events_url(api: str) -> str:
    # api가 http://localhost:8001 or http://localhost:8001/events 둘 다 허용
    api = api.rstrip("/")
    if api.endswith("/events"):
        return api
    return api + "/events"


def result_to_boxes(r, allowed: set[str]) -> Tuple[List[Dict[str, Any]], List[str], Optional[float]]:
    """
    YOLO 결과에서 boxes 배열을 /events 스키마에 맞게 변환
    반환:
      boxes_payload: [{"x1","y1","x2","y2","label","score"}, ...]
      labels: ["FIRE","SMOKE", ...] (중복 가능)
      top_conf: 가장 높은 score (없으면 None)
    """
    boxes_payload: List[Dict[str, Any]] = []
    labels: List[str] = []
    top_conf: Optional[float] = None

    if r.boxes is None or len(r.boxes) == 0:
        return boxes_payload, labels, top_conf

    # r.names: {cls_id: "fire", ...}
    names = r.names if hasattr(r, "names") else {}

    xyxy = r.boxes.xyxy.tolist()
    conf = r.boxes.conf.tolist()
    cls = r.boxes.cls.tolist()

    for (x1, y1, x2, y2), c, k in zip(xyxy, conf, cls):
        label_raw = names.get(int(k), str(int(k)))
        label = normalize_label(label_raw)

        if label not in allowed:
            continue

        score = float(c)
        labels.append(label)
        if top_conf is None or score > top_conf:
            top_conf = score

        boxes_payload.append(
            {
                "x1": int(round(x1)),
                "y1": int(round(y1)),
                "x2": int(round(x2)),
                "y2": int(round(y2)),
                "label": label,
                "score": score,
            }
        )

    return boxes_payload, labels, top_conf


def post_event(
    events_url: str,
    cctv_id: int,
    event_type: str,
    level: int,
    detected_at: str,
    confidence: Optional[float],
    boxes: List[Dict[str, Any]],
    timeout_sec: float,
    dry_run: bool,
) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "cctv_id": cctv_id,
        "level": level,
        "event_type": event_type,
        "detected_at": detected_at,
        "boxes": boxes,
    }
    if confidence is not None:
        payload["confidence"] = confidence

    if dry_run:
        print("[DRY_RUN] POST", events_url)
        print(json.dumps(payload, ensure_ascii=False))
        return {"ok": True, "data": {"dry_run": True}}

    resp = requests.post(events_url, json=payload, timeout=timeout_sec)
    try:
        data = resp.json()
    except Exception:
        data = {"raw": resp.text}

    if resp.status_code >= 400:
        raise RuntimeError(f"POST failed: status={resp.status_code} body={data}")

    return data


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--weights", required=True, help="e.g. weights/fire4.pt")
    p.add_argument("--source", required=True, help="e.g. videos/test1.mp4 (or rtsp/webcam)")
    p.add_argument("--api", default="http://localhost:8001", help="base url or /events url")
    p.add_argument("--cctv-id", type=int, default=1, help="backend CCTV id")
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--conf", type=float, default=0.25, help="yolo conf threshold")
    p.add_argument("--every", type=int, default=5, help="process every Nth frame (>=1)")
    p.add_argument("--min-interval-sec", type=float, default=10.0, help="cooldown between POSTs")
    p.add_argument("--timeout-sec", type=float, default=5.0)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    if args.every < 1:
        raise ValueError("--every must be >= 1")

    events_url = build_events_url(args.api)

    # 허용 라벨: 모델이 fire/smoke 형태일 가능성이 높으니 대문자 기준으로 필터
    allowed_labels = {"FIRE", "SMOKE"}

    print("[INFO] weights =", args.weights)
    print("[INFO] source  =", args.source)
    print("[INFO] events  =", events_url)
    print("[INFO] cctv_id  =", args.cctv_id)
    print("[INFO] every   =", args.every)
    print("[INFO] cooldown=", args.min_interval_sec, "sec")
    print("[INFO] dry_run =", args.dry_run)

    model = YOLO(args.weights)

    last_post_ts = 0.0
    frame_i = 0
    sent = 0

    # stream=True => 결과 generator (프레임 단위)
    for r in model.predict(source=args.source, stream=True, imgsz=args.imgsz, conf=args.conf, verbose=False):
        frame_i += 1
        if (frame_i % args.every) != 0:
            continue

        boxes, labels, top_conf = result_to_boxes(r, allowed=allowed_labels)
        if not labels:
            continue

        event_type, level = pick_event_type_and_level([normalize_label(x) for x in labels])
        if event_type is None or level is None:
            continue

        now = time.time()
        if (now - last_post_ts) < args.min_interval_sec:
            # 쿨다운 중이면 스킵
            continue

        detected_at = iso_now_local_seconds()

        try:
            res = post_event(
                events_url=events_url,
                cctv_id=args.cctv_id,
                event_type=event_type,
                level=level,
                detected_at=detected_at,
                confidence=top_conf,
                boxes=boxes,
                timeout_sec=args.timeout_sec,
                dry_run=args.dry_run,
            )
            last_post_ts = now
            sent += 1
            print(f"[SENT] #{sent} frame={frame_i} type={event_type} level={level} conf={top_conf} -> {res}")
        except Exception as e:
            print("[ERROR]", e, file=sys.stderr)

    print(f"[DONE] frames_seen={frame_i} sent={sent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
