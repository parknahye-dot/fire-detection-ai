# backend/app/routers/streams.py
import os
import time
import threading
from dataclasses import dataclass
from typing import Dict, Generator, Optional, List, Tuple, Any

import cv2
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.db import get_conn  # ✅ DB 조회용

os.environ["OPENCV_FFMPEG_LOGLEVEL"] = "quiet"

router = APIRouter(prefix="/api/streams", tags=["streams"])

SLOTS_PER_GROUP = 12  # ✅ FE 정책(12칸)과 동일

# =========================
# ✅ Box overlay (DB 기반)
# =========================
# NOTE: event_box 스키마는 프로젝트마다 다를 수 있음.
# 아래 구현은 "일반적으로 많이 쓰는" 컬럼명을 기준으로 작성했습니다. (추측입니다)
# - event_box: (event_id, x1, y1, x2, y2, label, confidence, created_at ...)
# 컬럼명이 다르면 조회는 실패하지만 스트리밍은 계속 됩니다(박스만 안 그림).

_BOX_CACHE_TTL_SEC = 0.5  # 너무 자주 DB 때리지 않도록
_BOX_CACHE_LOCK = threading.Lock()
# key: (group_no, slot_no) -> (ts, boxes)
_BOX_CACHE: Dict[Tuple[int, int], Tuple[float, List[dict]]] = {}


def _project_root() -> str:
    here = os.path.abspath(os.path.dirname(__file__))
    app_dir = os.path.abspath(os.path.join(here, ".."))   # .../app
    root = os.path.abspath(os.path.join(app_dir, ".."))   # project root (container: /app)
    return root


def _videos_dir() -> str:
    return os.path.join(_project_root(), "videos")


