import asyncio
import json
import uuid
from pathlib import Path

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from ..auth import require_admin
from ..config import settings
from ..db import get_session
from ..models import (
    ContentBundleOut,
    GuestbookOut,
    GuestbookRecord,
    GuestbookUpdate,
    PostCommentRecord,
    PostPayload,
    PostRecord,
    ProfilePayload,
    ProfileRecord,
    ProjectPayload,
    ProjectRecord,
    TimelinePayload,
    TimelineRecord,
)
from .public import (
    _guestbook_to_out,
    _post_to_out,
    _profile_to_out,
    _project_to_out,
    _timeline_to_out,
)

router = APIRouter(
    prefix="/api/v1/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)

UPLOADS_DIR = Path(__file__).resolve().parent.parent.parent / "uploads"
ALLOWED_IMAGE_TYPES: dict[str, str] = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024


@router.get("/snapshot")
async def get_admin_snapshot(
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    maker = async_sessionmaker(
        AsyncEngine(session.get_bind()), class_=AsyncSession, expire_on_commit=False
    )

    async def _fetch_profile():
        async with maker() as s:
            return (await s.exec(select(ProfileRecord).where(ProfileRecord.id == 1))).first()

    async def _fetch_projects():
        async with maker() as s:
            return (await s.exec(select(ProjectRecord).order_by(ProjectRecord.sort_order))).all()

    async def _fetch_timeline():
        async with maker() as s:
            return (await s.exec(select(TimelineRecord).order_by(TimelineRecord.sort_order))).all()

    async def _fetch_posts():
        async with maker() as s:
            return (await s.exec(select(PostRecord).order_by(PostRecord.published_at.desc()))).all()

    async def _fetch_guestbook():
        async with maker() as s:
            return (
                await s.exec(
                    select(GuestbookRecord).order_by(
                        GuestbookRecord.pinned.desc(), GuestbookRecord.id.desc()
                    )
                )
            ).all()

    profile_rec, projects_recs, timeline_recs, posts_recs, guestbook_recs = await asyncio.gather(
        _fetch_profile(),
        _fetch_projects(),
        _fetch_timeline(),
        _fetch_posts(),
        _fetch_guestbook(),
    )
    if not profile_rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not initialized.",
        )

    return {
        "content": ContentBundleOut(
            profile=_profile_to_out(profile_rec),
            projects=[_project_to_out(p) for p in projects_recs],
            timeline=[_timeline_to_out(t) for t in timeline_recs],
        ),
        "posts": [_post_to_out(p) for p in posts_recs],
        "guestbook": [_guestbook_to_out(g) for g in guestbook_recs],
    }


@router.post("/upload")
async def upload_image(
    request: Request,
    file: UploadFile = File(...),
) -> dict[str, str]:
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PNG, JPG, WEBP, or GIF images are allowed.",
        )
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="Image must be 5 MB or smaller.",
        )
    ext = ALLOWED_IMAGE_TYPES[content_type]
    filename = f"{uuid.uuid4().hex}{ext}"

    supa_url = settings.supabase_url.strip().rstrip("/")
    supa_key = settings.supabase_service_role_key.strip()
    bucket = settings.supabase_storage_bucket.strip() or "uploads"
    if supa_url and supa_key:
        upload_endpoint = f"{supa_url}/storage/v1/object/{bucket}/{filename}"
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                res = await client.post(
                    upload_endpoint,
                    content=data,
                    headers={
                        "Authorization": f"Bearer {supa_key}",
                        "apikey": supa_key,
                        "Content-Type": content_type,
                        "x-upsert": "true",
                    },
                )
                if res.status_code >= 400:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=f"Supabase Storage upload failed ({res.status_code}).",
                    )
        except httpx.HTTPError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Supabase Storage error: {exc}",
            ) from exc
        public_url = f"{supa_url}/storage/v1/object/public/{bucket}/{filename}"
        return {"url": public_url, "filename": filename}

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    (UPLOADS_DIR / filename).write_bytes(data)
    base_url = str(request.base_url).rstrip("/")
    return {"url": f"{base_url}/uploads/{filename}", "filename": filename}


@router.put("/profile", response_model=ProfilePayload)
async def upsert_profile(
    body: ProfilePayload,
    session: AsyncSession = Depends(get_session),
) -> ProfilePayload:
    rec = (
        await session.exec(select(ProfileRecord).where(ProfileRecord.id == 1))
    ).first()
    if not rec:
        rec = ProfileRecord(
            id=1,
            name=body.name,
            role_line=body.roleLine,
            one_liner=body.oneLiner,
            availability=body.availability,
            grad_year=body.gradYear,
            current_focus=body.currentFocus,
            email=body.email,
            github_url=body.githubUrl,
            linkedin_url=body.linkedinUrl,
            twitter_url=body.twitterUrl,
            instagram_url=body.instagramUrl,
            resume_url=body.resumeUrl,
            avatar_url=body.avatarUrl,
            location=body.location,
            portrait_badge=body.portraitBadge,
            daily_mood=body.dailyMood,
            about_bio=body.aboutBio,
            highlights_json=json.dumps(body.highlights),
            hero_headline=body.heroHeadline,
            footer_tagline=body.footerTagline,
            footer_availability=body.footerAvailability,
        )
        session.add(rec)
    else:
        rec.name = body.name
        rec.role_line = body.roleLine
        rec.one_liner = body.oneLiner
        rec.availability = body.availability
        rec.grad_year = body.gradYear
        rec.current_focus = body.currentFocus
        rec.email = body.email
        rec.github_url = body.githubUrl
        rec.linkedin_url = body.linkedinUrl
        rec.twitter_url = body.twitterUrl
        rec.instagram_url = body.instagramUrl
        rec.resume_url = body.resumeUrl
        rec.avatar_url = body.avatarUrl
        rec.location = body.location
        rec.portrait_badge = body.portraitBadge
        rec.daily_mood = body.dailyMood
        rec.about_bio = body.aboutBio
        rec.highlights_json = json.dumps(body.highlights)
        rec.hero_headline = body.heroHeadline
        rec.footer_tagline = body.footerTagline
        rec.footer_availability = body.footerAvailability
    await session.commit()
    await session.refresh(rec)
    return _profile_to_out(rec)


@router.post("/projects", response_model=ProjectPayload, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectPayload,
    session: AsyncSession = Depends(get_session),
) -> ProjectPayload:
    existing = (
        await session.exec(select(ProjectRecord).where(ProjectRecord.slug == body.slug))
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Project slug '{body.slug}' already exists.",
        )
    rec = ProjectRecord(
        slug=body.slug,
        title=body.title,
        one_liner=body.oneLiner,
        description=body.description,
        role=body.role,
        period=body.period,
        status=body.status,
        stack_json=json.dumps(body.stack),
        problem=body.problem,
        decisions_json=json.dumps([d.model_dump() for d in body.decisions]),
        hard_part=body.hardPart,
        outcome=body.outcome,
        live_url=body.links.live,
        repo_url=body.links.repo,
        media_json=json.dumps([m.model_dump() for m in body.media]),
        layout=body.layout,
        ask_prompts_json=json.dumps(body.askPrompts),
        featured_on_home=body.featuredOnHome,
        sort_order=body.sortOrder,
        eyebrow=body.eyebrow,
        category=body.category,
        card_shape=body.cardShape,
    )
    session.add(rec)
    await session.commit()
    await session.refresh(rec)
    return _project_to_out(rec)


@router.put("/projects/{slug}", response_model=ProjectPayload)
async def update_project(
    slug: str,
    body: ProjectPayload,
    session: AsyncSession = Depends(get_session),
) -> ProjectPayload:
    rec = (
        await session.exec(select(ProjectRecord).where(ProjectRecord.slug == slug))
    ).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    rec.title = body.title
    rec.one_liner = body.oneLiner
    rec.description = body.description
    rec.role = body.role
    rec.period = body.period
    rec.status = body.status
    rec.stack_json = json.dumps(body.stack)
    rec.problem = body.problem
    rec.decisions_json = json.dumps([d.model_dump() for d in body.decisions])
    rec.hard_part = body.hardPart
    rec.outcome = body.outcome
    rec.live_url = body.links.live
    rec.repo_url = body.links.repo
    rec.media_json = json.dumps([m.model_dump() for m in body.media])
    rec.layout = body.layout
    rec.ask_prompts_json = json.dumps(body.askPrompts)
    rec.featured_on_home = body.featuredOnHome
    rec.sort_order = body.sortOrder
    rec.eyebrow = body.eyebrow
    rec.category = body.category
    rec.card_shape = body.cardShape
    await session.commit()
    await session.refresh(rec)
    return _project_to_out(rec)


