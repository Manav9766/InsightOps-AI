import base64
import binascii
import os
import secrets

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes_analysis import router as analysis_router
from app.api.routes_history import router as history_router
from app.api.routes_reports import router as reports_router
from app.api.routes_upload import router as upload_router
from app.config import MULTIPART_OVERHEAD, Settings
from app.services.cloud_persistence import validate_cloud_settings


def credentials_match(value: str, settings: Settings) -> bool:
    scheme, _, token = value.partition(" ")
    if scheme.lower() != "basic":
        return False
    try:
        username, separator, password = base64.b64decode(token, validate=True).partition(b":")
    except (ValueError, binascii.Error):
        return False
    # Run both constant-time comparisons even if the first fails.
    username_ok = secrets.compare_digest(username, settings.username.encode())
    password_ok = secrets.compare_digest(password, settings.password.encode())
    return username_ok and password_ok and bool(separator)


def create_app(settings: Settings | None = None) -> FastAPI:
    validate_cloud_settings()
    settings = settings or Settings.from_env()
    app = FastAPI(
        title="InsightOps AI API",
        description="Backend API for evidence-checked CSV analytics.",
        version="1.0.0",
        docs_url=None if settings.production else "/docs",
        redoc_url=None if settings.production else "/redoc",
        openapi_url=None if settings.production else "/openapi.json",
    )
    app.state.settings = settings

    @app.middleware("http")
    async def guard_requests(request: Request, call_next):
        path = request.url.path
        if not (path == "/health" and request.method in {"GET", "HEAD"}):
            if settings.username and not credentials_match(request.headers.get("authorization", ""), settings):
                return JSONResponse(
                    {"detail": "Operator sign-in required."},
                    status_code=401,
                    headers={"WWW-Authenticate": 'Basic realm="InsightOps AI", charset="UTF-8"', "Cache-Control": "no-store"},
                )
            # HTTP Basic credentials may be cached by the browser. Block cross-site
            # state changes even when the browser sends cached credentials.
            if request.method not in {"GET", "HEAD", "OPTIONS"}:
                origin = request.headers.get("origin")
                if origin and origin != str(request.base_url).rstrip("/") and origin not in settings.origins:
                    return JSONResponse({"detail": "Origin not allowed."}, status_code=403)
            if path.rstrip("/") == "/api/upload/csv" and request.method == "POST":
                length = request.headers.get("content-length", "")
                if not (length.isascii() and length.isdecimal() and len(length) < 20):
                    return JSONResponse({"detail": "A valid Content-Length is required."}, status_code=411)
                if int(length) > settings.upload_limit + MULTIPART_OVERHEAD:
                    return JSONResponse({"detail": "CSV upload exceeds the size limit."}, status_code=413)
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        if settings.username:
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Frame-Options"] = "DENY"
        return response

    if settings.origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.origins),
            allow_credentials=bool(settings.username),
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        )
    for router in (upload_router, analysis_router, history_router, reports_router):
        app.include_router(router, prefix="/api")

    @app.api_route("/health", methods=["GET", "HEAD"], include_in_schema=False)
    def health_check():
        return {"status": "ok", "service": "insightops-ai-backend"}

    @app.get("/api/capabilities")
    def capabilities():
        # Never expose the value or shape of a server credential.
        return {"ai_planner": bool(os.getenv("OPENAI_API_KEY", "").strip())}

    if settings.static_dir:
        app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="web")
    else:
        @app.get("/")
        def root():
            return {"message": "InsightOps AI backend is running", "version": app.version}

    return app


app = create_app()
