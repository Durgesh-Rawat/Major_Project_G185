from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.ratelimit import limiter
from app.database.session import SessionLocal
from app.routers import admin, applications, auth, candidates, jobs, notifications, public, recruiter, screening
from app.services import files
from app.services.screening_service import recover_interrupted_runs

logging.basicConfig(level=logging.INFO, format="%(levelname)s [%(name)s] %(message)s")
log = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    files.resumes_dir(), files.media_dir()
    n = recover_interrupted_runs()
    if n:
        log.warning("Marked %d interrupted screening run(s) as FAILED", n)
    yield


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(title="AI Resume Screener & Job Portal API", version="1.0.0", lifespan=lifespan,
                  docs_url=None if s.is_production else "/docs", redoc_url=None, openapi_url=None if s.is_production else "/openapi.json")
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    register_exception_handlers(app)

    app.add_middleware(CORSMiddleware, allow_origins=s.origins, allow_credentials=True,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"], allow_headers=["Content-Type", "Authorization"])

    @app.middleware("http")
    async def origin_check(request: Request, call_next):
        """CSRF defence for cookie auth: browsers always send Origin on cross-site unsafe requests; reject unknown ones."""
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            origin = request.headers.get("origin")
            if origin and origin.rstrip("/") not in s.origins:
                return JSONResponse({"detail": "Cross-origin request blocked."}, status_code=403)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    

    for r in (auth, candidates, jobs, applications, recruiter, screening, notifications, admin, public):
        app.include_router(r.router)

    # only avatars / logos are public; resumes are never mounted (they are served through authorised endpoints)
    files.media_dir()
    app.mount("/media", StaticFiles(directory=str(files.media_dir())), name="media")

    @app.get("/api/health", tags=["health"])
    def health():
        with SessionLocal() as db:
            db.execute(text("select 1"))
        return {"status": "ok"}

    @app.get("/api/health/ai", tags=["health"])
    def health_ai():
        from app.integrations import ai_engine

        try:
            return ai_engine.embedding_status()
        except Exception as exc:  # pragma: no cover
            return {"backend": "unavailable", "neural": False, "loadError": str(exc)[:200]}

    return app


app = create_app()
