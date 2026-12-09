from fastapi import FastAPI

from app.routes import ALL_ROUTERS


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    application = FastAPI(title="Hastakshar API", version="0.1.0")

    for router in ALL_ROUTERS:
        application.include_router(router)

    @application.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok"}

    return application


app = create_app()
