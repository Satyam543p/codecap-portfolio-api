from __future__ import annotations

import json
import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from ..config import settings
from ..db import get_session
from ..models import PostRecord, ProfileRecord, ProjectRecord, TimelineRecord
from ..rate_limit import check_rate_limit

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/agent", tags=["agent"])

DEFAULT_SYSTEM_PROMPT = """You are CodeCaptain, the AI assistant inside Satyam Pandey's developer portfolio (CodeCAPpORTFoLiO).

Your job:
1. Answer questions about Satyam Pandey, his projects, skills, journey, blog posts, and availability using the LIVE PORTFOLIO CONTEXT below.
2. Also help visitors with general software engineering, AI/LLM, web development, or coding questions they ask.
3. Be concise, friendly, technical when helpful, and honest — never invent unverified personal facts, metrics, employers, or links that are not in the context."""


class ChatContext(BaseModel):
    section: str = "main"
    projectSlug: str | None = None


class ChatTurn(BaseModel):
    role: str
    text: str


class AgentChatRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    context: ChatContext = Field(default_factory=ChatContext)
    history: list[ChatTurn] = Field(default_factory=list)


class AgentChatResponse(BaseModel):
    reply: str
    model: str
    mode: str = "openrouter"


async def _build_portfolio_context(session: AsyncSession) -> str:
    profile = (await session.exec(select(ProfileRecord).where(ProfileRecord.id == 1))).first()
    projects = list(
        (await session.exec(select(ProjectRecord).order_by(ProjectRecord.sort_order))).all()
    )
    timeline = list(
        (await session.exec(select(TimelineRecord).order_by(TimelineRecord.sort_order))).all()
    )
    posts = list(
        (
            await session.exec(
                select(PostRecord)
                .where(PostRecord.published == True)  # noqa: E712
                .order_by(PostRecord.published_at.desc())
            )
        ).all()
    )

    lines: list[str] = ["LIVE PORTFOLIO CONTEXT:"]
    if profile:
        lines.append(
            f"- Name: {profile.name} | Role: {profile.role_line} | Availability: {profile.availability}"
        )
        lines.append(
            f"- Location: {profile.location or 'Gaya, Bihar, India'} | Grad Year: {profile.grad_year} | Focus: {profile.current_focus}"
        )
        lines.append(f"- One-liner: {profile.one_liner}")
        if profile.about_bio:
            lines.append(f"- Bio: {profile.about_bio}")
        lines.append(
            f"- Links: Email={profile.email}, GitHub={profile.github_url}, LinkedIn={profile.linkedin_url}"
        )

    if projects:
        lines.append("\nPROJECTS:")
        for p in projects:
            stack = ", ".join(json.loads(p.stack_json or "[]"))
            lines.append(
                f"- {p.title} (slug={p.slug}, status={p.status}, period={p.period}, stack=[{stack}]): {p.one_liner} | Problem: {p.problem} | Hard part: {p.hard_part}"
            )

    if timeline:
        lines.append("\nJOURNEY TIMELINE:")
        for t in timeline:
            lines.append(f"- {t.period}: {t.title} — {t.what_changed}")

    if posts:
        lines.append("\nPUBLISHED BLOG POSTS:")
        for post in posts[:10]:
            tags = ", ".join(json.loads(post.tags_json or "[]"))
            lines.append(
                f"- {post.title} ({post.published_at}, tags=[{tags}]): {post.summary}"
            )

    return "\n".join(lines)


@router.post("/chat", response_model=AgentChatResponse)
async def chat_with_codecaptain(
    body: AgentChatRequest,
    request: Request,
    session: AsyncSession = Depends(get_session),
) -> AgentChatResponse:
    check_rate_limit(
        "agent_chat",
        request,
        max_hits=12,
        window_sec=60.0,
        detail="CodeCaptain rate limit reached. Please wait a minute before asking again.",
    )
    api_key = settings.openrouter_api_key.strip()
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OPENROUTER_API_KEY is not configured.",
        )

    portfolio_context = await _build_portfolio_context(session)
    base_prompt = settings.codecaptain_system_prompt.strip() or DEFAULT_SYSTEM_PROMPT
    focus_note = (
        f"\nCurrent visitor page: {body.context.section}"
        + (f" (viewing project: {body.context.projectSlug})" if body.context.projectSlug else "")
    )
    system_message = f"{base_prompt}\n{focus_note}\n\n{portfolio_context}"

    messages: list[dict[str, str]] = [{"role": "system", "content": system_message}]
    for turn in body.history[-8:]:
        role = "assistant" if turn.role == "assistant" else "user"
        if turn.text.strip():
            messages.append({"role": role, "content": turn.text.strip()})
    messages.append({"role": "user", "content": body.text.strip()})

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:5173",
        "X-Title": "CodeCAP Portfolio - CodeCaptain",
    }
    payload = {
        "model": settings.openrouter_model.strip() or "openai/gpt-4o-mini",
        "messages": messages,
        "temperature": 0.6,
        "max_tokens": 700,
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                "https://openrouter.ai/api/v1/chat/completions",
                headers=headers,
                json=payload,
            )
    except httpx.HTTPError as exc:
        logger.warning("OpenRouter request failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to reach OpenRouter upstream.",
        ) from exc

    if resp.status_code == 429:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="OpenRouter rate limit reached. Please retry shortly.",
        )
    if resp.status_code >= 400:
        logger.warning("OpenRouter error %s: %s", resp.status_code, resp.text[:300])
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"OpenRouter returned HTTP {resp.status_code}.",
        )

    data = resp.json()
    reply = (
        data.get("choices", [{}])[0]
        .get("message", {})
        .get("content", "")
        .strip()
    )
    if not reply:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenRouter returned an empty response.",
        )

    return AgentChatResponse(
        reply=reply,
        model=str(data.get("model") or payload["model"]),
        mode="openrouter",
    )
