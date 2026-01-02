# backend/app/routers/streams.py
import os
import time
import threading
from dataclasses import dataclass, field
from typing import Dict, Generator, Optional, List
import math

import cv2
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse, Response

from app.db import get_conn  # ✅ device_id 조회용 (cctv 매핑)
from app.services.event_session import get_overlay_boxes  # ✅ overlay boxes는 세션 서비스에서 읽음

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
    name = _slot_device_id_from_db(group_no, slot_no)
    if not name:
        return None

    p = os.path.join(_videos_dir(), name)
    if os.path.exists(p):
        return p
    return None


def _is_normalized_coord(v: float) -> bool:
    return 0.0 <= v <= 1.5


def _draw_boxes_inplace(frame, boxes: List[dict]) -> None:
    """
    ✅ frame 위에 boxes를 그립니다. (LABEL ONLY)
    - boxes 좌표가 normalized(0~1)이면 frame 크기에 맞춰 스케일
    - boxes 좌표가 pixel이면 그대로 사용
    - ✅ 텍스트는 label(FIRE/SMOKE 등)만 표시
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

        normalized = (
            _is_normalized_coord(x1)
            and _is_normalized_coord(y1)
            and _is_normalized_coord(x2)
            and _is_normalized_coord(y2)
        )

        if normalized:
            px1 = int(x1 * w)
            py1 = int(y1 * h)
            px2 = int(x2 * w)
            py2 = int(y2 * h)
        else:
            px1 = int(x1)
            py1 = int(y1)
            px2 = int(x2)
            py2 = int(y2)

        px1 = max(0, min(px1, w - 1))
        px2 = max(0, min(px2, w - 1))
        py1 = max(0, min(py1, h - 1))
        py2 = max(0, min(py2, h - 1))
        if px2 <= px1 or py2 <= py1:
            continue

        label = (b.get("label") or "").strip()

        cv2.rectangle(frame, (px1, py1), (px2, py2), (0, 0, 255), 2)

        if label:
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
            bx1 = px1
            by1 = max(0, py1 - th - 8)
            bx2 = min(w - 1, px1 + tw + 6)
            by2 = py1
            cv2.rectangle(frame, (bx1, by1), (bx2, by2), (0, 0, 255), -1)
            cv2.putText(
                frame,
                label,
                (px1 + 3, py1 - 6),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.6,
                (255, 255, 255),
                2,
            )


def _mjpeg_from_frames(
    frame_supplier: "BaseSupplier",
    fps: float,
    *,
    out_w: int,
    out_h: int,
    jpeg_quality: int = 70,
) -> Generator[bytes, None, None]:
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

    # ✅ (중요) 인스턴스별로 각각 생성되도록 default_factory 사용
    _lock: threading.Lock = field(default_factory=threading.Lock)

    _frame = None
    _stop: bool = False
    _thread: Optional[threading.Thread] = None
    _opened_ok: bool = False

    def start(self):
        # ✅ (중요) 이미 돌고 있으면 그냥 리턴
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
# ✅ JPG snapshot helpers
# -----------------------------
def _encode_jpg(frame, *, quality: int = 80) -> bytes:
    if frame is None:
        raise HTTPException(status_code=404, detail="no frame yet")
    ok, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        raise HTTPException(status_code=500, detail="jpeg encode failed")
    return buf.tobytes()


def _nosignal_stream(*, out_w: int, out_h: int, fps: float = 5.0, jpeg_quality: int = 70) -> StreamingResponse:
    sup = FrameSupplier(path="__nosignal__")
    sup._opened_ok = False
    return StreamingResponse(
        _mjpeg_from_frames(sup, fps=fps, out_w=out_w, out_h=out_h, jpeg_quality=jpeg_quality),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


# -----------------------------
# ✅ Mosaic helpers (12칸 1연결)
# -----------------------------
def _nosignal_frame(width: int, height: int):
    import numpy as np

    img = np.zeros((height, width, 3), dtype=np.uint8)
    cv2.putText(
        img,
        "NO SIGNAL",
        (max(10, width // 8), height // 2),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.0,
        (255, 255, 255),
        2,
    )
    return img


def _get_tile_frame(group_no: int, slot_no: int):
    """
    slot의 현재 프레임을 가져온다.
    - DB 매핑 없거나 프레임이 없으면 NO SIGNAL 프레임을 반환
    """
    path = _video_path_from_db(group_no, slot_no)
    if not path:
        return _nosignal_frame(640, 360)

    sup = _get_supplier(path)
    frm = sup.get_frame()
    if frm is None:
        return _nosignal_frame(640, 360)

    # ✅ overlay는 서버에서 그려서 송출
    boxes = get_overlay_boxes(group_no, slot_no)
    try:
        out = frm.copy()
        _draw_boxes_inplace(out, boxes)
        return out
    except Exception:
        return frm

    # --- DEBUG HEADERS (원인 확정용) ---
    hdr = {
        "X-Overlay-Boxes": str(len(boxes)),
        "X-Overlay-PID": str(os.getpid()),
        "X-Overlay-Group": str(group_no),
        "X-Overlay-Slot": str(slot_no),
    }

    if boxes:
        b0 = boxes[0] or {}
        hdr["X-Overlay-B0"] = f'{b0.get("x1")},{b0.get("y1")},{b0.get("x2")},{b0.get("y2")}'
        hdr["X-Overlay-B0-L"] = str(b0.get("label"))
        hdr["X-Overlay-B0-S"] = str(b0.get("score"))

    # boxes가 있는데도 픽셀이 안 바뀌는 케이스를 확정하기 위해,
    # boxes가 1개라도 있으면 좌상단에 아주 작은 점을 찍어 "무조건 픽셀 변화"를 만들겠습니다.
    # (overlay.jpg는 디버그/표시용이므로 이 처리로 시스템이 꼬이지 않습니다)
    try:
        if boxes:
            base[2:8, 2:8] = (0, 0, 255)
    except Exception:
        pass



def _build_mosaic_frame(group_no: int, *, tile_w: int, tile_h: int):
    """
    4x3(=12) mosaic 프레임을 만든다.
    - 각 타일은 (tile_w x tile_h)로 리사이즈 후 합성
    """
    import numpy as np

    tiles = []
    for slot in range(1, SLOTS_PER_GROUP + 1):
        frm = _get_tile_frame(group_no, slot)
        try:
            frm = cv2.resize(frm, (tile_w, tile_h), interpolation=cv2.INTER_AREA)
        except Exception:
            frm = _nosignal_frame(tile_w, tile_h)
        tiles.append(frm)

    rows = []
    for r in range(3):  # 3 rows
        row = np.hstack(tiles[r * 4 : (r + 1) * 4])
        rows.append(row)

    mosaic = np.vstack(rows)
    return mosaic


@router.get("/{group_no}/mosaic.mjpg")
def stream_mosaic_mjpg(group_no: int):
    """
    ✅ 12칸 Mosaic 스트림 (그리드 전용: 1연결)
    - 4x3(12) 프레임을 한 장으로 합성
    - ✅ overlay 박스는 각 타일에 서버에서 그려서 송출
    """
    if group_no < 1 or group_no > 16:
        return _nosignal_stream(out_w=1280, out_h=540, fps=5.0, jpeg_quality=70)

    # ✅ 타일 크기(4x3) → 1280x540
    tile_w = 320
    tile_h = 180

    def gen():
        fps = 6.0
        delay = 1.0 / fps
        encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), 70]

        while True:
            frm = _build_mosaic_frame(group_no, tile_w=tile_w, tile_h=tile_h)

            ok, jpg = cv2.imencode(".jpg", frm, encode_params)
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

    return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame")


# -----------------------------
# Routes
# -----------------------------
@router.get("/{group_no}/{slot_no}.mjpg")
def stream_mjpg(group_no: int, slot_no: int):
    """
    ✅ 개별 스트림 (그리드/상세 공용)
    - DB 기반으로 해당 슬롯의 device_id(파일명) 조회
    - 없으면 NO SIGNAL
    - ✅ overlay는 event_session in-memory cache 기준
    """
    if group_no < 1 or group_no > 16 or slot_no < 1 or slot_no > SLOTS_PER_GROUP:
        return _nosignal_stream(out_w=640, out_h=360, fps=5.0, jpeg_quality=70)

    path = _video_path_from_db(group_no, slot_no)
    if not path:
        return _nosignal_stream(out_w=640, out_h=360, fps=5.0, jpeg_quality=70)

    supplier = _get_supplier(path)

    def gen():
        fps = supplier.fps
        delay = 1.0 / fps if fps and fps > 0 else 0.1
        encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), 70]

        while True:
            frm = supplier.get_frame()
            if frm is None:
                time.sleep(0.05)
                continue

            # ✅ 1) 먼저 640x360으로 고정 (박스 기준 프레임)
            try:
                base = cv2.resize(frm, (640, 360), interpolation=cv2.INTER_AREA)
            except Exception:
                base = frm.copy() if frm is not None else frm

            # ✅ 2) 그 다음 박스 그리기 (해상도 맞춘 뒤)
            boxes = get_overlay_boxes(group_no, slot_no)
            try:
                _draw_boxes_inplace(base, boxes)
            except Exception:
                pass

            # ✅ 3) 인코딩
            ok, jpg = cv2.imencode(".jpg", base, encode_params)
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

    # ✅ ✅ ✅ (치명 수정) StreamingResponse를 반드시 반환
    return StreamingResponse(
        gen(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


# ✅ (선택) 디버그/검증용: overlay가 그려진 1장
# ⚠️ 중요: 반드시 "/{slot_no}.jpg" 보다 먼저 정의해야 "1.overlay.jpg"가 jpg 라우트에 잡히지 않습니다.
@router.get("/{group_no}/{slot_no}.overlay.jpg")
def slot_overlay_jpg(group_no: int, slot_no: int):
    if group_no < 1 or group_no > 16 or slot_no < 1 or slot_no > SLOTS_PER_GROUP:
        raise HTTPException(status_code=400, detail="invalid group/slot")

    path = _video_path_from_db(group_no, slot_no)
    if not path:
        raise HTTPException(status_code=404, detail="no signal")

    sup = _get_supplier(path)
    frm = sup.get_frame()
    if frm is None:
        raise HTTPException(status_code=404, detail="no frame yet")

    # ✅ overlay 박스
    boxes = get_overlay_boxes(group_no, slot_no)

    # ✅ 기준 프레임(=AI 입력과 동일) 640x360로 먼저 맞추고, 그 위에 박스 그림
    try:
        base = cv2.resize(frm, (640, 360), interpolation=cv2.INTER_AREA)
    except Exception:
        base = frm.copy() if frm is not None else frm

    try:
        _draw_boxes_inplace(base, boxes)
    except Exception:
        pass

    # --- DEBUG HEADERS (원인 확정용) ---
    hdr = {
        "X-Overlay-Boxes": str(len(boxes)),
        "X-Overlay-PID": str(os.getpid()),
        "X-Overlay-Group": str(group_no),
        "X-Overlay-Slot": str(slot_no),
    }
    if boxes:
        b0 = boxes[0] or {}
        hdr["X-Overlay-B0"] = f'{b0.get("x1")},{b0.get("y1")},{b0.get("x2")},{b0.get("y2")}'
        hdr["X-Overlay-B0-L"] = str(b0.get("label"))
        hdr["X-Overlay-B0-S"] = str(b0.get("score"))

        # (선택) boxes가 있는데도 픽셀이 안 바뀌는 케이스 확정용: 아주 작은 점 1개
        # overlay.jpg는 디버그용 단일 프레임이므로 시스템 동작에 영향 없습니다.
        try:
            base[2:8, 2:8] = (0, 0, 255)
        except Exception:
            pass

    return Response(
        content=_encode_jpg(base, quality=80),
        media_type="image/jpeg",
        headers=hdr,
    )



# ✅ ✅ ✅ "현재 프레임 1장" (AI 추론용: RAW 프레임)
@router.get("/{group_no}/{slot_no}.jpg")
def slot_jpg(group_no: int, slot_no: int):
    """
    ✅ AI 추론용: "현재 화면 1장" (RAW)
    - 서버가 박스를 그려서 내보내는 것은 .mjpg에서만 수행
    - .jpg는 추론 입력으로 쓰므로 overlay를 절대 그리지 않는다
    """
    if group_no < 1 or group_no > 16 or slot_no < 1 or slot_no > SLOTS_PER_GROUP:
        raise HTTPException(status_code=400, detail="invalid group/slot")

    path = _video_path_from_db(group_no, slot_no)
    if not path:
        raise HTTPException(status_code=404, detail="no signal")

    sup = _get_supplier(path)
    frm = sup.get_frame()
    if frm is None:
        raise HTTPException(status_code=404, detail="no frame yet")

    # ✅ RAW는 FE 송출 규격과 동일하게 640x360로 고정
    try:
        frm = cv2.resize(frm, (640, 360), interpolation=cv2.INTER_AREA)
    except Exception:
        pass

    return Response(content=_encode_jpg(frm, quality=80), media_type="image/jpeg")
