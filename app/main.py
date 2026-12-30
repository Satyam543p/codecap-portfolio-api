from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from .config import settings
from .db import async_session_factory, init_db
from .routes import admin, agent, health, public
from .seed import seed_if_empty

UPLOADS_DIR = Path(__file__).resolve().parent.parent / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await init_db()
    async with async_session_factory() as session:
        await seed_if_empty(session)
    yield


app = FastAPI(
    title="CodeCAP Portfolio API",
    version="0.1.0",
    description="FastAPI + SQLModel CMS & portfolio backend for Satyam Pandey.",
    lifespan=lifespan,
)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(public.router)
app.include_router(admin.router)
app.include_router(agent.router)
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")
