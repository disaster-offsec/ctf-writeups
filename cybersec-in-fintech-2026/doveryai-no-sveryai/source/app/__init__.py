import os
import secrets

from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware
from starlette.responses import FileResponse
from starlette.staticfiles import StaticFiles

from .persistence import initialize
from .routes.api import api
from .settings import ROOT


def create_app() -> FastAPI:
    initialize()

    app = FastAPI(
        title="Kontur Settlement Control",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )
    app.add_middleware(
        SessionMiddleware,
        secret_key=secrets.token_hex(32),
        same_site="lax",
    )
    app.state.flag = os.getenv("FLAG", "control_marker_unavailable")
    app.include_router(api)
    app.mount(
        "/static",
        StaticFiles(directory=ROOT / "app" / "static"),
        name="static",
    )

    @app.get("/")
    async def home() -> FileResponse:
        return FileResponse(
            ROOT / "app" / "templates" / "index.html",
            media_type="text/html",
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "kontur-console"}

    return app
