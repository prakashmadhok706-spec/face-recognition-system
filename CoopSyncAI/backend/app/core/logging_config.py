"""Structured logging, request correlation IDs, and sanitized error handling."""

import contextvars
import logging
import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse

from app.core.config import LOG_LEVEL

request_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")


class RequestIDFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_ctx.get("-")
        return True


def configure_logging() -> logging.Logger:
    logging.basicConfig(
        level=getattr(logging, LOG_LEVEL, logging.INFO),
        format="%(asctime)s %(levelname)s [%(name)s] [req=%(request_id)s] %(message)s",
    )
    root_logger = logging.getLogger()
    req_filter = RequestIDFilter()
    for handler in root_logger.handlers:
        handler.addFilter(req_filter)
    return logging.getLogger("coopsync.api")


def register_middleware_and_handlers(app: FastAPI, logger: logging.Logger) -> None:
    @app.middleware("http")
    async def structured_request_logger(request: Request, call_next):
        req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        token = request_id_ctx.set(req_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("Unhandled exception on %s %s", request.method, request.url.path)
            request_id_ctx.reset(token)
            return JSONResponse(
                status_code=500,
                content={"detail": "Internal server error", "request_id": req_id},
                headers={"X-Request-ID": req_id},
            )
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = req_id
        if request.url.path != "/api/health":
            logger.info(
                "%s %s -> %s (%.2fms)",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
        request_id_ctx.reset(token)
        return response

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        req_id = request_id_ctx.get("-")
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.detail, "request_id": req_id},
            headers={"X-Request-ID": req_id},
        )
