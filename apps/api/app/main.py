from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import get_settings, validate_settings, web_origins
from app.routes import ALL_ROUTERS

_STATUS_ERROR_CODES: dict[int, str] = {
    400: "bad_request",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    422: "validation_error",
    429: "rate_limited",
    501: "not_implemented",
    503: "upstream_unavailable",
}


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    validate_settings(settings)
    application = FastAPI(title="Hastakshar API", version="0.1.0")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=web_origins(settings),
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key"],
        expose_headers=["Retry-After"],
    )

    @application.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        if isinstance(exc.detail, dict) and "code" in exc.detail:
            code = str(exc.detail["code"])
            message = str(exc.detail.get("message") or code)
            details = exc.detail.get("details")
        else:
            code = _STATUS_ERROR_CODES.get(exc.status_code, f"http_{exc.status_code}")
            message = str(exc.detail) if exc.detail else code
            details = None

        error_body: dict[str, Any] = {"code": code, "message": message}
        if details is not None:
            error_body["details"] = jsonable_encoder(details)
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": error_body},
            headers=getattr(exc, "headers", None),
        )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Request validation failed",
                    "details": {"errors": jsonable_encoder(exc.errors())},
                }
            },
        )

    @application.middleware("http")
    async def cache_control_middleware(request: Request, call_next: Any) -> Any:
        response = await call_next(request)
        has_auth = "authorization" in request.headers or "cookie" in request.headers
        is_public_get = (
            request.method == "GET"
            and 200 <= response.status_code < 300
            and not has_auth
            and request.url.path.startswith("/api/v1/public/")
        )
        if is_public_get:
            response.headers["Cache-Control"] = (
                "public, max-age=60, s-maxage=300, stale-while-revalidate=600"
            )
        else:
            response.headers["Cache-Control"] = "private, no-store"
        return response

    for router in ALL_ROUTERS:
        application.include_router(router)

    @application.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
