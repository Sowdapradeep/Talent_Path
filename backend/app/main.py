"""C02 FastAPI application factory."""
from __future__ import annotations

import asyncio
import os

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from app.api.responses import JSONResponse
from sqlalchemy.orm import sessionmaker

from app.agents.runtime import AgentRuntime
from app.ai.llm import LLMProvider
from app.api import mcp, ws
from app.api.routes import (admin, agents, assessment, auth, catalog_requests, chat, checks, learning, manager, mentor, messages,
                            queries, testing, passport,
                            studio)
from app.config import settings
from app.core.code_runner import default_runner
from app.core.errors import DomainError
from app.api.ratelimit import RateLimiter
from app.db.session import SessionLocal, create_schema, engine

log = logging.getLogger("talentpath")

FIELD_LABELS = {"name": "Name", "password": "Password", "email": "Email", "city": "City", "department": "Department",
                "employee_id": "Employee ID", "subject": "Subject", "body": "Message", "title": "Title",
                "description": "Description", "location": "Location", "career_goal": "Career goal",
                "skill_cluster": "Skill cluster", "current_project": "Current project", "feedback": "Feedback",
                "wish": "Name", "note": "Note", "start_date": "Start date", "current_location": "Current location",
                "permanent_location": "Permanent location", "interests": "Interests", "screenshot": "Screenshot",
                "duration_weeks": "Weeks", "headcount": "Headcount", "daily_hours": "Hours per day",
                "year_of_study": "Year of study", "required_level": "Required level"}


def friendly_message(errors) -> str:
    """The first problem in words a user can act on, instead of a generic "validation failed"."""
    if not errors:
        return "Request validation failed"
    e = errors[0]
    field = next((str(x) for x in reversed(e.get("loc", ())) if isinstance(x, str) and x != "body"), "")
    label = FIELD_LABELS.get(field, field.replace("_", " ").capitalize() or "A field")
    msg, ctx = e.get("msg", ""), e.get("ctx") or {}
    kind = e.get("type", "")
    if kind == "value_error":  # one of our own rules: its message already says what to do
        msg = msg.removeprefix("Value error, ")
        return f"{label}{msg[4:]}" if msg.startswith("This ") and field else msg
    if kind == "string_too_short":
        return f"{label} is too short (at least {ctx.get('min_length')} characters)"
    if kind == "string_too_long":
        return f"{label} is too long (at most {ctx.get('max_length')} characters)"
    if kind == "too_long":
        return f"{label}: too many items (at most {ctx.get('max_length')})"
    if kind == "missing":
        return f"{label} is required"
    if kind in ("less_than_equal", "less_than"):
        return f"{label} must be {ctx.get('le', ctx.get('lt'))} or less"
    if kind in ("greater_than_equal", "greater_than"):
        return f"{label} must be at least {ctx.get('ge', ctx.get('gt'))}"
    if kind in ("int_parsing", "int_from_float", "float_parsing"):
        return f"{label} must be a whole number" if kind != "float_parsing" else f"{label} must be a number"
    return f"{label}: {msg}" if msg else "Request validation failed"


_DOC_PAGES = ("/docs", "/redoc")


def _security_headers(request: Request, response) -> None:
    """Every API response: no MIME sniffing, never shown in a frame, no referrer, and (over HTTPS) HTTPS only.
    JSON needs no scripts or styles, so the strict policy applies everywhere except the API docs pages."""
    h = response.headers
    h.setdefault("X-Content-Type-Options", "nosniff")
    h.setdefault("X-Frame-Options", "DENY")
    h.setdefault("Referrer-Policy", "no-referrer")
    if not request.url.path.startswith(_DOC_PAGES):
        h.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    if request.headers.get("x-forwarded-proto", request.url.scheme) == "https":
        h.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")


def db_gate_size(session_factory) -> int | None:
    """How many requests may use the database at once: the connection pool's size and overflow, less two kept for the
    agents' background work (TALENTPATH_DB_CONCURRENCY overrides). None (no gate) for a pool without a limit.
    Without the gate, a burst of requests took every worker thread while waiting for a connection, and the requests
    holding connections then waited for a thread: every request hung until the 30 s pool timeout (load test, 50 users)."""
    if os.getenv("TALENTPATH_DB_CONCURRENCY", "").isdigit():
        return max(1, int(os.environ["TALENTPATH_DB_CONCURRENCY"]))
    pool = getattr(getattr(session_factory, "kw", {}).get("bind"), "pool", None)
    size, overflow = getattr(pool, "size", None), getattr(pool, "_max_overflow", None)
    if not callable(size) or not isinstance(overflow, int) or overflow < 0:
        return None
    return max(1, size() + overflow - 2)


