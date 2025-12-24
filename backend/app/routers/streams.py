# backend/app/routers/streams.py
import os
import time
from typing import Generator, Tuple

import cv2
from fastapi import APIRouter
from fastapi.responses import StreamingResponse

router = APIRouter(prefix="/api/streams", tags=["streams"])


def _project_root() -> str:
    here = os.path.abspath(os.path.dirname(__file__))
    app_dir = os.path.abspath(os.path.join(here, ".."))   # .../app
    root = os.path.abspath(os.path.join(app_dir, ".."))   # .../(project root) -> container: /app
    return root


def _video_path_for(group_no: int, slot_no: int) -> str | None:
    root = _project_root()
    videos_dir = os.path.join(root, "videos")

    if group_no == 1:
        p = os.path.join(videos_dir, "test1.mp4")
        if os.path.exists(p):
            return p
        p2 = os.path.join(videos_dir, "test.mp4")
        if os.path.exists(p2):
            return p2
    return None


def _mjpeg_from_frames(
    frame_iter: Generator,
    fps: float,
    *,
    out_w: int = 640,
    out_h: int = 360,
    jpeg_quality: int = 70,
) -> Generator[bytes, None, None]:
    """
    multipart/x-mixed-replace; boundary=frame 형태로 송출
    - 끊김 완화: resize + jpeg quality down + fps cap
    """
    delay = 1.0 / fps if fps and fps > 0 else 0.1
    encode_params = [int(cv2.IMWRITE_JPEG_QUALITY), int(jpeg_quality)]

    for frame in frame_iter:
        # ✅ 인코딩 부담 줄이기: 다운스케일
        try:
            frame = cv2.resize(frame, (out_w, out_h), interpolation=cv2.INTER_AREA)
        except Exception:
            # resize 실패해도 스트림이 깨지지 않게 원본으로 진행
            pass

        ok, jpg = cv2.imencode(".jpg", frame, encode_params)
        if not ok:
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


def _iter_no_signal(width: int = 640, height: int = 360) -> Generator:
    import numpy as np

    img = np.zeros((height, width, 3), dtype=np.uint8)
    cv2.putText(img, "NO SIGNAL", (50, height // 2), cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 255, 255), 2)
    while True:
        yield img


def _iter_video(path: str) -> Tuple[Generator, float]:
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        return _iter_no_signal(), 5.0

    fps = cap.get(cv2.CAP_PROP_FPS)
    if not fps or fps <= 0:
        fps = 10.0

    def gen():
        try:
            while True:
                ok, frame = cap.read()
                if not ok:
                    # 끝까지 가면 처음으로 되감기 (시연 안정성)
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                yield frame
        finally:
            try:
                cap.release()
            except Exception:
                pass

    return gen(), float(fps)


@router.get("/{group_no}/{slot_no}.mjpg")
def stream_mjpg(group_no: int, slot_no: int):
    """
    MJPEG 스트림 (브라우저/FE에서 <img src>로 재생 가능)

    - group 1: videos/test1.mp4 (없으면 test.mp4)로 송출
    - source 없음: NO SIGNAL 반복
    """
    if group_no < 1 or group_no > 16 or slot_no < 1 or slot_no > 16:
        frame_iter = _iter_no_signal()
        return StreamingResponse(
            _mjpeg_from_frames(frame_iter, fps=5.0),
            media_type="multipart/x-mixed-replace; boundary=frame",
        )

    path = _video_path_for(group_no, slot_no)
    if not path:
        frame_iter = _iter_no_signal()
        return StreamingResponse(
            _mjpeg_from_frames(frame_iter, fps=5.0),
            media_type="multipart/x-mixed-replace; boundary=frame",
        )

    frame_iter, fps = _iter_video(path)

    # ✅ 끊김 완화: FPS 상한을 낮춰 CPU 스파이크 방지
    fps = min(max(fps, 3.0), 10.0)

    return StreamingResponse(
        _mjpeg_from_frames(
            frame_iter,
            fps=fps,
            out_w=640,
            out_h=360,
            jpeg_quality=70,
        ),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )
