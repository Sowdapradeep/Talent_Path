"""C02 FastAPI application factory."""
from __future__ import annotations

import os

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import sessionmaker

from app.agents.runtime import AgentRuntime
from app.ai.llm import LLMProvider
from app.api import mcp, ws
from app.api.routes import (admin, agents, assessment, auth, catalog_requests, checks, learning, manager, mentor, messages,
                            queries, testing,
                            studio)
from app.config import settings
from app.core.code_runner import default_runner
from app.core.errors import DomainError
from app.api.ratelimit import RateLimiter
from app.db.session import SessionLocal, create_schema, engine

log = logging.getLogger("talentpath")


def create_app(session_factory: sessionmaker | None = None, llm: LLMProvider | None = None,
               runner_factory=None, seed_demo: bool | None = None, bus=None) -> FastAPI:
    if seed_demo is None:
        seed_demo = settings.seed_demo
    app = FastAPI(title="TalentPath API", version="1.0.0",
                  description="Agentic AI-powered smart learning and skill recommendation platform (Team Inspira).")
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
        try:  # build the RAG embedding index now, so tutor requests only read it
            from app.core import rag
            rag.sync_index(db, rag.get_embedder())
            db.commit()
        except Exception as exc:  # embedding service down: retrieval falls back to keywords until it is back
            db.rollback()
            log.warning("RAG index not built at startup: %s", exc)

    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def request_id(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex[:12]
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(DomainError)
    async def domain_error(request: Request, exc: DomainError):
        return JSONResponse(status_code=exc.status, content={"error": exc.code, "message": exc.message,
                                                             "request_id": getattr(request.state, "request_id", None)})

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"error": "invalid", "message": "Request validation failed",
                                                      # a validator's own error (ctx) is an exception object
                                                      "details": jsonable_encoder(exc.errors(),
                                                                                  custom_encoder={Exception: str}),
                                                      "request_id": getattr(request.state, "request_id", None)})

    @app.get("/health")
    def health():
        rt: AgentRuntime = app.state.runtime
        return {"status": "ok", "version": os.getenv("TALENTPATH_VERSION", "dev"), "env": settings.env, "llm": rt.llm.name, "event_bus": type(rt.bus).__name__,
                "code_runner": settings.code_runner, "agents": list(rt.agents)}

    for r in (auth.router, admin.router, queries.router, testing.router, messages.router, catalog_requests.router, learning.router, studio.router, checks.router, assessment.router, mentor.router, manager.router,
              agents.router, mcp.router, ws.router):
        app.include_router(r)
    return app
