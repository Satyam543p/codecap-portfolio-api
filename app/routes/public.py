import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, async_sessionmaker
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from ..db import get_session
from ..models import (
    ContentBundleOut,
    GuestbookCreate,
    GuestbookOut,
    GuestbookRecord,
    PostCommentCreate,
    PostCommentOut,
    PostCommentRecord,
    PostCommentUpdate,
    PostEngagementOut,
    PostLikeIn,
    PostLikeRecord,
    PostPayload,
    PostRecord,
    ProfilePayload,
    ProfileRecord,
    ProjectDecision,
    ProjectLinks,
    ProjectMedia,
    ProjectPayload,
    ProjectRecord,
    TimelinePayload,
    TimelineRecord,
)
from ..rate_limit import check_rate_limit

router = APIRouter(prefix="/api/v1", tags=["public"])


def _profile_to_out(rec: ProfileRecord) -> ProfilePayload:
    return ProfilePayload(
        name=rec.name,
        roleLine=rec.role_line,
        oneLiner=rec.one_liner,
        availability=rec.availability,
        gradYear=rec.grad_year,
        currentFocus=rec.current_focus,
        email=rec.email,
        githubUrl=rec.github_url,
        linkedinUrl=rec.linkedin_url,
        twitterUrl=rec.twitter_url,
        instagramUrl=rec.instagram_url,
        resumeUrl=rec.resume_url,
        avatarUrl=rec.avatar_url,
        location=rec.location,
        portraitBadge=rec.portrait_badge,
        dailyMood=rec.daily_mood,
        aboutBio=rec.about_bio,
        highlights=json.loads(rec.highlights_json or "[]"),
        heroHeadline=rec.hero_headline,
        footerTagline=rec.footer_tagline,
        footerAvailability=rec.footer_availability,
    )


def _project_to_out(rec: ProjectRecord) -> ProjectPayload:
    return ProjectPayload(
        slug=rec.slug,
        title=rec.title,
        oneLiner=rec.one_liner,
        description=rec.description,
        role=rec.role,
        period=rec.period,
        status=rec.status,  # type: ignore[arg-type]
        stack=json.loads(rec.stack_json),
        problem=rec.problem,
        decisions=[ProjectDecision(**d) for d in json.loads(rec.decisions_json)],
        hardPart=rec.hard_part,
        outcome=rec.outcome,
        links=ProjectLinks(live=rec.live_url, repo=rec.repo_url),
        media=[ProjectMedia(**m) for m in json.loads(rec.media_json)],
        layout=rec.layout,  # type: ignore[arg-type]
        askPrompts=json.loads(rec.ask_prompts_json),
        featuredOnHome=bool(rec.featured_on_home),
        sortOrder=rec.sort_order,
        eyebrow=rec.eyebrow,
        category=rec.category,  # type: ignore[arg-type]
        cardShape=rec.card_shape,  # type: ignore[arg-type]
    )


def _timeline_to_out(rec: TimelineRecord) -> TimelinePayload:
    return TimelinePayload(
        id=rec.slug_id,
        title=rec.title,
        period=rec.period,
        whatChanged=rec.what_changed,
        artifactUrl=rec.artifact_url,
        artifactLabel=rec.artifact_label,
        sortOrder=rec.sort_order,
        shortLabel=rec.short_label,
        showOnHome=True if rec.show_on_home is None else bool(rec.show_on_home),
    )


def _post_to_out(rec: PostRecord) -> PostPayload:
    return PostPayload(
        slug=rec.slug,
        title=rec.title,
        summary=rec.summary,
        publishedAt=rec.published_at,
        tags=json.loads(rec.tags_json),
        bodyMarkdown=rec.body_markdown,
        published=rec.published,
        coverImage=rec.cover_image,
        accentColor=rec.accent_color,  # type: ignore[arg-type]
        readTimeOverride=rec.read_time_override,
        category=rec.category,
    )


def _guestbook_to_out(rec: GuestbookRecord) -> GuestbookOut:
    return GuestbookOut(
        id=str(rec.id or 0),
        author=rec.author,
        roleOrOrg=rec.role_or_org,
        message=rec.message,
        createdAt=rec.created_at,
        approved=rec.approved,
        pinned=bool(rec.pinned),
    )


@router.get("/content", response_model=ContentBundleOut)
async def get_portfolio_content(
    session: AsyncSession = Depends(get_session),
) -> ContentBundleOut:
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

    profile_rec, projects_recs, timeline_recs = await asyncio.gather(
        _fetch_profile(), _fetch_projects(), _fetch_timeline()
    )
    if not profile_rec:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Profile not initialized.",
        )

    return ContentBundleOut(
        profile=_profile_to_out(profile_rec),
        projects=[_project_to_out(p) for p in projects_recs],
        timeline=[_timeline_to_out(t) for t in timeline_recs],
    )


@router.get("/posts", response_model=list[PostPayload])
async def list_published_posts(
    session: AsyncSession = Depends(get_session),
) -> list[PostPayload]:
    recs = (
        await session.exec(
            select(PostRecord)
            .where(PostRecord.published == True)  # noqa: E712
            .order_by(PostRecord.published_at.desc())
        )
    ).all()
    return [_post_to_out(p) for p in recs]


@router.get("/posts/engagements", response_model=dict[str, PostEngagementOut])
async def get_all_post_engagements(
    session: AsyncSession = Depends(get_session),
) -> dict[str, PostEngagementOut]:
    maker = async_sessionmaker(
        AsyncEngine(session.get_bind()), class_=AsyncSession, expire_on_commit=False
    )

    async def _fetch_likes():
        async with maker() as s:
            return (await s.exec(select(PostLikeRecord))).all()

    async def _fetch_comments():
        async with maker() as s:
            return (
                await s.exec(select(PostCommentRecord).order_by(PostCommentRecord.id.desc()))
            ).all()

    like_recs, comment_recs = await asyncio.gather(_fetch_likes(), _fetch_comments())

    out: dict[str, PostEngagementOut] = {}
    for lr in like_recs:
        out[lr.slug] = PostEngagementOut(likesCount=lr.likes_count, comments=[])
    for cr in comment_recs:
        entry = out.get(cr.slug)
        if not entry:
            entry = PostEngagementOut(likesCount=0, comments=[])
            out[cr.slug] = entry
        entry.comments.append(_comment_to_out(cr))
    return out


@router.get("/posts/{slug}", response_model=PostPayload)
async def get_published_post(
    slug: str,
    session: AsyncSession = Depends(get_session),
) -> PostPayload:
    rec = (
        await session.exec(
            select(PostRecord).where(
                PostRecord.slug == slug,
                PostRecord.published == True,  # noqa: E712
            )
        )
    ).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")
    return _post_to_out(rec)


@router.get("/guestbook", response_model=list[GuestbookOut])
async def list_approved_guestbook(
    session: AsyncSession = Depends(get_session),
) -> list[GuestbookOut]:
    recs = (
        await session.exec(
            select(GuestbookRecord)
            .where(GuestbookRecord.approved == True)  # noqa: E712
            .order_by(GuestbookRecord.pinned.desc(), GuestbookRecord.id.desc())
        )
    ).all()
    return [_guestbook_to_out(g) for g in recs]


@router.post(
    "/guestbook",
    response_model=GuestbookOut,
    status_code=status.HTTP_201_CREATED,
)
async def submit_guestbook_entry(
    body: GuestbookCreate,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> GuestbookOut:
    check_rate_limit(
        "guestbook",
        request,
        max_hits=5,
        window_sec=60.0,
        detail="Too many notes posted. Please wait a minute before posting again.",
    )
    rec = GuestbookRecord(
        author=body.author.strip(),
        role_or_org=body.roleOrOrg.strip() if body.roleOrOrg else None,
        message=body.message.strip(),
        approved=True,
    )
    session.add(rec)
    await session.commit()
    await session.refresh(rec)
    return _guestbook_to_out(rec)


def _comment_to_out(rec: PostCommentRecord) -> PostCommentOut:
    return PostCommentOut(
        id=str(rec.id or 0),
        author=rec.author,
        text=rec.text,
        createdAt=rec.created_at,
    )


@router.get("/posts/{slug}/engagement", response_model=PostEngagementOut)
async def get_post_engagement(
    slug: str,
    session: AsyncSession = Depends(get_session),
) -> PostEngagementOut:
    like_rec = (
        await session.exec(select(PostLikeRecord).where(PostLikeRecord.slug == slug))
    ).first()
    comment_recs = (
        await session.exec(
            select(PostCommentRecord)
            .where(PostCommentRecord.slug == slug)
            .order_by(PostCommentRecord.id.desc())
        )
    ).all()
    return PostEngagementOut(
        likesCount=like_rec.likes_count if like_rec else 0,
        comments=[_comment_to_out(c) for c in comment_recs],
    )


@router.post("/posts/{slug}/like")
async def toggle_post_like(
    slug: str,
    body: PostLikeIn,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> dict[str, int]:
    check_rate_limit(
        "post_like",
        request,
        max_hits=20,
        window_sec=60.0,
        detail="Too many like requests. Please slow down.",
    )
    res = await session.exec(
        text(
            "UPDATE post_likes "
            "SET likes_count = CASE "
            "WHEN likes_count + :delta < 0 THEN 0 "
            "ELSE likes_count + :delta END "
            "WHERE slug = :slug"
        ).bindparams(delta=body.delta, slug=slug)
    )
    if (res.rowcount or 0) == 0:
        like_rec = PostLikeRecord(slug=slug, likes_count=max(0, body.delta))
        session.add(like_rec)
    await session.commit()
    refreshed = (
        await session.exec(select(PostLikeRecord).where(PostLikeRecord.slug == slug))
    ).first()
    return {"likesCount": refreshed.likes_count if refreshed else 0}


@router.post(
    "/posts/{slug}/comments",
    response_model=PostCommentOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_post_comment(
    slug: str,
    body: PostCommentCreate,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> PostCommentOut:
    check_rate_limit(
        "guestbook",
        request,
        max_hits=5,
        window_sec=60.0,
        detail="Too many notes posted. Please wait a minute before posting again.",
    )
    rec = PostCommentRecord(
        slug=slug,
        author=body.author.strip(),
        text=body.text.strip(),
    )
    session.add(rec)
    await session.commit()
    await session.refresh(rec)
    return _comment_to_out(rec)


@router.patch("/posts/{slug}/comments/{comment_id}", response_model=PostCommentOut)
async def update_post_comment(
    slug: str,
    comment_id: int,
    body: PostCommentUpdate,
    session: AsyncSession = Depends(get_session),
) -> PostCommentOut:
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
    rec.text = body.text.strip()
    session.add(rec)
    await session.commit()
    await session.refresh(rec)
    return _comment_to_out(rec)


@router.delete(
    "/posts/{slug}/comments/{comment_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_own_post_comment(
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
