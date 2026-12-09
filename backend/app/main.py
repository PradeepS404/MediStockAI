from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.auth_routes import router as auth_router
from app.api.core_routes import router as core_router
from app.config import get_settings

settings = get_settings()

app = FastAPI(
    title="MediStock AI API",
    description="Predictive healthcare supply-chain intelligence platform: stockout forecasting, expiry tracking, smart redistribution, procurement planning, and AI decision intelligence.",
    version="1.0.0",
    docs_url="/docs" if settings.app_env == "development" else None,
    redoc_url="/redoc" if settings.app_env == "development" else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


# 1. Register API routes and health endpoint BEFORE frontend SPA static/fallback routes
app.include_router(auth_router)
app.include_router(core_router)


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": "medistock-ai-backend",
        "data_mode": settings.data_mode,
        "simulated": settings.data_mode == "mock",
    }


# 2. Serve compiled React SPA when frontend build artifacts are present
_FRONTEND_DIST: Path | None = settings.resolve_frontend_dist()
if _FRONTEND_DIST is not None:
    _ASSETS_DIR = _FRONTEND_DIST / "assets"
    if _ASSETS_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=str(_ASSETS_DIR)), name="frontend-assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_react_spa(full_path: str):
        # Never allow SPA fallback to intercept /api/* or /health
        normalized = full_path.lstrip("/")
        if normalized == "api" or normalized.startswith("api/") or normalized == "health":
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")

        if normalized:
            candidate = (_FRONTEND_DIST / normalized).resolve()
            if candidate.is_relative_to(_FRONTEND_DIST) and candidate.is_file():
                return FileResponse(str(candidate))

        return FileResponse(
            str(_FRONTEND_DIST / "index.html"),
            headers={"Cache-Control": "no-cache"},
        )
