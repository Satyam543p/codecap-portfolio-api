from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlmodel import SQLModel
from sqlmodel.ext.asyncio.session import AsyncSession

from app.config import settings
from app.db import get_session
from app.main import app
from app.seed import seed_if_empty


@pytest.fixture
async def client(tmp_path: Path):
    db_path = tmp_path / "test.db"
    test_engine = create_async_engine(
        f"sqlite+aiosqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    async with test_engine.begin() as conn:
        await conn.run_sync(SQLModel.metadata.create_all)

    session_maker = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with session_maker() as session:
        await seed_if_empty(session)

    async def override_get_session():
        async with session_maker() as session:
            yield session

    app.dependency_overrides[get_session] = override_get_session
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
    await test_engine.dispose()


async def test_health_endpoints(client: AsyncClient) -> None:
    r1 = await client.get("/health")
    assert r1.status_code == 200
    assert r1.json() == {"status": "ok"}

    r2 = await client.get("/health/db")
    assert r2.status_code == 200
    assert r2.json() == {"status": "ok", "database": "reachable"}


async def test_public_content_and_posts(client: AsyncClient) -> None:
    res = await client.get("/api/v1/content")
    assert res.status_code == 200
    data = res.json()
    assert data["profile"]["name"] == "Satyam Pandey"
    assert len(data["projects"]) >= 5
    assert len(data["timeline"]) == 5

    posts = await client.get("/api/v1/posts")
    assert posts.status_code == 200
    assert len(posts.json()) >= 1


async def test_guestbook_moderation_flow(client: AsyncClient) -> None:
    # Public submission is auto-published immediately
    sub = await client.post(
        "/api/v1/guestbook",
        json={"author": "Alex", "roleOrOrg": "Engineer", "message": "Clean portfolio!"},
    )
    assert sub.status_code == 201
    created = sub.json()
    assert created["approved"] is True

    # Immediately visible publicly
    pub_after = await client.get("/api/v1/guestbook")
    assert any(e["author"] == "Alex" for e in pub_after.json())

    # Admin endpoints reject missing token
    unauth = await client.patch(f"/api/v1/admin/guestbook/{created['id']}/approve")
    assert unauth.status_code == 401

    # Admin can still hide or delete any entry
    headers = {"Authorization": f"Bearer {settings.admin_token}"}
    hide = await client.patch(
        f"/api/v1/admin/guestbook/{created['id']}/approve?approved=false",
        headers=headers,
    )
    assert hide.status_code == 200
    assert hide.json()["approved"] is False

    pub_hidden = await client.get("/api/v1/guestbook")
    assert all(e["author"] != "Alex" for e in pub_hidden.json())

    deleted = await client.delete(
        f"/api/v1/admin/guestbook/{created['id']}",
        headers=headers,
    )
    assert deleted.status_code == 204


async def test_admin_project_crud(client: AsyncClient) -> None:
    headers = {"Authorization": f"Bearer {settings.admin_token}"}
    new_proj = {
        "slug": "test-cms-app",
        "title": "Test CMS App",
        "oneLiner": "Managed via FastAPI CMS.",
        "role": "Author",
        "period": "2026",
        "status": "live",
        "stack": ["FastAPI", "React"],
        "problem": "Dynamic portfolio updates.",
        "decisions": [{"choice": "SQLModel", "rejected": "Raw JSON", "why": "Typed DB."}],
        "hardPart": "Zero-downtime seeding.",
        "links": {"repo": "https://github.com/Satyam543p"},
        "media": [],
        "layout": "spread",
        "askPrompts": ["Tell me about Test CMS App"],
        "sortOrder": 99,
    }
    created = await client.post("/api/v1/admin/projects", json=new_proj, headers=headers)
    assert created.status_code == 201
    assert created.json()["slug"] == "test-cms-app"

    deleted = await client.delete("/api/v1/admin/projects/test-cms-app", headers=headers)
    assert deleted.status_code == 204


async def test_post_engagement_flow(client: AsyncClient) -> None:
    slug = "building-gateconsole"

    initial = await client.get(f"/api/v1/posts/{slug}/engagement")
    assert initial.status_code == 200
    assert initial.json()["likesCount"] == 0
    assert initial.json()["comments"] == []

    liked = await client.post(f"/api/v1/posts/{slug}/like", json={"delta": 1})
    assert liked.status_code == 200
    assert liked.json()["likesCount"] == 1

    created = await client.post(
        f"/api/v1/posts/{slug}/comments",
        json={"author": "Friend", "text": "[bolt|dino] Great write-up!"},
    )
    assert created.status_code == 201
    comment_id = created.json()["id"]

    edited = await client.patch(
        f"/api/v1/posts/{slug}/comments/{comment_id}",
        json={"text": "[bolt|dino] Updated reply!"},
    )
    assert edited.status_code == 200
    assert edited.json()["text"] == "[bolt|dino] Updated reply!"

    fetched = await client.get(f"/api/v1/posts/{slug}/engagement")
    assert fetched.status_code == 200
    assert fetched.json()["likesCount"] == 1
    assert len(fetched.json()["comments"]) == 1
    assert fetched.json()["comments"][0]["author"] == "Friend"

    bulk = await client.get("/api/v1/posts/engagements")
    assert bulk.status_code == 200
    assert bulk.json()[slug]["likesCount"] == 1
    assert len(bulk.json()[slug]["comments"]) == 1

    # Public user can delete own session comment
    deleted_own = await client.delete(f"/api/v1/posts/{slug}/comments/{comment_id}")
    assert deleted_own.status_code == 204

    # Admin can delete any comment (requires Bearer token)
    created2 = await client.post(
        f"/api/v1/posts/{slug}/comments",
        json={"author": "Spammer", "text": "Remove me"},
    )
    cid2 = created2.json()["id"]
    unauth_del = await client.delete(f"/api/v1/admin/posts/{slug}/comments/{cid2}")
    assert unauth_del.status_code == 401
    admin_del = await client.delete(
        f"/api/v1/admin/posts/{slug}/comments/{cid2}",
        headers={"Authorization": f"Bearer {settings.admin_token}"},
    )
    assert admin_del.status_code == 204
