"""HTTP API exposing registered agents."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from pydantic_ai import AgentRunError, UsageLimitExceeded

from agent_platform.config import Settings, get_settings
from agent_platform.core.runtime import AgentRuntime, RunOutcome
from agent_platform.observability import setup_observability


class RunRequest(BaseModel):
    prompt: str
    session_id: str | None = None
    user_id: str | None = None


class AgentInfo(BaseModel):
    name: str
    description: str
    tags: list[str]


def create_app(settings: Settings | None = None, runtime: AgentRuntime | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        setup_observability(settings)
        async with runtime or AgentRuntime(settings) as rt:
            app.state.runtime = rt
            yield

    app = FastAPI(title="Agent Platform", lifespan=lifespan)

    def rt(request: Request) -> AgentRuntime:
        return request.app.state.runtime

    def ensure_agent(runtime: AgentRuntime, name: str) -> None:
        if name not in runtime.registry:
            raise HTTPException(404, f"Unknown agent {name!r}")

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/agents", response_model=list[AgentInfo])
    async def list_agents(request: Request) -> list[AgentInfo]:
        return [
            AgentInfo(name=d.name, description=d.description, tags=list(d.tags))
            for d in rt(request).registry.list()
        ]

    @app.post("/agents/{name}/run", response_model=RunOutcome)
    async def run_agent(name: str, body: RunRequest, request: Request) -> RunOutcome:
        runtime = rt(request)
        ensure_agent(runtime, name)
        try:
            return await runtime.run(
                name, body.prompt, session_id=body.session_id, user_id=body.user_id
            )
        except UsageLimitExceeded as e:
            raise HTTPException(429, str(e)) from e
        except AgentRunError as e:
            raise HTTPException(502, str(e)) from e

    @app.post("/agents/{name}/stream")
    async def stream_agent(name: str, body: RunRequest, request: Request) -> StreamingResponse:
        runtime = rt(request)
        ensure_agent(runtime, name)
        session_id = body.session_id or uuid.uuid4().hex
        chunks = runtime.stream_text(name, body.prompt, session_id=session_id, user_id=body.user_id)
        return StreamingResponse(
            chunks, media_type="text/plain", headers={"X-Session-Id": session_id}
        )

    @app.delete("/sessions/{session_id}", status_code=204)
    async def delete_session(session_id: str, request: Request) -> None:
        await rt(request).store.delete(session_id)

    return app
