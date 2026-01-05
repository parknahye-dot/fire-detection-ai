from __future__ import annotations

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, FileResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.routers.health import router as health_router
from app.routers.events import router as events_router
from app.routers.groups import router as groups_router
from app.routers.cctv import router as cctv_router
from app.routers.employees import router as employees_router
from app.routers.sms_templates import router as sms_templates_router
from app.routers.sms_send import router as sms_send_router
from app.routers.ai_detections import router as ai_detections_router
from app.routers.ws_events import router as ws_events_router  # ✅ 추가(이미 반영됨)
from app.routers.streams import router as streams_router      # ✅ 추가(MJPEG)
from app.services.event_session import start_session_monitor
from app.routers import debug_overlay
from app.routers.system_setting import router as system_setting_router
from app.routers.users import router as users_router
from app.routers import users_auth

app = FastAPI()

# =========================================================
# Frontend (Vue dist) static serving (PROD for Electron)
# - Electron will open: http://localhost:8000
# - If dist exists: serve index.html and /assets/*
# - If dist missing: fall back to JSON on "/"
# =========================================================
FRONTEND_DIST = Path(os.getenv("FRONTEND_DIST", "/app/frontend_dist")).resolve()
ASSETS_DIR = FRONTEND_DIST / "assets"

if ASSETS_DIR.exists():
    # Vue build output: dist/assets/*
    app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")

# Routers (prefix/tags should be defined inside each router via APIRouter(...))
app.include_router(health_router)
app.include_router(events_router)
app.include_router(groups_router)
app.include_router(cctv_router)
app.include_router(employees_router)
app.include_router(sms_templates_router)
app.include_router(sms_send_router)
app.include_router(ai_detections_router)
app.include_router(ws_events_router)   # ✅ 추가(이미 반영됨)
app.include_router(streams_router)     # ✅ 추가(MJPEG)
app.include_router(debug_overlay.router)
app.include_router(system_setting_router)
app.include_router(users_router)
app.include_router(users_auth.router)


def _code_from_status(status_code: int) -> str:
    return {
        400: "BAD_REQUEST",
        404: "NOT_FOUND",
        409: "CONFLICT",
        422: "VALIDATION_ERROR",
    }.get(status_code, "HTTP_ERROR")


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    # If detail is a dict with {code, message, details}, keep it as-is.
    if isinstance(exc.detail, dict):
        code = exc.detail.get("code") or _code_from_status(exc.status_code)
        message = exc.detail.get("message") or ""
        details = exc.detail.get("details") or {}
        return JSONResponse(
            status_code=exc.status_code,
            content={"ok": False, "error": {"code": code, "message": message, "details": details}},
        )

    code = _code_from_status(exc.status_code)
    return JSONResponse(
        status_code=exc.status_code,
        content={"ok": False, "error": {"code": code, "message": str(exc.detail), "details": {}}},
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={
            "ok": False,
            "error": {
                "code": "VALIDATION_ERROR",
                "message": "Request validation failed",
                "details": {"errors": exc.errors()},
            },
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    # Avoid leaking internal details; keep a stable contract.
    return JSONResponse(
        status_code=500,
        content={
            "ok": False,
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "Internal server error",
                "details": {},
            },
        },
    )


@app.get("/")
def root():
    # If Vue dist exists, serve it (Electron/prod).
    index = FRONTEND_DIST / "index.html"
    if index.exists():
        return FileResponse(str(index))
    # Fallback: API-only mode (dev/debug)
    return {"ok": True, "data": {"service": "fire-project-backend"}}


@app.on_event("startup")
def _startup():
    start_session_monitor()
