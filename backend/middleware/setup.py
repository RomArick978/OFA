import logging
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from services.auth_service import PUBLIC_API_PATHS, auth_enabled, decode_token, get_token_from_request

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


def static_ready() -> bool:
    return (STATIC_DIR / "index.html").is_file()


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
    if not static_ready():
        logger.warning("Frontend static introuvable : %s", STATIC_DIR)

        @app.get("/")
        def missing_frontend():
            return JSONResponse(
                {
                    "detail": "Frontend non déployé",
                    "hint": "Sur Render, utilisez Runtime = Docker (pas Python natif).",
                    "api_health": "/api/health",
                    "static_dir": str(STATIC_DIR),
                },
                status_code=503,
            )

        return

    assets_dir = STATIC_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    index_path = STATIC_DIR / "index.html"

    @app.get("/")
    async def spa_index():
        return FileResponse(index_path)

    @app.get("/{full_path:path}")
    async def spa_fallback(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404, "Not Found")
        file_path = STATIC_DIR / full_path
        if file_path.is_file():
            return FileResponse(file_path)
        return FileResponse(index_path)
