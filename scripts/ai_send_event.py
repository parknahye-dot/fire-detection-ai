#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
scripts/ai_send_event.py

✅ 목적
- (A) post-only 모드: ultralytics 없이도 1회 이벤트 전송 가능
- (B) yolo 모드:
  - file 모드: --source 로 지정한 단일 파일 추론 -> 단일 cctv_id로 POST
  - ✅ jpg 모드(기존 mjpeg 대체):
    --source-mode mjpeg + --group-no + --slots 로
    /api/streams/{group}/{slot}.jpg 를 슬롯별로 폴링(GET)해서
    "현재 화면 1장 기준"으로 추론 -> 슬롯별로 POST

전송 스키마 (/api/ai/detections):
{
  "cctv_id": 38,
  "level": 2,
  "event_type": "FIRE",
  "detected_at": "2025-12-29T09:00:00",
  "confidence": 0.99,
  "boxes": [{"x1":0.1,"y1":0.2,"x2":0.3,"y2":0.4,"label":"FIRE","score":0.99}]
}

주의:
- 이 스크립트는 “추론을 자동으로 상시 돌리는 서비스”가 아니라,
  사용자가 실행해주는 “전송기”입니다.
"""

from __future__ import annotations

import argparse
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
        base = base.split("/api")[0]
        return base + "/api/cctv"
    return base + "/api/cctv"


def build_stream_jpg_url(base: str, group_no: int, slot_no: int) -> str:
    base = base.rstrip("/")
    return f"{base}/api/streams/{group_no}/{slot_no}.jpg"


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


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def box_area_ratio(x1: float, y1: float, x2: float, y2: float, frame_w: int, frame_h: int) -> float:
    if frame_w <= 0 or frame_h <= 0:
        return 0.0
    xx1 = clamp(min(x1, x2), 0.0, float(frame_w))
    yy1 = clamp(min(y1, y2), 0.0, float(frame_h))
    xx2 = clamp(max(x1, x2), 0.0, float(frame_w))
    yy2 = clamp(max(y1, y2), 0.0, float(frame_h))
    w = max(0.0, xx2 - xx1)
    h = max(0.0, yy2 - yy1)
    area = w * h
    return float(area) / float(frame_w * frame_h)


def parse_slots(expr: str) -> List[int]:
    """
    "1-12" or "1,2,5,7" or "3"
    """
    expr = (expr or "").strip()
    if not expr:
        return []
    out: List[int] = []
    for part in expr.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            lo = int(a.strip())
            hi = int(b.strip())
            if lo > hi:
                lo, hi = hi, lo
            out.extend(list(range(lo, hi + 1)))
        else:
            out.append(int(part))
    seen = set()
    uniq = []
    for x in out:
        if x in seen:
            continue
        seen.add(x)
        uniq.append(x)
    return uniq


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--api", default="http://localhost:8001", help="base url (e.g. http://localhost:8001)")
    p.add_argument("--timeout-sec", type=float, default=5.0)

    p.add_argument("--cctv-id", type=int, default=0, help="DB cctv.id (지정하면 resolve 스킵)")
    p.add_argument("--group-no", type=int, default=0)
    p.add_argument("--slot-no", type=int, default=0)

    p.add_argument("--slots", default="", help='e.g. "1-12" or "1,2,5" (requires --group-no)')

    p.add_argument("--post-only", action="store_true", help="no inference, just send one POST")
    p.add_argument("--event-type", default="FIRE", help="FIRE or SMOKE")
    p.add_argument("--level", type=int, default=2, help="1 or 2")
    p.add_argument("--confidence", type=float, default=0.99)
    p.add_argument("--box", action="append", default=[], help='e.g. "0.1,0.2,0.3,0.4,FIRE,0.99" (repeatable)')

    p.add_argument("--weights", default="", help="e.g. weights/fire4.pt")
    p.add_argument("--source", default="", help="e.g. videos/test1.mp4 (file mode)")
    p.add_argument("--source-mode", default="file", choices=["file", "mjpeg"], help="file|mjpeg(jpg-poll)")
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--every", type=int, default=2, help="jpg poll step (every N ticks per slot)")
    p.add_argument("--min-interval-sec", type=float, default=3.0)

    p.add_argument("--fire-score-min", type=float, default=0.80)
    p.add_argument("--smoke-score-min", type=float, default=0.70)
    p.add_argument("--min-area-ratio", type=float, default=0.002)
    p.add_argument("--max-area-ratio", type=float, default=0.30)
    p.add_argument("--streak", type=int, default=4)
    p.add_argument("--cooldown-sec", type=float, default=10.0)
    p.add_argument("--debug", action="store_true")

    p.add_argument("--poll-sleep", type=float, default=0.05, help="sleep between slot polls")
    p.add_argument("--jpg-quality-hint", type=int, default=0, help="unused (kept for CLI compatibility)")

    p.add_argument(
        "--send-normalized",
        action="store_true",
        help="send boxes as normalized coords (x/frame_w, y/frame_h)",
    )

    args = p.parse_args()
    ai_url = build_ai_url(args.api)

    if args.post_only:
        cctv_id: Optional[int] = None
        if args.cctv_id and args.cctv_id > 0:
            cctv_id = int(args.cctv_id)
        else:
            if args.group_no <= 0 or args.slot_no <= 0:
                raise SystemExit("post-only: cctv 지정 필요: --cctv-id 또는 (--group-no + --slot-no)")
            cctv_id = resolve_cctv_id_via_api(args.api, args.group_no, args.slot_no, timeout_sec=args.timeout_sec)

        boxes = [parse_box_arg(x) for x in args.box] if args.box else []
        payload: Dict[str, Any] = {
            "cctv_id": cctv_id,
            "level": int(args.level),
            "event_type": str(args.event_type).strip().upper(),
            "detected_at": iso_now_local_seconds(),
            "confidence": float(args.confidence),
            "boxes": boxes,
        }
        res = post_detection(ai_url, payload, timeout_sec=args.timeout_sec)
        print("[SENT] post-only ->", res)
        return 0

    if not args.weights:
        raise SystemExit("yolo mode: --weights 가 필요합니다.")

    try:
        from ultralytics import YOLO  # noqa
    except Exception as e:
        raise SystemExit(f"ultralytics import 실패: {e}")

    if args.every < 1:
        raise SystemExit("--every must be >= 1")
    if args.streak < 1:
        raise SystemExit("--streak must be >= 1")

    model = YOLO(args.weights)
    allowed_labels = {"FIRE", "SMOKE"}

    def normalize_label(name: str) -> str:
        return name.strip().upper().replace(" ", "_")

    def label_score_min(label: str) -> float:
        if label == "FIRE":
            return float(args.fire_score_min)
        if label == "SMOKE":
            return float(args.smoke_score_min)
        return 1.0

    def pick_event_type_and_level(labels: List[str]) -> Tuple[Optional[str], Optional[int]]:
        s = set(labels)
        if "FIRE" in s:
            return "FIRE", 2
        if "SMOKE" in s:
            return "SMOKE", 1
        return None, None

    def result_to_boxes_from_ultra(r) -> Tuple[List[Dict[str, Any]], List[str], Optional[float], int, int]:
        boxes_payload: List[Dict[str, Any]] = []
        labels: List[str] = []
        top_conf: Optional[float] = None

        frame_h = 0
        frame_w = 0
        try:
            if hasattr(r, "orig_shape") and r.orig_shape:
                frame_h = int(r.orig_shape[0])
                frame_w = int(r.orig_shape[1])
        except Exception:
            frame_h, frame_w = 0, 0

        if r.boxes is None or len(r.boxes) == 0:
            return boxes_payload, labels, top_conf, frame_w, frame_h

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
            if score < label_score_min(label):
                if args.debug:
                    print(f"[DROP] score<{label_score_min(label):.2f} label={label} score={score:.3f}")
                continue

            if frame_w > 0 and frame_h > 0:
                ar = box_area_ratio(float(x1), float(y1), float(x2), float(y2), frame_w, frame_h)
                if ar < float(args.min_area_ratio) or ar > float(args.max_area_ratio):
                    if args.debug:
                        print(
                            f"[DROP] area_ratio out of range label={label} score={score:.3f} "
                            f"ar={ar:.4f} (min={args.min_area_ratio:.4f}, max={args.max_area_ratio:.4f})"
                        )
                    continue

            if args.send_normalized and frame_w > 0 and frame_h > 0:
                px1 = float(x1) / float(frame_w)
                py1 = float(y1) / float(frame_h)
                px2 = float(x2) / float(frame_w)
                py2 = float(y2) / float(frame_h)
            else:
                px1, py1, px2, py2 = float(x1), float(y1), float(x2), float(y2)

            labels.append(label)
            if top_conf is None or score > top_conf:
                top_conf = score

            boxes_payload.append(
                {
                    "x1": px1,
                    "y1": py1,
                    "x2": px2,
                    "y2": py2,
                    "label": label,
                    "score": score,
                }
            )

        return boxes_payload, labels, top_conf, frame_w, frame_h

    def send_if_pass(
        *,
        cctv_id: int,
        boxes: List[Dict[str, Any]],
        labels: List[str],
        top_conf: Optional[float],
        state: Dict[str, Any],
    ) -> None:
        if not labels:
            state["last_label"] = None
            state["hit_streak"] = 0
            return

        event_type, level = pick_event_type_and_level([normalize_label(x) for x in labels])
        if event_type is None or level is None:
            state["last_label"] = None
            state["hit_streak"] = 0
            return

        now = time.time()

        if now < float(state["cooldown_until"]):
            if args.debug:
                print(f"[SKIP] cooldown ({float(state['cooldown_until'])-now:.1f}s left)")
            return

        if state["last_label"] == event_type:
            state["hit_streak"] += 1
        else:
            state["last_label"] = event_type
            state["hit_streak"] = 1

        if args.debug:
            print(
                f"[HIT] cctv_id={cctv_id} type={event_type} "
                f"streak={state['hit_streak']}/{args.streak} top_conf={top_conf}"
            )

        if int(state["hit_streak"]) < int(args.streak):
            return

        if (now - float(state["last_post_ts"])) < float(args.min_interval_sec):
            if args.debug:
                print(f"[SKIP] min_interval ({args.min_interval_sec}s)")
            return

        payload = {
            "cctv_id": int(cctv_id),
            "level": int(level),
            "event_type": str(event_type),
            "detected_at": iso_now_local_seconds(),
            "confidence": float(top_conf) if top_conf is not None else None,
            "boxes": boxes,
        }

        res = post_detection(ai_url, payload, timeout_sec=args.timeout_sec)
        state["last_post_ts"] = now
        state["cooldown_until"] = now + float(args.cooldown_sec)
        state["hit_streak"] = 0
        state["last_label"] = None
        print(f"[SENT] cctv_id={cctv_id} type={event_type} level={level} conf={top_conf} -> {res}")

    if args.source_mode == "file":
        if not args.source:
            raise SystemExit("file mode: --source 가 필요합니다.")
        if args.cctv_id and args.cctv_id > 0:
            cctv_id = int(args.cctv_id)
        else:
            if args.group_no <= 0 or args.slot_no <= 0:
                raise SystemExit("file mode: cctv 지정 필요: --cctv-id 또는 (--group-no + --slot-no)")
            cctv_id = resolve_cctv_id_via_api(args.api, args.group_no, args.slot_no, timeout_sec=args.timeout_sec)

        state = {"last_post_ts": 0.0, "cooldown_until": 0.0, "last_label": None, "hit_streak": 0}
        frame_i = 0

        for r in model.predict(source=args.source, stream=True, imgsz=args.imgsz, conf=args.conf, verbose=False):
            frame_i += 1
            if (frame_i % args.every) != 0:
                continue
            boxes, labels, top_conf, _, _ = result_to_boxes_from_ultra(r)
            send_if_pass(cctv_id=cctv_id, boxes=boxes, labels=labels, top_conf=top_conf, state=state)

        print(f"[DONE] file mode frames_seen={frame_i}")
        return 0

    if args.group_no <= 0:
        raise SystemExit("mjpeg(jpg) mode: --group-no 가 필요합니다.")
    slots = parse_slots(args.slots) if args.slots else []
    if not slots:
        if args.slot_no > 0:
            slots = [int(args.slot_no)]
        else:
            raise SystemExit('mjpeg(jpg) mode: --slots "1-12" 또는 --slot-no 가 필요합니다.')

    slots = [s for s in slots if 1 <= int(s) <= 12]
    if not slots:
        raise SystemExit("mjpeg(jpg) mode: 슬롯 범위가 비었습니다. (1..12)")

    slot_to_cctv: Dict[int, int] = {}
    for s in slots:
        cid = resolve_cctv_id_via_api(args.api, int(args.group_no), int(s), timeout_sec=args.timeout_sec)
        slot_to_cctv[int(s)] = int(cid)

    print("[INFO] jpg mode group_no  =", args.group_no)
    print("[INFO] jpg slots          =", slots)
    print("[INFO] slot->cctv_id       =", slot_to_cctv)
    print("[INFO] stream url example  =", build_stream_jpg_url(args.api, int(args.group_no), int(slots[0])))
    print("[INFO] send_normalized     =", bool(args.send_normalized))

    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
    except Exception as e:
        raise SystemExit(f"jpg mode requires opencv-python + numpy: {e}")

    sess = requests.Session()

    states: Dict[int, Dict[str, Any]] = {
        s: {"last_post_ts": 0.0, "cooldown_until": 0.0, "last_label": None, "hit_streak": 0}
        for s in slots
    }

    tick = 0
    while True:
        for s in slots:
            tick += 1
            if (tick % int(args.every)) != 0:
                time.sleep(float(args.poll_sleep))
                continue

            url = build_stream_jpg_url(args.api, int(args.group_no), int(s))

            try:
                r = sess.get(url, timeout=float(args.timeout_sec))
                if r.status_code != 200:
                    if args.debug:
                        print(f"[WARN] GET {url} -> {r.status_code}")
                    time.sleep(float(args.poll_sleep))
                    continue
                data = r.content
                if not data:
                    time.sleep(float(args.poll_sleep))
                    continue
            except Exception as e:
                if args.debug:
                    print(f"[WARN] GET failed slot={s}: {e}")
                time.sleep(float(args.poll_sleep))
                continue

            try:
                arr = np.frombuffer(data, dtype=np.uint8)
                frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
                if frame is None:
                    time.sleep(float(args.poll_sleep))
                    continue
            except Exception as e:
                if args.debug:
                    print(f"[WARN] decode failed slot={s}: {e}")
                time.sleep(float(args.poll_sleep))
                continue

            try:
                results = model.predict(source=frame, imgsz=args.imgsz, conf=args.conf, verbose=False)
                rr = results[0]
            except Exception as e:
                print(f"[ERROR] predict failed slot={s}: {e}", file=sys.stderr)
                time.sleep(float(args.poll_sleep))
                continue

            boxes, labels, top_conf, _, _ = result_to_boxes_from_ultra(rr)
            cctv_id = slot_to_cctv[int(s)]
            send_if_pass(cctv_id=cctv_id, boxes=boxes, labels=labels, top_conf=top_conf, state=states[int(s)])

            time.sleep(float(args.poll_sleep))

        time.sleep(0.001)


if __name__ == "__main__":
    raise SystemExit(main())