@router.delete("/projects/{slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    slug: str,
    session: AsyncSession = Depends(get_session),
) -> None:
    rec = (
        await session.exec(select(ProjectRecord).where(ProjectRecord.slug == slug))
    ).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    await session.delete(rec)
    await session.commit()


@router.delete(
    "/posts/{slug}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def admin_delete_post_comment(
    slug: str,
    comment_id: int,
    session: AsyncSession = Depends(get_session),
) -> None:
    rec = (
        await session.exec(
            select(PostCommentRecord).where(
                PostCommentRecord.id == comment_id,
                PostCommentRecord.slug == slug,
            )
        )
    ).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found.")
    await session.delete(rec)
    await session.commit()


@router.post("/timeline", response_model=TimelinePayload, status_code=status.HTTP_201_CREATED)
async def create_timeline_entry(
    body: TimelinePayload,
    session: AsyncSession = Depends(get_session),
) -> TimelinePayload:
    existing = (
        await session.exec(select(TimelineRecord).where(TimelineRecord.slug_id == body.id))
    ).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Timeline id '{body.id}' already exists.",
        )
    rec = TimelineRecord(
        slug_id=body.id,
        title=body.title,
        period=body.period,
        what_changed=body.whatChanged,
        artifact_url=body.artifactUrl,
        artifact_label=body.artifactLabel,
        sort_order=body.sortOrder,
        short_label=body.shortLabel,
        show_on_home=body.showOnHome,
    )
    session.add(rec)
    await session.commit()
    await session.refresh(rec)
    return _timeline_to_out(rec)


@router.put("/timeline/{entry_id}", response_model=TimelinePayload)
async def update_timeline_entry(
    entry_id: str,
    body: TimelinePayload,
    session: AsyncSession = Depends(get_session),
) -> TimelinePayload:
    rec = (
        await session.exec(select(TimelineRecord).where(TimelineRecord.slug_id == entry_id))
    ).first()
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Timeline entry not found."
        )
    rec.title = body.title
    rec.period = body.period
    rec.what_changed = body.whatChanged
    rec.artifact_url = body.artifactUrl
    rec.artifact_label = body.artifactLabel
    rec.sort_order = body.sortOrder
    rec.short_label = body.shortLabel
    rec.show_on_home = body.showOnHome
    await session.commit()
    await session.refresh(rec)
    return _timeline_to_out(rec)


@router.delete("/timeline/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_timeline_entry(
    entry_id: str,
    session: AsyncSession = Depends(get_session),
) -> None:
    rec = (
        await session.exec(select(TimelineRecord).where(TimelineRecord.slug_id == entry_id))
    ).first()
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Timeline entry not found."
        )
    await session.delete(rec)
    await session.commit()


@router.delete(
    "/posts/{slug}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def admin_delete_post_comment(
    slug: str,
    comment_id: int,
    session: AsyncSession = Depends(get_session),
) -> None:
    rec = (
        await session.exec(
            select(PostCommentRecord).where(
                PostCommentRecord.id == comment_id,
                PostCommentRecord.slug == slug,
            )
        )
    ).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found.")
    await session.delete(rec)
    await session.commit()


@router.get("/posts", response_model=list[PostPayload])
async def list_all_posts(
    session: AsyncSession = Depends(get_session),
) -> list[PostPayload]:
    recs = (await session.exec(select(PostRecord).order_by(PostRecord.published_at.desc()))).all()
    return [_post_to_out(p) for p in recs]


@router.post("/posts", response_model=PostPayload, status_code=status.HTTP_201_CREATED)
async def create_post(
    body: PostPayload,
    session: AsyncSession = Depends(get_session),
) -> PostPayload:
    existing = (await session.exec(select(PostRecord).where(PostRecord.slug == body.slug))).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Post slug '{body.slug}' already exists.",
        )
    rec = PostRecord(
        slug=body.slug,
        title=body.title,
        summary=body.summary,
        published_at=body.publishedAt,
        tags_json=json.dumps(body.tags),
        body_markdown=body.bodyMarkdown,
        published=body.published,
        cover_image=body.coverImage,
        accent_color=body.accentColor,
        read_time_override=body.readTimeOverride,
        category=body.category,
    )
    session.add(rec)
    await session.commit()
    await session.refresh(rec)
    return _post_to_out(rec)


@router.put("/posts/{slug}", response_model=PostPayload)
async def update_post(
    slug: str,
    body: PostPayload,
    session: AsyncSession = Depends(get_session),
) -> PostPayload:
    rec = (await session.exec(select(PostRecord).where(PostRecord.slug == slug))).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    rec.title = body.title
    rec.summary = body.summary
    rec.published_at = body.publishedAt
    rec.tags_json = json.dumps(body.tags)
    rec.body_markdown = body.bodyMarkdown
    rec.published = body.published
    rec.cover_image = body.coverImage
    rec.accent_color = body.accentColor
    rec.read_time_override = body.readTimeOverride
    rec.category = body.category
    await session.commit()
    await session.refresh(rec)
    return _post_to_out(rec)


@router.delete("/posts/{slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_post(
    slug: str,
    session: AsyncSession = Depends(get_session),
) -> None:
    rec = (await session.exec(select(PostRecord).where(PostRecord.slug == slug))).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    await session.delete(rec)
    await session.commit()


@router.delete(
    "/posts/{slug}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def admin_delete_post_comment(
    slug: str,
    comment_id: int,
    session: AsyncSession = Depends(get_session),
) -> None:
    rec = (
        await session.exec(
            select(PostCommentRecord).where(
                PostCommentRecord.id == comment_id,
                PostCommentRecord.slug == slug,
            )
        )
    ).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found.")
    await session.delete(rec)
    await session.commit()


@router.get("/guestbook", response_model=list[GuestbookOut])
async def list_all_guestbook(
    session: AsyncSession = Depends(get_session),
) -> list[GuestbookOut]:
    recs = (
        await session.exec(
            select(GuestbookRecord).order_by(GuestbookRecord.pinned.desc(), GuestbookRecord.id.desc())
        )
    ).all()
    return [_guestbook_to_out(g) for g in recs]


@router.put("/guestbook/{entry_id}", response_model=GuestbookOut)
async def update_guestbook_entry(
    entry_id: int,
    body: GuestbookUpdate,
    session: AsyncSession = Depends(get_session),
) -> GuestbookOut:
    rec = (
        await session.exec(select(GuestbookRecord).where(GuestbookRecord.id == entry_id))
    ).first()
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Guestbook entry not found."
        )
    rec.author = body.author.strip()
    rec.role_or_org = body.roleOrOrg.strip() if body.roleOrOrg else None
    rec.message = body.message.strip()
    rec.approved = body.approved
    rec.pinned = body.pinned
    await session.commit()
    await session.refresh(rec)
    return _guestbook_to_out(rec)


@router.patch("/guestbook/{entry_id}/pin", response_model=GuestbookOut)
async def pin_guestbook_entry(
    entry_id: int,
    pinned: bool = True,
    session: AsyncSession = Depends(get_session),
) -> GuestbookOut:
    rec = (
        await session.exec(select(GuestbookRecord).where(GuestbookRecord.id == entry_id))
    ).first()
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Guestbook entry not found."
        )
    rec.pinned = pinned
    await session.commit()
    await session.refresh(rec)
    return _guestbook_to_out(rec)


@router.patch("/guestbook/{entry_id}/approve", response_model=GuestbookOut)
async def approve_guestbook_entry(
    entry_id: int,
    approved: bool = True,
    session: AsyncSession = Depends(get_session),
) -> GuestbookOut:
    rec = (
        await session.exec(select(GuestbookRecord).where(GuestbookRecord.id == entry_id))
    ).first()
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Guestbook entry not found."
        )
    rec.approved = approved
    await session.commit()
    await session.refresh(rec)
    return _guestbook_to_out(rec)


@router.delete("/guestbook/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_guestbook_entry(
    entry_id: int,
    session: AsyncSession = Depends(get_session),
) -> None:
    rec = (
        await session.exec(select(GuestbookRecord).where(GuestbookRecord.id == entry_id))
    ).first()
    if not rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Guestbook entry not found."
        )
    await session.delete(rec)
    await session.commit()


@router.delete(
    "/posts/{slug}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def admin_delete_post_comment(
    slug: str,
    comment_id: int,
    session: AsyncSession = Depends(get_session),
) -> None:
    rec = (
        await session.exec(
            select(PostCommentRecord).where(
                PostCommentRecord.id == comment_id,
                PostCommentRecord.slug == slug,
            )
        )
    ).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Comment not found.")
    await session.delete(rec)
    await session.commit()