def create_app(session_factory: sessionmaker | None = None, llm: LLMProvider | None = None,
               runner_factory=None, seed_demo: bool | None = None, bus=None) -> FastAPI:
    """Build the FastAPI app: database, AI provider, code runner, agent runtime, routes, security headers, rate limiter
    and the database gate, seeding the demo data when asked.
    """
    if seed_demo is None:
        seed_demo = settings.seed_demo
    # The interactive API docs map every endpoint: on in development, off in production unless asked for.
    docs = settings.env != "production" or os.getenv("TALENTPATH_API_DOCS", "").lower() in ("1", "true", "yes")
    app = FastAPI(title="TalentPath API", version="1.0.0", default_response_class=JSONResponse,
                  description="Agentic AI-powered smart learning and skill recommendation platform (Team Inspira).",
                  docs_url="/docs" if docs else None, redoc_url="/redoc" if docs else None,
                  openapi_url="/openapi.json" if docs else None)
    if session_factory is None:
        create_schema(engine)
        session_factory = SessionLocal
    app.state.session_factory = session_factory
    app.state.runtime = AgentRuntime(session_factory, bus=bus, llm=llm)
    app.state.runner_factory = runner_factory or default_runner
    app.state.limiter = RateLimiter()

    with session_factory() as db:
        if seed_demo:
            from app.seed import seed
            seed(db)
        else:
            from app.core.catalog import load_catalog
            load_catalog(db)
        db.commit()  # catalog changes (for example a language becoming runnable) are kept even if RAG fails below
        from app.core import catalog_ai
        catalog_ai.refresh(db)  # why-texts and quiz questions of AI-created topics
        from app.core import curriculum
        curriculum.refresh(db)  # reviewed topics and lessons the Curriculum Agent wrote
        from app.core import roadmap as roadmaps
        roadmaps.order_all_practice(db)  # targeted practice saved hardest-first before the fix runs easiest-first
        db.commit()
        try:  # build the RAG embedding index now, so tutor requests only read it
            from app.core import rag
            rag.sync_index(db, rag.get_embedder())
            db.commit()
        except Exception as exc:  # embedding service down: retrieval falls back to keywords until it is back
            db.rollback()
            log.warning("RAG index not built at startup: %s", exc)

    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])

    gate_size = db_gate_size(session_factory)
    app.state.db_gate = asyncio.Semaphore(gate_size) if gate_size else None

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex[:12]
        gate = app.state.db_gate
        if gate is None or request.url.path == "/health":
            response = await call_next(request)
        else:
            async with gate:  # requests beyond the pool wait here, holding no thread and no connection
                response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        _security_headers(request, response)
        return response

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        return JSONResponse(status_code=exc.status, content={"error": exc.code, "message": exc.message,
                                                             "request_id": getattr(request.state, "request_id", None)})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"error": "invalid", "message": friendly_message(exc.errors()),
                                                      # a validator's own error (ctx) is an exception object
                                                      "details": jsonable_encoder(exc.errors(),
                                                                                  custom_encoder={Exception: str}),
                                                      "request_id": getattr(request.state, "request_id", None)})

    @app.get("/", include_in_schema=False)
    def root():
        """The API has no page of its own: say what it is and where its health check is."""
        return {"name": "TalentPath API", "health": "/health"}

    @app.get("/health")
    def health():
        rt: AgentRuntime = app.state.runtime
        return {"status": "ok", "version": os.getenv("TALENTPATH_VERSION", "dev"), "env": settings.env, "llm": rt.llm.name, "event_bus": type(rt.bus).__name__,
                "code_runner": settings.code_runner, "agents": list(rt.agents)}

    for r in (auth.router, passport.router, admin.router, queries.router, testing.router, messages.router, chat.router, catalog_requests.router, learning.router, studio.router, checks.router, assessment.router, mentor.router, manager.router,
              agents.router, mcp.router, ws.router):
        app.include_router(r)
    return app
