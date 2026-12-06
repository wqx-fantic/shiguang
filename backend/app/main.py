from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.lifespan import lifespan
from app.core.rate_limit import READ_LIMIT, WRITE_LIMIT, check_rate_limit
from app.core.security import decode_access_token


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app.name,
        debug=settings.app.debug,
        lifespan=lifespan,
        docs_url="/docs" if settings.app.debug else None,
        redoc_url="/redoc" if settings.app.debug else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.app.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.app.api_prefix)

    @app.middleware("http")
    async def rate_limit_middleware(request: Request, call_next):
        if not request.url.path.startswith(settings.app.api_prefix):
            return await call_next(request)
        redis = getattr(request.app.state, "redis", None)
        if redis is None:
            return await call_next(request)
        scope = "read" if request.method in {"GET", "HEAD", "OPTIONS"} else "write"
        limit = READ_LIMIT if scope == "read" else WRITE_LIMIT
        try:
            await check_rate_limit(redis, f"{scope}:{_rate_limit_key(request)}", limit)
        except AppError as exc:
            return JSONResponse(
                status_code=exc.status,
                content={"code": exc.code, "message": exc.message, "details": None},
            )
        return await call_next(request)

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status,
            content={
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    @app.get("/", tags=["root"])
    async def root() -> dict[str, str]:
        return {
            "service": settings.app.name,
            "docs": "/docs",
            "health": f"{settings.app.api_prefix}/health",
        }

    return app


app = create_app()


def _rate_limit_key(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.lower().startswith("bearer "):
        user_id = decode_access_token(auth[7:], get_settings())
        if user_id is not None:
            return f"user:{user_id}"
    client = request.client
    return f"ip:{client.host if client is not None else 'unknown'}"
