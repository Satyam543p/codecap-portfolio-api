import json

from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from .models import (
    GuestbookRecord,
    PostRecord,
    ProfileRecord,
    ProjectRecord,
    TimelineRecord,
)


async def seed_if_empty(session: AsyncSession) -> None:
    """Idempotently seed Satyam's verified baseline data if tables are empty."""
    has_profile = (
        await session.exec(select(ProfileRecord).where(ProfileRecord.id == 1))
    ).first()
    if not has_profile:
        session.add(
            ProfileRecord(
                id=1,
                name="Satyam Pandey",
                role_line="FULL-STACK MERN & APPLIED AI · B.Tech CSE, GCE Gaya (BEU Patna)",
                one_liner=(
                    "CSE student crafting full-stack MERN apps and deterministic AI / "
                    "agentic workflows with LangChain, LangGraph & FastAPI."
                ),
                availability="LIVE / OPEN FOR WORK",
                grad_year="2028",
                current_focus="GateConsole, Langchain-Lab & Applied AI Agents",
                email="satyampandey8686@gmail.com",
                github_url="https://github.com/Satyam543p",
                linkedin_url="https://www.linkedin.com/in/satyam-pandey-037b00341",
                twitter_url="https://x.com/",
                instagram_url="https://instagram.com/",
                resume_url="/contact",
                location="Gaya, Bihar · India",
                about_bio=(
                    "CSE undergraduate at GCE Gaya (BEU Patna) building full-stack MERN "
                    "applications and deterministic AI workflows with LangGraph & FastAPI."
                ),
                highlights_json=json.dumps(["26 REPOS", "NPTEL GOLD 90%", "IIT ROPAR INTERN"]),
                hero_headline="Satyam Pandey",
                footer_tagline="Crafted with curiosity, caffeine & clean architecture.",
                footer_availability="OPEN FOR 2026/2028 ROLES",
            )
        )

    has_project = (await session.exec(select(ProjectRecord))).first()
    if not has_project:
        seed_projects = [
            ProjectRecord(
                slug="gateconsole",
                title="GateConsole",
                one_liner="Exam-strategy, practice-drill & mock-test platform for GATE CSE.",
                role="Creator & Lead Engineer",
                period="2025–2026",
                status="live",
                stack_json=json.dumps(["React", "TypeScript", "Tailwind CSS"]),
                problem="Focused GATE CSE revision needs timed drills and strategy feedback.",
                decisions_json=json.dumps(
                    [
                        {
                            "choice": "Keyboard-first drill runner",
                            "rejected": "Heavy multi-page LMS",
                            "why": "Keeps revision fast with zero friction.",
                        }
                    ]
                ),
                hard_part="Designing clean timed-drill state without UI jitter.",
                live_url="https://gateconsole.vercel.app",
                repo_url="https://github.com/Satyam543p",
                media_json=json.dumps([]),
                layout="spread",
                ask_prompts_json=json.dumps(["What did you build in GateConsole?"]),
                featured_on_home=True,
                eyebrow="01 // LIVE APP",
                sort_order=1,
            ),
            ProjectRecord(
                slug="langchain-lab",
                title="Langchain-Lab",
                one_liner="Agentic workflows, stateful graphs, RAG, OpenRouter & Ollama.",
                role="AI Systems Builder",
                period="2025–2026",
                status="live",
                stack_json=json.dumps(["Python", "LangGraph", "LangChain", "FastAPI"]),
                problem="Exploring deterministic tool-calling and stateful agent graphs.",
                decisions_json=json.dumps(
                    [
                        {
                            "choice": "Typed LangGraph state transitions",
                            "rejected": "Unbounded prompt loops",
                            "why": "Prevents runaway tool calls and keeps traces inspectable.",
                        }
                    ]
                ),
                hard_part="Keeping multi-step tool traces deterministic across providers.",
                repo_url="https://github.com/Satyam543p",
                media_json=json.dumps([]),
                layout="diagram",
                ask_prompts_json=json.dumps(["How does Langchain-Lab structure agents?"]),
                featured_on_home=True,
                eyebrow="02 // AI LAB",
                sort_order=2,
            ),
            ProjectRecord(
                slug="codeforgate",
                title="CodeForGate",
                one_liner="C programming & GATE CSE reference notes hub.",
                role="Author & Maintainer",
                period="2024–2025",
                status="live",
                stack_json=json.dumps(["C", "Algorithms", "Markdown"]),
                problem="Organizing C pointers, memory layouts, and DSA notes cleanly.",
                decisions_json=json.dumps(
                    [
                        {
                            "choice": "Memory-indexed topic ledger",
                            "rejected": "Unstructured PDF dumps",
                            "why": "Makes pointer and stack concepts scannable.",
                        }
                    ]
                ),
                hard_part="Distilling pointer arithmetic and recursion into concise drills.",
                repo_url="https://github.com/Satyam543p",
                media_json=json.dumps([]),
                layout="ledger",
                ask_prompts_json=json.dumps(["What is inside CodeForGate?"]),
                sort_order=3,
            ),
            ProjectRecord(
                slug="vi-sakha",
                title="Vi Sakha (IIT Ropar)",
                one_liner="Open-source chat search & automated summarization UI contribution.",
                role="MERN Intern",
                period="2025–2026",
                status="live",
                stack_json=json.dumps(["MongoDB", "Express", "React", "Node.js"]),
                problem="Searching long threaded conversations and summarizing key context.",
                decisions_json=json.dumps(
                    [
                        {
                            "choice": "Incremental client search + summary drawer",
                            "rejected": "Blocking full-thread reloads",
                            "why": "Keeps conversation navigation responsive.",
                        }
                    ]
                ),
                hard_part="Integrating search & summarization cleanly into an existing codebase.",
                repo_url="https://github.com/Satyam543p",
                media_json=json.dumps([]),
                layout="diagram",
                ask_prompts_json=json.dumps(["What was hardest in Vi Sakha?"]),
                featured_on_home=True,
                eyebrow="03 // IIT ROPAR",
                sort_order=4,
            ),
            ProjectRecord(
                slug="megablog",
                title="MegaBlog Platform",
                one_liner="Full-stack React + Redux Toolkit + Appwrite blogging platform.",
                role="Full-Stack Developer",
                period="2025",
                status="live",
                stack_json=json.dumps(["React", "Redux Toolkit", "Appwrite", "Tailwind CSS"]),
                problem="Building authenticated rich-text publishing with clean state.",
                decisions_json=json.dumps(
                    [
                        {
                            "choice": "Redux Toolkit + Appwrite BaaS",
                            "rejected": "Ad-hoc prop drilling",
                            "why": "Predictable auth and post CRUD state.",
                        }
                    ]
                ),
                hard_part="Syncing rich-text editor state with Appwrite storage.",
                repo_url="https://github.com/Satyam543p",
                media_json=json.dumps([]),
                layout="spread",
                ask_prompts_json=json.dumps(["How does MegaBlog handle auth and posts?"]),
                sort_order=5,
            ),
        ]
        session.add_all(seed_projects)

    has_timeline = (await session.exec(select(TimelineRecord))).first()
    if not has_timeline:
        seed_timeline = [
            TimelineRecord(
                slug_id="ai-agents-fullstack",
                title="AI Agents & Full-Stack Systems",
                period="2026",
                what_changed=(
                    "Shifted to deterministic tool-calling agent architectures, typed event "
                    "streams, and strict client/server boundaries."
                ),
                sort_order=1,
            ),
            TimelineRecord(
                slug_id="iit-ropar-internship",
                title="IIT Ropar MERN Internship",
                period="2025–2026",
                what_changed=(
                    "Contributed open-source chat search and automated summarization UI for "
                    "Vi Sakha in a production MERN codebase."
                ),
                sort_order=2,
            ),
            TimelineRecord(
                slug_id="web-dev-nptel-gold",
                title="Web Dev & NPTEL Gold (90%)",
                period="2025",
                what_changed=(
                    "Earned NPTEL Gold (90%) while shipping full-stack React, Appwrite, and "
                    "Tailwind applications with structured state."
                ),
                sort_order=3,
            ),
            TimelineRecord(
                slug_id="python-and-data",
                title="Python & Data",
                period="2024–2025",
                what_changed=(
                    "Built Python scripting, data parsing, and backend API foundations "
                    "alongside college coursework at GCE Gaya."
                ),
                sort_order=4,
            ),
            TimelineRecord(
                slug_id="c-foundations",
                title="C & Algorithms",
                period="2024",
                what_changed=(
                    "Started with C pointers, memory layouts, stacks, and core data "
                    "structures — forming the base of my engineering notes."
                ),
                sort_order=5,
            ),
        ]
        session.add_all(seed_timeline)

    existing_posts = {
        p.slug for p in (await session.exec(select(PostRecord))).all()
    }
    if "building-gateconsole" not in existing_posts:
        session.add(
            PostRecord(
                slug="building-gateconsole",
                title="Designing GateConsole for High-Speed Revision",
                summary="Why keyboard-first drills beat bloated LMS dashboards for GATE CSE prep.",
                published_at="2026-01-15",
                tags_json=json.dumps(["React", "TypeScript", "GATE CSE"]),
                body_markdown=(
                    "## Focus Without Friction\n\n"
                    "When preparing for GATE CSE, every extra click breaks flow. "
                    "GateConsole prioritizes fast keyboard-first drills and clean timer state."
                ),
                published=True,
                accent_color="yellow",
            )
        )
    if "visualizing-langgraph-flows" not in existing_posts:
        session.add(
            PostRecord(
                slug="visualizing-langgraph-flows",
                title="Visualizing Stateful AI Agent Flows with LangGraph",
                summary=(
                    "How typed state transitions and inspectable tool traces eliminate "
                    "runaway agent loops."
                ),
                published_at="2026-02-02",
                tags_json=json.dumps(["AI", "LangGraph", "TypeScript"]),
                body_markdown=(
                    "![LangGraph deterministic state flow diagram](/writing/langgraph-flow.svg)\n\n"
                    "## Why Graphs Beat Prompt Loops\n\n"
                    "Unbounded prompt loops fail silently. By modeling every agent step as a "
                    "typed node (`Input -> Router -> SSE Trace`), failures become visible and "
                    "retryable.\n\n"
                    "- **Deterministic routing:** Every tool call logs exact execution latency.\n"
                    "- **Clean fallback:** When a node fails validation, it routes back with "
                    "structured context."
                ),
                published=True,
                accent_color="cyan",
            )
        )

    has_guestbook = (await session.exec(select(GuestbookRecord))).first()
    if not has_guestbook:
        session.add(
            GuestbookRecord(
                author="Satyam Pandey",
                role_or_org="Creator // CodeCAP",
                message="[wave|bubble] feat(guestbook): backend online — drop a note or feedback below!",
                approved=True,
                pinned=True,
            )
        )

    await session.commit()
