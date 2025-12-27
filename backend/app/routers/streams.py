# backend/app/routers/streams.py
import os
import time
import threading
from dataclasses import dataclass
from typing import Dict, Generator, Optional

import cv2
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.db import get_conn  # ✅ DB 조회용

os.environ["OPENCV_FFMPEG_LOGLEVEL"] = "quiet"

router = APIRouter(prefix="/api/streams", tags=["streams"])

SLOTS_PER_GROUP = 12  # ✅ FE 정책(12칸)과 동일


def _project_root() -> str:
    here = os.path.abspath(os.path.dirname(__file__))
    app_dir = os.path.abspath(os.path.join(here, ".."))   # .../app
    root = os.path.abspath(os.path.join(app_dir, ".."))   # project root (container: /app)
    return root


def _videos_dir() -> str:
    return os.path.join(_project_root(), "videos")


def _video_path_from_db(group_no: int, slot_no: int) -> Optional[str]:
    """
    ✅ DB 기반 매핑
    - cctv(group_no, cctv_index) 조회
    - device_id를 '영상 파일명'으로 간주하여 videos/에서 찾는다.
    - 파일 없으면 None
    """
    if group_no < 1 or group_no > 16:
        return None
    if slot_no < 1 or slot_no > SLOTS_PER_GROUP:
        return None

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
        # dict cursor가 아니면 tuple일 수 있음
        device_id = row[0]

    if not device_id:
        return None

    name = str(device_id).strip()
    if not name:
        return None

    # ✅ 파일명만 허용(경로 주입 방지)
    name = os.path.basename(name)

    p = os.path.join(_videos_dir(), name)
    if os.path.exists(p):
        return p

    return None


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
    return StreamingResponse(
        _mjpeg_from_frames(supplier, fps=supplier.fps, out_w=640, out_h=360, jpeg_quality=70),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )
