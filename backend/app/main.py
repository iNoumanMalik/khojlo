from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    activity,
    admin,
    auth,
    businesses,
    categories,
    chat,
    check_ins,
    compare,
    feed,
    geo,
    kai,
    media,
    notifications,
    promotions,
    reviews,
    search,
    users,
)
from app.core.config import Settings, check_secret_key, settings
from app.core.database import engine
from app.db.schema_check import warn_if_outdated


def create_app(cfg: Settings = settings) -> FastAPI:
    """Builds the API. A function so tests can build one with other settings
    (e.g. ENVIRONMENT=production); `app` below is the one the server runs."""

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        check_secret_key(cfg)
        if cfg.SCHEMA_CHECK_ON_STARTUP:
            warn_if_outdated(engine)
        yield

    # Production serves no Swagger UI or OpenAPI schema (they map every endpoint for attackers).
    hide_docs = cfg.is_production
    application = FastAPI(
        title=cfg.PROJECT_NAME,
        version="0.1.0",
        description="Khojlo — discover new & hidden local businesses (60% evaluation build).",
        lifespan=lifespan,
        docs_url=None if hide_docs else "/docs",
        redoc_url=None if hide_docs else "/redoc",
        openapi_url=None if hide_docs else "/openapi.json",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_origin_regex=r"http://localhost:\d+",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    for module in (auth, users, activity, businesses, categories, feed, search, compare, media, geo,
                   reviews, check_ins, chat, notifications, promotions, admin, kai):
        application.include_router(module.router, prefix=cfg.API_V1_PREFIX)

    @application.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/", tags=["meta"])
    def root() -> dict[str, str]:
        info = {"name": cfg.PROJECT_NAME}
        if not hide_docs:
            info["docs"] = "/docs"
        return info

    return application


app = create_app()
