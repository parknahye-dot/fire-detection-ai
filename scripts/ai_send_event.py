#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/ai_send_event.py

✅ 목적
- (A) post-only 모드: ultralytics 없이도 1회 이벤트 전송 가능 (overlay/WS/이벤트 파이프라인 검증용)
- (B) yolo 모드: ultralytics 설치되어 있으면 실제 추론 결과 전송 가능

✅ 핵심 옵션
- --post-only           : 추론 없이 1회 POST만 수행 (ultralytics 불필요)
- --cctv-id <int>       : DB의 cctv.id를 직접 지정 (resolve 단계 스킵)
- --group-no/--slot-no  : cctv_id를 /api/cctv 조회로 resolve (서버 흔들릴 수 있어 retry 포함)

전송 스키마 (/api/ai/detections):
{
  "cctv_id": 38,
  "level": 2,
  "event_type": "FIRE",
  "detected_at": "2025-12-29T09:00:00",
  "confidence": 0.99,
  "boxes": [{"x1":100,"y1":80,"x2":300,"y2":280,"label":"FIRE","score":0.99}]
}
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import requests


def iso_now_local_seconds() -> str:
    return datetime.now().replace(microsecond=0).isoformat()


def build_ai_url(base: str) -> str:
    base = base.rstrip("/")
    if base.endswith("/api/ai/detections"):
        return base
    if base.endswith("/api/ai"):
        return base + "/detections"
    if base.endswith("/api"):
        return base + "/ai/detections"
    return base + "/api/ai/detections"


def build_cctv_list_url(base: str) -> str:
    base = base.rstrip("/")
    if base.endswith("/api"):
        return base + "/cctv"
    if base.endswith("/api/ai") or base.endswith("/api/ai/detections"):
        # 사용자가 이런 걸 넣는 경우는 거의 없지만 안전 처리
        # http://host/api/ai -> http://host/api/cctv 로 정정
        base = base.split("/api")[0]
        return base + "/api/cctv"
    return base + "/api/cctv"


def parse_box_arg(s: str) -> dict:
    # "x1,y1,x2,y2,label,score"
    parts = [x.strip() for x in s.split(",")]
    if len(parts) < 6:
        raise ValueError(f"--box format invalid: {s}")
    x1, y1, x2, y2 = map(float, parts[:4])
    label = parts[4]
    score = float(parts[5])
    return {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "label": label, "score": score}


def request_with_retry(
    method: str,
    url: str,
    *,
    timeout: float,
    retries: int = 5,
    backoff_sec: float = 0.4,
    **kwargs,
) -> requests.Response:
    last_exc: Optional[Exception] = None
    for i in range(retries):
        try:
            return requests.request(method, url, timeout=timeout, **kwargs)
        except Exception as e:
            last_exc = e
            time.sleep(backoff_sec * (2 ** i))
    raise RuntimeError(f"request failed after retries: {method} {url} exc={last_exc}")


def resolve_cctv_id_via_api(
    base_api: str,
    group_no: int,
    slot_no: int,
    *,
    timeout_sec: float,
) -> int:
    url = build_cctv_list_url(base_api)
    resp = request_with_retry(
        "GET",
        url,
        timeout=timeout_sec,
        retries=6,
        backoff_sec=0.3,
        params={"group_no": group_no, "limit": 200, "offset": 0},
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"GET {url} failed: {resp.status_code} {resp.text}")

    data = resp.json()
    if not data.get("ok"):
        raise RuntimeError(f"GET {url} not ok: {data}")

    items = (data.get("data") or {}).get("items") or []
    for it in items:
        # backend 응답 필드: group_no, cctv_index, id
        if int(it.get("group_no", -1)) == int(group_no) and int(it.get("cctv_index", -1)) == int(slot_no):
            cid = it.get("id")
            if cid is None:
                continue
            return int(cid)

    raise RuntimeError(f"cctv not found for group_no={group_no} slot_no={slot_no} via {url}")


