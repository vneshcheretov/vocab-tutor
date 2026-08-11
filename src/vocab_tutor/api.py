"""HTTP API (FastAPI) — a second entry point over the same core as Telegram.

Run:  uvicorn vocab_tutor.api:create_default_app --factory

Demonstrates "one core, several frontends": the adapter is thin, all logic lives in
`Store`/`service`/`session_engine`/`llm`. The stateful review loop (`/session/*`) is
also exposed here — session state lives in a `SessionStore` (Redis or in-memory), so
any client (including iOS) can drive the review loop.

Authentication: `POST /auth/token` (bot password → token), then the
`Authorization: Bearer <token>` header. The token is bound to a `user_id`; a foreign
`user_id` in the path → 403.
"""

from __future__ import annotations

from dataclasses import asdict

from fastapi import Depends, FastAPI, HTTPException, Path
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from . import auth, db, service
from .backend import UNGROUPED, Store
from .config import Config
from .llm.base import LLMProvider
from .llm.openai_provider import OpenAIProvider
from .models import LANGUAGES_META, Word
from .session_engine import SessionEngine, SessionError
from .session_store import create_session_store


class ImportBody(BaseModel):
    text: str
    language: str | None = None
    caption: str | None = None


class TokenBody(BaseModel):
    user_id: int
    password: str


class StartBody(BaseModel):
    mode: str = "review"           # review | practice
    language: str | None = None
    group: str | None = None       # for practice: group name, "*" (all), UNGROUPED


class AnswerBody(BaseModel):
    text: str
    latency_ms: int | None = None


def _word_dto(w: Word) -> dict:
    return {
        "id": w.id, "term": w.term, "translation": w.translation,
        "language": w.language, "group": w.group_name, "emoji": w.emoji,
        "reps": w.reps, "lapses": w.lapses, "due_at": w.due_at.isoformat(),
    }


def create_app(store: Store, provider: LLMProvider, *,
               auth_secret: str = "dev-secret", token_ttl: int = 30 * 24 * 3600,
               password: str = "", session_store=None) -> FastAPI:
    app = FastAPI(title="Vocab Tutor API", version="0.2.0")
    sessions = session_store if session_store is not None else create_session_store()
    engine = SessionEngine(store, provider, sessions)
    bearer = HTTPBearer(auto_error=True)

    def require_user(
        cred: HTTPAuthorizationCredentials = Depends(bearer),
        user_id: int = Path(...),
    ) -> int:
        """Extract user_id from the token and check it against the path (own data only)."""
        try:
            token_user = auth.verify_token(auth_secret, cred.credentials)
        except auth.AuthError as e:
            raise HTTPException(status_code=401, detail=str(e)) from e
        if token_user != user_id:
            raise HTTPException(status_code=403, detail="token is not for this user")
        return user_id

    # -- public endpoints ----------------------------------------------------

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/languages")
    def languages() -> dict:
        return LANGUAGES_META

    @app.post("/auth/token")
    def token(body: TokenBody) -> dict:
        if not password or body.password != password:
            raise HTTPException(status_code=401, detail="wrong password")
        tok = auth.issue_token(auth_secret, body.user_id, token_ttl)
        return {"access_token": tok, "token_type": "bearer", "expires_in": token_ttl}

    # -- user data (protected) ----------------------------------------------

    @app.get("/users/{user_id}/stats")
    def stats(user_id: int = Depends(require_user), language: str | None = None) -> list[dict]:
        return [asdict(s) for s in store.get_stats(user_id, language)]

    @app.get("/users/{user_id}/plan")
    def plan(user_id: int = Depends(require_user), language: str | None = None) -> dict:
        return asdict(service.plan_summary(store, user_id, language))

    @app.get("/users/{user_id}/groups")
    def groups(user_id: int = Depends(require_user), language: str | None = None) -> list[dict]:
        return [{"group": g, "count": n} for g, n in store.list_groups(user_id, language)]

    @app.get("/users/{user_id}/words")
    def words(user_id: int = Depends(require_user), language: str | None = None,
              group: str | None = None, limit: int = 50) -> list[dict]:
        if group is not None:
            ws = store.words_in_group(user_id, None if group == UNGROUPED else group, language)
        else:
            ws = store.all_words(user_id, language, limit)
        return [_word_dto(w) for w in ws]

    @app.post("/users/{user_id}/words")
    async def add_words(body: ImportBody, user_id: int = Depends(require_user)) -> dict:
        default_lang = body.language or store.get_settings(user_id).default_language
        res = await service.import_words(
            store, provider, user_id, default_lang, body.text, body.caption)
        return asdict(res)

    @app.delete("/users/{user_id}/groups/{group}")
    def delete_group(group: str, user_id: int = Depends(require_user),
                     language: str | None = None) -> dict:
        n = store.delete_group(user_id, None if group == UNGROUPED else group, language)
        return {"deleted": n}

    # -- review session (protected) -----------------------------------------

    @app.post("/users/{user_id}/session/start")
    async def session_start(body: StartBody, user_id: int = Depends(require_user)) -> dict:
        try:
            return await engine.start(user_id, body.mode, body.language, body.group)
        except SessionError as e:
            raise HTTPException(status_code=400, detail=str(e)) from e

    @app.get("/users/{user_id}/session")
    async def session_current(user_id: int = Depends(require_user)) -> dict:
        try:
            return await engine.current(user_id)
        except SessionError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/users/{user_id}/session/answer")
    async def session_answer(body: AnswerBody, user_id: int = Depends(require_user)) -> dict:
        try:
            return await engine.answer(user_id, body.text, body.latency_ms)
        except SessionError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/users/{user_id}/session/reveal")
    async def session_reveal(user_id: int = Depends(require_user)) -> dict:
        try:
            return await engine.reveal(user_id)
        except SessionError as e:
            raise HTTPException(status_code=404, detail=str(e)) from e

    @app.post("/users/{user_id}/session/end")
    async def session_end(user_id: int = Depends(require_user)) -> dict:
        return await engine.end(user_id)

    return app


def create_default_app() -> FastAPI:
    """Build the app from the environment (for `uvicorn ... --factory`)."""
    config = Config.from_env()
    conn = db.connect(config.db_path)
    db.init_db(conn)
    store = Store(conn)
    provider = OpenAIProvider(
        api_key=config.openai_api_key,
        model_generate=config.openai_model_generate,
        model_check=config.openai_model_check,
        model_pregen=config.openai_model_pregen,
    )
    return create_app(
        store, provider,
        auth_secret=auth.derive_secret(config.auth_secret, config.bot_password),
        token_ttl=config.auth_token_ttl,
        password=config.bot_password,
        session_store=create_session_store(config.redis_url),
    )
