import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from app.config import Settings
from app.database import create_db
from app.rag.embeddings import IndexUnavailable
from app.rag.index import VectorIndex
from app.rag.providers import SearchProviders
from app.rag.routes import router as knowledge
from app.research.graph import Runner
from app.research.routes import router as execution
from app.research.store import recover
from app.routes import router, sessions
from app.schemas import ErrorDetail, ErrorResponse

logger = logging.getLogger("researchhive")
logger.propagate = False
if not logger.handlers:
    logger.addHandler(logging.StreamHandler())


def error(status: int, code: str, message: str, headers: dict | None = None) -> JSONResponse:
    body = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(body.model_dump(), status_code=status, headers=headers)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    logger.setLevel(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = create_db(settings.database_url)
        app.state.index = VectorIndex(settings)
        app.state.providers = SearchProviders(settings)
        app.state.runner = Runner(app.state.engine, app.state.index, app.state.providers)
        try:
            recover(app.state.engine)
            yield
        finally:
            await app.state.runner.close()
            app.state.index.close()
            app.state.engine.dispose()

    app = FastAPI(title="ResearchHive AI", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings

    @app.middleware("http")
    async def log_request(request: Request, call_next: RequestResponseEndpoint) -> Response:
        start = perf_counter()
        request_id = str(uuid4())
        fields = {"request_id": request_id, "method": request.method}
        try:
            # CORS controls response visibility. Reject foreign form writes before parsing.
            origin = request.headers.get("origin")
            if (
                request.method not in {"GET", "HEAD", "OPTIONS"}
                and origin is not None
                and origin not in settings.cors_origins
                and not (
                    request.url.hostname in {"localhost", "127.0.0.1", "::1"}
                    and origin == str(request.base_url).rstrip("/")
                )
            ):
                response = error(403, "origin_denied", "Request origin is not permitted")
            elif request.method == "POST" and request.url.path.rstrip("/") == "/api/v1/documents":
                length = request.headers.get("content-length", "")
                if not length.isdecimal():
                    response = error(411, "length_required", "Content-Length required")
                elif int(length) > settings.max_pdf_mb * 1024**2 + 65536:
                    response = error(413, "too_large", "PDF exceeds the upload limit")
                else:
                    response = await call_next(request)
            else:
                response = await call_next(request)
        except Exception as exc:
            # SQLAlchemy exceptions can contain bound parameters, including private questions.
            fields["exception"] = type(exc).__name__
            response = error(500, "internal_error", "Unexpected server error")
        fields.update(
            timestamp=datetime.now(UTC).isoformat(),
            route=getattr(request.scope.get("route"), "path", None),
            status=response.status_code,
            duration_ms=round((perf_counter() - start) * 1000, 2),
        )
        logger.log(
            logging.ERROR if response.status_code >= 500 else logging.INFO, json.dumps(fields)
        )
        response.headers["X-Request-ID"] = request_id
        response.headers.setdefault("Cache-Control", "no-store")
        return response

    @app.exception_handler(IndexUnavailable)
    async def index_failure(_: Request, exc: IndexUnavailable) -> JSONResponse:
        return error(503, "index_unavailable", str(exc))

    @app.exception_handler(HTTPException)
    async def handle_http(_: Request, exc: HTTPException) -> JSONResponse:
        code = {404: "not_found", 409: "conflict", 503: "unavailable"}.get(
            exc.status_code, "http_error"
        )
        return error(exc.status_code, code, exc.detail, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0]
        field = ".".join(map(str, first["loc"]))
        return error(422, "validation_error", f"{field}: {first['msg']}")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Content-Type", "Last-Event-ID"],
    )
    app.include_router(router)
    app.include_router(knowledge)
    app.include_router(execution)
    app.include_router(
        sessions,
        prefix="/api/v1",
        responses={422: {"model": ErrorResponse}, 500: {"model": ErrorResponse}},
    )
    return app


app = create_app()
