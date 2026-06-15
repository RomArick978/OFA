import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from services.auth_service import PUBLIC_API_PATHS, auth_enabled, decode_token, get_token_from_request

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def get_cors_origins() -> list[str]:
    extra = os.getenv("ALLOWED_ORIGINS", "")
    origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
    if extra:
        origins.extend(o.strip() for o in extra.split(",") if o.strip())
    return origins


async def auth_middleware(request: Request, call_next):
    if not auth_enabled():
        return await call_next(request)

    path = request.url.path

    if path in PUBLIC_API_PATHS:
        return await call_next(request)

    if not path.startswith("/api/"):
        return await call_next(request)

    token = get_token_from_request(request)
    if not token or not decode_token(token):
        return JSONResponse({"detail": "Authentification requise"}, status_code=401)

    return await call_next(request)


def setup_static(app: FastAPI) -> None:
    if STATIC_DIR.exists():
        app.mount("/", StaticFiles(directory=str(STATIC_DIR), html=True), name="static")