def post_detection(
    ai_url: str,
    payload: Dict[str, Any],
    *,
    timeout_sec: float,
) -> Dict[str, Any]:
    resp = request_with_retry(
        "POST",
        ai_url,
        timeout=timeout_sec,
        retries=4,
        backoff_sec=0.3,
        json=payload,
        headers={"Content-Type": "application/json"},
    )
    try:
        body = resp.json()
    except Exception:
        body = {"raw": resp.text}

    if resp.status_code >= 400:
        raise RuntimeError(f"POST failed: status={resp.status_code} body={body}")
    return body


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--api", default="http://localhost:8001", help="base url (e.g. http://localhost:8001)")
    p.add_argument("--timeout-sec", type=float, default=3.0)

    # CCTV 지정 방식 (둘 중 하나)
    p.add_argument("--cctv-id", type=int, default=0, help="DB cctv.id (지정하면 resolve 스킵)")
    p.add_argument("--group-no", type=int, default=0)
    p.add_argument("--slot-no", type=int, default=0)

    # post-only 모드
    p.add_argument("--post-only", action="store_true", help="no inference, just send one POST")
    p.add_argument("--event-type", default="FIRE", help="FIRE or SMOKE")
    p.add_argument("--level", type=int, default=2, help="1 or 2")
    p.add_argument("--confidence", type=float, default=0.99)
    p.add_argument("--box", action="append", default=[], help='e.g. "100,80,300,280,FIRE,0.99" (repeatable)')

    # yolo 모드(선택) - post-only가 아니면 필요
    p.add_argument("--weights", default="", help="e.g. weights/fire4.pt")
    p.add_argument("--source", default="", help="e.g. videos/test1.mp4")
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--every", type=int, default=5)
    p.add_argument("--min-interval-sec", type=float, default=10.0)

    args = p.parse_args()

    ai_url = build_ai_url(args.api)

    # cctv_id 결정
    cctv_id: Optional[int] = None
    if args.cctv_id and args.cctv_id > 0:
        cctv_id = int(args.cctv_id)
    else:
        if args.group_no <= 0 or args.slot_no <= 0:
            raise SystemExit("cctv 지정 필요: --cctv-id 또는 (--group-no + --slot-no)")
        cctv_id = resolve_cctv_id_via_api(args.api, args.group_no, args.slot_no, timeout_sec=args.timeout_sec)

    print("[INFO] ai_url   =", ai_url)
    print("[INFO] cctv_id  =", cctv_id)
    if args.group_no and args.slot_no:
        print("[INFO] group_no =", args.group_no)
        print("[INFO] slot_no  =", args.slot_no)
    print("[INFO] post_only=", args.post_only)

    # -------------------------
    # (A) post-only: 1회 전송
    # -------------------------
    if args.post_only:
        boxes = [parse_box_arg(x) for x in args.box] if args.box else []
        payload: Dict[str, Any] = {
            "cctv_id": cctv_id,
            "level": int(args.level),
            "event_type": str(args.event_type),
            "detected_at": iso_now_local_seconds(),
            "confidence": float(args.confidence),
            "boxes": boxes,
        }
        res = post_detection(ai_url, payload, timeout_sec=args.timeout_sec)
        print("[SENT] post-only ->", res)
        return 0

    # -------------------------
    # (B) yolo mode: 실제 추론
    # -------------------------
    if not args.weights or not args.source:
        raise SystemExit("post-only가 아니면 --weights, --source가 필요합니다.")

    try:
        from ultralytics import YOLO  # noqa
    except Exception as e:
        raise SystemExit(f"ultralytics import 실패: {e}\n=> post-only로 먼저 검증하거나 ultralytics를 설치하세요.")

    if args.every < 1:
        raise SystemExit("--every must be >= 1")

    model = YOLO(args.weights)

    last_post_ts = 0.0
    frame_i = 0
    sent = 0

    allowed_labels = {"FIRE", "SMOKE"}

    def normalize_label(name: str) -> str:
        return name.strip().upper().replace(" ", "_")

    def pick_event_type_and_level(labels: List[str]) -> Tuple[Optional[str], Optional[int]]:
        s = set(labels)
        if "FIRE" in s:
            return "FIRE", 2
        if "SMOKE" in s:
            return "SMOKE", 1
        return None, None

    def result_to_boxes(r) -> Tuple[List[Dict[str, Any]], List[str], Optional[float]]:
        boxes_payload: List[Dict[str, Any]] = []
        labels: List[str] = []
        top_conf: Optional[float] = None

        if r.boxes is None or len(r.boxes) == 0:
            return boxes_payload, labels, top_conf

        names = r.names if hasattr(r, "names") else {}
        xyxy = r.boxes.xyxy.tolist()
        conf = r.boxes.conf.tolist()
        cls = r.boxes.cls.tolist()

        for (x1, y1, x2, y2), c, k in zip(xyxy, conf, cls):
            label_raw = names.get(int(k), str(int(k)))
            label = normalize_label(label_raw)
            if label not in allowed_labels:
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

    for r in model.predict(source=args.source, stream=True, imgsz=args.imgsz, conf=args.conf, verbose=False):
        frame_i += 1
        if (frame_i % args.every) != 0:
            continue

        boxes, labels, top_conf = result_to_boxes(r)
        if not labels:
            continue

        event_type, level = pick_event_type_and_level([normalize_label(x) for x in labels])
        if event_type is None or level is None:
            continue

        now = time.time()
        if (now - last_post_ts) < args.min_interval_sec:
            continue

        payload = {
            "cctv_id": cctv_id,
            "level": level,
            "event_type": event_type,
            "detected_at": iso_now_local_seconds(),
            "confidence": top_conf,
            "boxes": boxes,
        }

        try:
            res = post_detection(ai_url, payload, timeout_sec=args.timeout_sec)
            last_post_ts = now
            sent += 1
            print(f"[SENT] #{sent} frame={frame_i} type={event_type} level={level} conf={top_conf} -> {res}")
        except Exception as e:
            print("[ERROR]", e, file=sys.stderr)

    print(f"[DONE] frames_seen={frame_i} sent={sent}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
