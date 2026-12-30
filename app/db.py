from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker, create_async_engine
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

from .config import settings

_COLUMN_MIGRATIONS: list[tuple[str, str, str]] = [
    ("profile", "avatar_url", "TEXT"),
    ("profile", "location", "TEXT"),
    ("profile", "portrait_badge", "TEXT"),
    ("profile", "daily_mood", "TEXT"),
    ("profile", "about_bio", "TEXT"),
    ("profile", "highlights_json", "TEXT DEFAULT '[]'"),
    ("profile", "hero_headline", "TEXT"),
    ("profile", "footer_tagline", "TEXT"),
    ("profile", "footer_availability", "TEXT"),
    ("projects", "featured_on_home", "BOOLEAN DEFAULT FALSE"),
    ("projects", "description", "TEXT"),
    ("projects", "eyebrow", "TEXT"),
    ("projects", "category", "TEXT"),
    ("projects", "card_shape", "TEXT"),
    ("timeline", "short_label", "TEXT"),
    ("timeline", "show_on_home", "BOOLEAN DEFAULT TRUE"),
    ("posts", "cover_image", "TEXT"),
    ("posts", "accent_color", "TEXT"),
    ("posts", "read_time_override", "TEXT"),
    ("posts", "category", "TEXT"),
    ("guestbook", "pinned", "BOOLEAN DEFAULT FALSE"),
]


def create_engine_from_url(url: str) -> AsyncEngine:
    is_sqlite = url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    return create_async_engine(
        url,
        echo=False,
        future=True,
        connect_args=connect_args,
        pool_pre_ping=not is_sqlite,
        pool_recycle=300 if not is_sqlite else -1,
    )


engine = create_engine_from_url(settings.async_database_url)
async_session_factory = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    eng = target_engine or engine
    async with eng.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)
    for table, column, col_type in _COLUMN_MIGRATIONS:
        try:
            async with eng.begin() as col_conn:
                await col_conn.execute(
                    text(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
                )
        except Exception:
            # Column already exists
            pass


async def get_session() -> AsyncIterator[AsyncSession]:
    async with async_session_factory() as session:
        yield session
