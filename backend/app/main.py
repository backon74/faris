"""Faris API (design contract, Section 5). Base path /api/v1."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import anthropic
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, chat, health, me, ratings, speech
from app.config import Config, get_config
from app.pipeline.answer import Pipeline
from app.pipeline.generator import AnswerGenerator
from app.pipeline.understand import QuestionUnderstanding
from app.services.auth import TokenVerifier
from app.services.db import Database
from app.services.embeddings import Embedder, hosted_embedder
from app.services.speech import Speech

API_PREFIX = "/api/v1"


def create_app(
    config: Config | None = None,
    db: Database | None = None,
    verifier: TokenVerifier | None = None,
    pipeline: Pipeline | None = None,
    embedder: Embedder | None = None,
    speech_service: Speech | None = None,
) -> FastAPI:
    config = config or get_config()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.db = db or Database(config.database_url, config.database_role)
        app.state.verifier = verifier or TokenVerifier(config.supabase_url)
        await app.state.db.open()
        app.state.speech = speech_service or Speech(config)
        if pipeline is not None:
            app.state.pipeline = pipeline
            app.state.embedder = embedder or getattr(pipeline, "embedder", None)
        else:
            settings = await app.state.db.settings()
            app.state.embedder = embedder or hosted_embedder(
                config.deepinfra_api_key,
                config.cloudflare_account_id,
                config.cloudflare_api_token,
                settings["embedding_model"],
            )
            claude = anthropic.AsyncAnthropic(api_key=config.anthropic_api_key or None)
            app.state.pipeline = Pipeline(
                app.state.db, app.state.embedder, QuestionUnderstanding(claude), AnswerGenerator(claude)
            )
        try:
            yield
        finally:
            await app.state.speech.close()
            await app.state.db.close()

    app = FastAPI(title="Faris API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.cors_origins,
        allow_origin_regex=config.cors_origin_regex,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.include_router(health.router, prefix=API_PREFIX)
    app.include_router(chat.router, prefix=API_PREFIX)
    app.include_router(ratings.router, prefix=API_PREFIX)
    app.include_router(me.router, prefix=API_PREFIX)
    app.include_router(speech.router, prefix=API_PREFIX)
    app.include_router(admin.router, prefix=API_PREFIX)
    return app


def app() -> FastAPI:
    """Factory for uvicorn: uvicorn app.main:app --factory"""
    return create_app()