def _slot_device_id_from_db(group_no: int, slot_no: int) -> Optional[str]:
    """
    ✅ DB 기반 매핑
    - cctv(group_no, cctv_index) 조회
    - device_id를 '영상 파일명'으로 간주하여 videos/에서 찾는다.
    """
    if group_no < 1 or group_no > 16:
        return None
    if slot_no < 1 or slot_no > SLOTS_PER_GROUP:
        return None

    row = None
    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT device_id
                    FROM cctv
                    WHERE group_no=%s AND cctv_index=%s
                    LIMIT 1
                    """,
                    (group_no, slot_no),
                )
                row = cur.fetchone()
        finally:
            conn.close()
    except Exception:
        return None

    device_id = None
    if isinstance(row, dict):
        device_id = row.get("device_id")
    elif row:
        device_id = row[0]

    if not device_id:
        return None

    name = str(device_id).strip()
    if not name:
        return None

    # ✅ 파일명만 허용(경로 주입 방지)
    name = os.path.basename(name)
    return name


def _video_path_from_db(group_no: int, slot_no: int) -> Optional[str]:
    """
    videos/{device_id} 실존 시 경로 반환
    """
    name = _slot_device_id_from_db(group_no, slot_no)
    if not name:
        return None

    p = os.path.join(_videos_dir(), name)
    if os.path.exists(p):
        return p
    return None


def _fetch_latest_boxes_from_db(group_no: int, slot_no: int) -> List[dict]:
    """
    ✅ (group_no, slot_no) 기준 "현재 ACTIVE(NEW) 이벤트"의 박스 목록을 조회 (추측 스키마)
    - cctv(group_no, cctv_index) -> c.id
    - event: status='NEW' 최신 1건
    - event_box: event_id 기준 박스들

    반환 예:
      [{"x1":..., "y1":..., "x2":..., "y2":..., "label":"FIRE", "confidence":0.72}, ...]
    """
    if group_no < 1 or group_no > 16:
        return []
    if slot_no < 1 or slot_no > SLOTS_PER_GROUP:
        return []

    try:
        conn = get_conn()
        try:
            with conn.cursor() as cur:
                # 1) 해당 슬롯의 active event_id(NEW) 찾기
                cur.execute(
                    """
                    SELECT e.id AS event_id
                    FROM event e
                    JOIN cctv c ON c.id = e.cctv_id
                    WHERE c.group_no=%s AND c.cctv_index=%s
                      AND e.status='NEW'
                    ORDER BY e.id DESC
                    LIMIT 1
                    """,
                    (group_no, slot_no),
                )
                ev = cur.fetchone()
                if not ev:
                    return []

                event_id = ev["event_id"] if isinstance(ev, dict) else ev[0]
                if not event_id:
                    return []

                # 2) event_box 조회
                # (컬럼명은 추측입니다. 다르면 예외로 빠지고 [] 반환)
                cur.execute(
                    """
                    SELECT
                      x1, y1, x2, y2,
                      label,
                      confidence
                    FROM event_box
                    WHERE event_id=%s
                    ORDER BY id ASC
                    """,
                    (event_id,),
                )
                rows = cur.fetchall() or []
        finally:
            conn.close()

        out: List[dict] = []
        for r in rows:
            if isinstance(r, dict):
                out.append(
                    {
                        "x1": r.get("x1"),
                        "y1": r.get("y1"),
                        "x2": r.get("x2"),
                        "y2": r.get("y2"),
                        "label": r.get("label"),
                        "confidence": r.get("confidence"),
                    }
                )
            else:
                # tuple fallback
                out.append(
                    {
                        "x1": r[0],
                        "y1": r[1],
                        "x2": r[2],
                        "y2": r[3],
                        "label": r[4] if len(r) > 4 else None,
                        "confidence": r[5] if len(r) > 5 else None,
                    }
                )
        return out
    except Exception:
        # ✅ 박스 조회 실패해도 스트림은 살아야 함
        return []


def _get_boxes_cached(group_no: int, slot_no: int) -> List[dict]:
    now = time.time()
    key = (group_no, slot_no)
    with _BOX_CACHE_LOCK:
        hit = _BOX_CACHE.get(key)
        if hit:
            ts, boxes = hit
            if (now - ts) < _BOX_CACHE_TTL_SEC:
                return boxes

    boxes = _fetch_latest_boxes_from_db(group_no, slot_no)
    with _BOX_CACHE_LOCK:
        _BOX_CACHE[key] = (now, boxes)
    return boxes


def _is_normalized_box(x: float, y: float, w: float, h: float) -> bool:
    """
    박스 좌표가 0~1 범위(정규화)인지 추정.
    """
    # 아주 단순한 휴리스틱: 좌표가 1.5 이하이면 normalized 가능성이 높다고 판단
    return 0 <= x <= 1.5 and 0 <= y <= 1.5 and 0 <= w <= 1.5 and 0 <= h <= 1.5


def _draw_boxes_inplace(frame, boxes: List[dict]) -> None:
    """
    frame 위에 boxes를 그립니다.
    - boxes 좌표가 normalized(0~1)면 frame 크기에 맞춰 스케일
    - boxes 좌표가 pixel이면 그대로 사용
    """
    if frame is None or not boxes:
        return

    h, w = frame.shape[:2]
    for b in boxes:
        try:
            x1 = float(b.get("x1"))
            y1 = float(b.get("y1"))
            x2 = float(b.get("x2"))
            y2 = float(b.get("y2"))
        except Exception:
            continue

        # 좌표 정규화 여부 추정
        if _is_normalized_box(x1, y1, x2, y2):
            px1 = int(x1 * w)
            py1 = int(y1 * h)
            px2 = int(x2 * w)
            py2 = int(y2 * h)
        else:
            px1 = int(x1)
            py1 = int(y1)
            px2 = int(x2)
            py2 = int(y2)

        # clamp
        px1 = max(0, min(px1, w - 1))
        px2 = max(0, min(px2, w - 1))
        py1 = max(0, min(py1, h - 1))
        py2 = max(0, min(py2, h - 1))
        if px2 <= px1 or py2 <= py1:
            continue

        label = b.get("label") or ""
        conf = b.get("confidence")
        try:
            conf_f = float(conf) if conf is not None else None
        except Exception:
            conf_f = None

        # 박스
        cv2.rectangle(frame, (px1, py1), (px2, py2), (0, 0, 255), 2)

        # 텍스트
        text = label
        if conf_f is not None:
            text = f"{label} {conf_f:.2f}" if label else f"{conf_f:.2f}"

        if text:
            # 배경 박스
            (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            bx1 = px1
            by1 = max(0, py1 - th - 8)
            bx2 = min(w - 1, px1 + tw + 6)
            by2 = py1
            cv2.rectangle(frame, (bx1, by1), (bx2, by2), (0, 0, 255), -1)
            cv2.putText(frame, text, (px1 + 3, py1 - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)


def _mjpeg_from_frames(
    frame_supplier: "BaseSupplier",
    fps: float,
    *,
    out_w: int,
    out_h: int,
    jpeg_quality: int = 70,
) -> Generator[bytes, None, None]:
    """
    multipart/x-mixed-replace; boundary=frame
    """
    delay = 1.0 / fps if fps and fps > 0 else 0.1
    encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), int(jpeg_quality)]

    while True:
        frame = frame_supplier.get_frame()
        if frame is None:
            time.sleep(0.05)
            continue

        try:
            frame = cv2.resize(frame, (out_w, out_h), interpolation=cv2.INTER_AREA)
        except Exception:
            pass

        ok, jpg = cv2.imencode(".jpg", frame, encode_params)
        if not ok:
            time.sleep(delay)
            continue

        chunk = jpg.tobytes()
        yield (
            b"--frame\r\n"
            b"Content-Type: image/jpeg\r\n"
            + f"Content-Length: {len(chunk)}\r\n\r\n".encode("utf-8")
            + chunk
            + b"\r\n"
        )
        time.sleep(delay)


def _iter_no_signal(width: int, height: int) -> Generator:
    import numpy as np

    img = np.zeros((height, width, 3), dtype=np.uint8)
    cv2.putText(
        img,
        "NO SIGNAL",
        (50, height // 2),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.2,
        (255, 255, 255),
        2,
    )
    while True:
        yield img


class BaseSupplier:
    def get_frame(self):
        raise NotImplementedError


@dataclass
class FrameSupplier(BaseSupplier):
    """
    ✅ mp4 파일당 VideoCapture 1개만 열어서 프레임 갱신(요청마다 재오픈 방지)
    """
    path: str
    fps: float = 10.0
    _lock: threading.Lock = threading.Lock()
    _frame = None
    _stop: bool = False
    _thread: Optional[threading.Thread] = None
    _opened_ok: bool = False

    def start(self):
        if self._thread and self._thread.is_alive():
            return

        cap = cv2.VideoCapture(self.path)
        if not cap.isOpened():
            self._opened_ok = False
            self._thread = None
            return

        self._opened_ok = True

        fps = cap.get(cv2.CAP_PROP_FPS)
        if fps and fps > 0:
            self.fps = float(fps)

        self.fps = min(max(self.fps, 3.0), 10.0)

        def run():
            try:
                while not self._stop:
                    ok, frame = cap.read()
                    if not ok:
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    with self._lock:
                        self._frame = frame
                    time.sleep(1.0 / self.fps)
            finally:
                try:
                    cap.release()
                except Exception:
                    pass

        self._stop = False
        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def get_frame(self):
        if not self._opened_ok:
            return next(_iter_no_signal(640, 360))
        with self._lock:
            return self._frame

    def stop(self):
        self._stop = True


# ✅ 전역 캐시: mp4 경로별 FrameSupplier 1개
_SUPPLIERS: Dict[str, FrameSupplier] = {}
_SUPPLIERS_LOCK = threading.Lock()


def _get_supplier(path: str) -> FrameSupplier:
    with _SUPPLIERS_LOCK:
        sup = _SUPPLIERS.get(path)
        if sup is None:
            sup = FrameSupplier(path=path)
            _SUPPLIERS[path] = sup
        sup.start()
        return sup


# -----------------------------
# ✅ Mosaic Supplier (그리드 1연결)
# -----------------------------
@dataclass
class MosaicSupplier(BaseSupplier):
    group_no: int
    out_w: int = 1280       # 4x3 모자이크 전체 크기
    out_h: int = 720
    fps: float = 5.0        # 모자이크는 5fps 권장
    _lock: threading.Lock = threading.Lock()
    _frame = None
    _stop: bool = False
    _thread: Optional[threading.Thread] = None

    def start(self):
        if self._thread and self._thread.is_alive():
            return

        tile_cols = 4
        tile_rows = 3
        tile_w = self.out_w // tile_cols
        tile_h = self.out_h // tile_rows

        def run():
            import numpy as np

            no_sig_gen = _iter_no_signal(tile_w, tile_h)

            while not self._stop:
                canvas = np.zeros((self.out_h, self.out_w, 3), dtype=np.uint8)

                for slot in range(1, SLOTS_PER_GROUP + 1):
                    r = (slot - 1) // tile_cols
                    c = (slot - 1) % tile_cols
                    x0 = c * tile_w
                    y0 = r * tile_h

                    path = _video_path_from_db(self.group_no, slot)
                    frm = None
                    if path:
                        sup = _get_supplier(path)
                        frm = sup.get_frame()

                    if frm is None:
                        tile = next(no_sig_gen)
                    else:
                        # ✅ 박스 오버레이(타일에 반영)
                        # - 각 slot의 active event_box를 가져와 현재 프레임에 그림
                        boxes = _get_boxes_cached(self.group_no, slot)
                        try:
                            # 원본 프레임에 그린 뒤 리사이즈
                            frm2 = frm.copy()
                            _draw_boxes_inplace(frm2, boxes)
                            tile = cv2.resize(frm2, (tile_w, tile_h), interpolation=cv2.INTER_AREA)
                        except Exception:
                            try:
                                tile = cv2.resize(frm, (tile_w, tile_h), interpolation=cv2.INTER_AREA)
                            except Exception:
                                tile = next(no_sig_gen)

                    canvas[y0:y0 + tile_h, x0:x0 + tile_w] = tile

                with self._lock:
                    self._frame = canvas

                time.sleep(1.0 / self.fps)

        self._stop = False
        self._thread = threading.Thread(target=run, daemon=True)
        self._thread.start()

    def get_frame(self):
        with self._lock:
            return self._frame

    def stop(self):
        self._stop = True


# ✅ 전역 캐시: group별 MosaicSupplier 1개
_MOSAIC: Dict[int, MosaicSupplier] = {}
_MOSAIC_LOCK = threading.Lock()


def _get_mosaic(group_no: int) -> MosaicSupplier:
    with _MOSAIC_LOCK:
        ms = _MOSAIC.get(group_no)
        if ms is None:
            ms = MosaicSupplier(group_no=group_no, fps=5.0, out_w=1280, out_h=720)
            _MOSAIC[group_no] = ms
        ms.start()
        return ms


# -----------------------------
# Routes
# -----------------------------
@router.get("/{group_no}/mosaic.mjpg")
def stream_mosaic(group_no: int):
    """
    ✅ 그리드용(권장): 12칸을 1개의 MJPEG로 제공
    - DB 기반으로 slot별 device_id(파일명) 조회
    - ✅ (추가) slot별 active event_box가 있으면 박스를 프레임에 그려서 합성
    """
    if group_no < 1 or group_no > 16:
        ms = MosaicSupplier(group_no=0, fps=5.0, out_w=1280, out_h=720)
        ms.start()
        return StreamingResponse(
            _mjpeg_from_frames(ms, fps=5.0, out_w=1280, out_h=720, jpeg_quality=70),
            media_type="multipart/x-mixed-replace; boundary=frame",
        )

    ms = _get_mosaic(group_no)
    return StreamingResponse(
        _mjpeg_from_frames(ms, fps=ms.fps, out_w=1280, out_h=720, jpeg_quality=70),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@router.get("/{group_no}/{slot_no}.mjpg")
def stream_mjpg(group_no: int, slot_no: int):
    """
    ✅ 개별 스트림 (상세/확대용)
    - DB 기반으로 해당 슬롯의 device_id(파일명) 조회
    - 없으면 NO SIGNAL
    - ✅ (추가) active event_box가 있으면 박스를 프레임에 그려 송출
    """
    if group_no < 1 or group_no > 16 or slot_no < 1 or slot_no > 16:
        sup = FrameSupplier(path="__nosignal__")
        sup._opened_ok = False
        return StreamingResponse(
            _mjpeg_from_frames(sup, fps=5.0, out_w=640, out_h=360, jpeg_quality=70),
            media_type="multipart/x-mixed-replace; boundary=frame",
        )

    path = _video_path_from_db(group_no, slot_no)
    if not path:
        sup = FrameSupplier(path="__nosignal__")
        sup._opened_ok = False
        return StreamingResponse(
            _mjpeg_from_frames(sup, fps=5.0, out_w=640, out_h=360, jpeg_quality=70),
            media_type="multipart/x-mixed-replace; boundary=frame",
        )

    supplier = _get_supplier(path)

    # ✅ 여기서 supplier.get_frame() 결과에 박스를 그려야 하므로,
    # 기존 _mjpeg_from_frames()에 "post-process" 훅을 넣지 않고,
    # 이 엔드포인트 전용 generator를 하나 더 둡니다.
    def gen():
        fps = supplier.fps
        delay = 1.0 / fps if fps and fps > 0 else 0.1
        encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), 70]

        while True:
            frm = supplier.get_frame()
            if frm is None:
                time.sleep(0.05)
                continue

            # ✅ 박스 가져오기(캐시 적용)
            boxes = _get_boxes_cached(group_no, slot_no)

            try:
                frm2 = frm.copy()
                _draw_boxes_inplace(frm2, boxes)
                frm2 = cv2.resize(frm2, (640, 360), interpolation=cv2.INTER_AREA)
            except Exception:
                try:
                    frm2 = cv2.resize(frm, (640, 360), interpolation=cv2.INTER_AREA)
                except Exception:
                    frm2 = frm

            ok, jpg = cv2.imencode(".jpg", frm2, encode_params)
            if not ok:
                time.sleep(delay)
                continue

            chunk = jpg.tobytes()
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n"
                + f"Content-Length: {len(chunk)}\r\n\r\n".encode("utf-8")
                + chunk
                + b"\r\n"
            )
            time.sleep(delay)

    return StreamingResponse(
        gen(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )
