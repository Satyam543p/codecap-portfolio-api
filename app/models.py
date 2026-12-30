from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field
from sqlmodel import Field as SQLField
from sqlmodel import SQLModel


class ProjectDecision(BaseModel):
    choice: str = Field(min_length=1)
    rejected: str = Field(min_length=1)
    why: str = Field(min_length=1)


class ProjectMedia(BaseModel):
    src: str = Field(min_length=1)
    alt: str = Field(min_length=1)


class ProjectLinks(BaseModel):
    live: str | None = None
    repo: str | None = None


class ProfilePayload(BaseModel):
    name: str = Field(min_length=1)
    roleLine: str = Field(min_length=1)
    oneLiner: str = Field(min_length=1)
    availability: str = Field(min_length=1)
    gradYear: str = Field(min_length=1)
    currentFocus: str = Field(min_length=1)
    email: str = Field(min_length=1)
    githubUrl: str = Field(min_length=1)
    linkedinUrl: str = Field(min_length=1)
    twitterUrl: str | None = None
    instagramUrl: str | None = None
    resumeUrl: str = Field(min_length=1)
    avatarUrl: str | None = None
    portraitBadge: str | None = None
    dailyMood: str | None = None
    location: str | None = None
    aboutBio: str | None = None
    highlights: list[str] = Field(default_factory=list)
    heroHeadline: str | None = None
    footerTagline: str | None = None
    footerAvailability: str | None = None


class ProjectPayload(BaseModel):
    slug: str = Field(min_length=1)
    title: str = Field(min_length=1)
    oneLiner: str = Field(min_length=1)
    description: str | None = None
    role: str = Field(min_length=1)
    period: str = Field(min_length=1)
    status: Literal["live", "in-progress", "archived"] = "live"
    stack: list[str] = Field(min_length=1)
    problem: str = Field(min_length=1)
    decisions: list[ProjectDecision] = Field(min_length=1)
    hardPart: str = Field(min_length=1)
    outcome: str | None = None
    links: ProjectLinks = Field(default_factory=ProjectLinks)
    media: list[ProjectMedia] = Field(default_factory=list)
    layout: Literal["spread", "ledger", "diagram"] = "spread"
    askPrompts: list[str] = Field(min_length=1)
    featuredOnHome: bool = False
    sortOrder: int = 0
    eyebrow: str | None = None
    category: str | None = None
    cardShape: str | None = None


class TimelinePayload(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    period: str = Field(min_length=1)
    whatChanged: str = Field(min_length=1)
    artifactUrl: str | None = None
    artifactLabel: str | None = None
    sortOrder: int = 0
    shortLabel: str | None = None
    showOnHome: bool = True


class PostPayload(BaseModel):
    slug: str = Field(min_length=1)
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    publishedAt: str = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)
    bodyMarkdown: str = Field(min_length=1)
    published: bool = False
    coverImage: str | None = None
    accentColor: Literal["yellow", "cyan", "pink"] | None = None
    readTimeOverride: str | None = None
    category: str | None = None


class GuestbookCreate(BaseModel):
    author: str = Field(min_length=1, max_length=80)
    roleOrOrg: str | None = Field(default=None, max_length=100)
    message: str = Field(min_length=1, max_length=400)


class GuestbookUpdate(BaseModel):
    author: str = Field(min_length=1, max_length=80)
    roleOrOrg: str | None = Field(default=None, max_length=100)
    message: str = Field(min_length=1, max_length=400)
    approved: bool = True
    pinned: bool = False


class GuestbookOut(BaseModel):
    id: str
    author: str
    roleOrOrg: str | None = None
    message: str
    createdAt: str
    approved: bool
    pinned: bool = False


class PostCommentCreate(BaseModel):
    author: str = Field(min_length=1, max_length=80)
    text: str = Field(min_length=1, max_length=600)


class PostCommentUpdate(BaseModel):
    text: str = Field(min_length=1, max_length=600)


class PostCommentOut(BaseModel):
    id: str
    author: str
    text: str
    createdAt: str


class PostLikeIn(BaseModel):
    delta: Literal[1, -1] = 1


class PostEngagementOut(BaseModel):
    likesCount: int
    comments: list[PostCommentOut]


class ContentBundleOut(BaseModel):
    profile: ProfilePayload
    projects: list[ProjectPayload]
    timeline: list[TimelinePayload]


# =============================================================================
# SQLModel Database Tables
# =============================================================================


class ProfileRecord(SQLModel, table=True):
    __tablename__ = "profile"

    id: int = SQLField(default=1, primary_key=True)
    name: str
    role_line: str
    one_liner: str
    availability: str
    grad_year: str
    current_focus: str
    email: str
    github_url: str
    linkedin_url: str
    twitter_url: str | None = None
    instagram_url: str | None = None
    resume_url: str
    avatar_url: str | None = None
    portrait_badge: str | None = None
    daily_mood: str | None = None
    location: str | None = None
    about_bio: str | None = None
    highlights_json: str = "[]"
    hero_headline: str | None = None
    footer_tagline: str | None = None
    footer_availability: str | None = None


class ProjectRecord(SQLModel, table=True):
    __tablename__ = "projects"

    id: int | None = SQLField(default=None, primary_key=True)
    slug: str = SQLField(index=True, unique=True)
    title: str
    one_liner: str
    description: str | None = None
    role: str
    period: str
    status: str = "live"
    stack_json: str = "[]"
    problem: str
    decisions_json: str = "[]"
    hard_part: str
    outcome: str | None = None
    live_url: str | None = None
    repo_url: str | None = None
    media_json: str = "[]"
    layout: str = "spread"
    ask_prompts_json: str = "[]"
    featured_on_home: bool = False
    sort_order: int = 0
    eyebrow: str | None = None
    category: str | None = None
    card_shape: str | None = None


class TimelineRecord(SQLModel, table=True):
    __tablename__ = "timeline"

    id: int | None = SQLField(default=None, primary_key=True)
    slug_id: str = SQLField(index=True, unique=True)
    title: str
    period: str
    what_changed: str
    artifact_url: str | None = None
    artifact_label: str | None = None
    sort_order: int = 0
    short_label: str | None = None
    show_on_home: bool = True


class PostRecord(SQLModel, table=True):
    __tablename__ = "posts"

    id: int | None = SQLField(default=None, primary_key=True)
    slug: str = SQLField(index=True, unique=True)
    title: str
    summary: str
    published_at: str
    tags_json: str = "[]"
    body_markdown: str
    published: bool = False
    cover_image: str | None = None
    accent_color: str | None = None
    read_time_override: str | None = None
    category: str | None = None


class GuestbookRecord(SQLModel, table=True):
    __tablename__ = "guestbook"

    id: int | None = SQLField(default=None, primary_key=True)
    author: str
    role_or_org: str | None = None
    message: str
    created_at: str = SQLField(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )
    approved: bool = False
    pinned: bool = False


class PostLikeRecord(SQLModel, table=True):
    __tablename__ = "post_likes"

    slug: str = SQLField(primary_key=True)
    likes_count: int = 0


class PostCommentRecord(SQLModel, table=True):
    __tablename__ = "post_comments"

    id: int | None = SQLField(default=None, primary_key=True)
    slug: str = SQLField(index=True)
    author: str
    text: str
    created_at: str = SQLField(
        default_factory=lambda: datetime.now(UTC).isoformat()
    )
