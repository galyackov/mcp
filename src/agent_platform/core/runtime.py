"""Runtime: builds agents, wires dependencies, persists history, enforces limits."""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any, Self

import httpx
from pydantic import BaseModel
from pydantic_ai import Agent, UsageLimits
from pydantic_ai.toolsets import AbstractToolset
from pydantic_ai.usage import RunUsage

from agent_platform.config import Settings, get_settings
from agent_platform.core.deps import AgentDeps
from agent_platform.core.registry import AgentRegistry, BuildContext, registry
from agent_platform.mcp.loader import load_toolsets
from agent_platform.memory.store import ConversationStore, create_store


class RunOutcome(BaseModel):
    agent: str
    session_id: str
    output: Any
    usage: dict[str, int]


class AgentRuntime:
    """Entry point for running registered agents.

    Use as an async context manager so the shared HTTP client is closed:

        async with AgentRuntime() as rt:
            outcome = await rt.run("assistant", "hello")
    """

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        store: ConversationStore | None = None,
        agents: AgentRegistry = registry,
        http: httpx.AsyncClient | None = None,
    ) -> None:
        import agent_platform.agents  # noqa: F401  (registers built-in agents)

        self.settings = settings or get_settings()
        self.store = store or create_store(self.settings.memory_backend)
        self.registry = agents
        self.http = http or httpx.AsyncClient(timeout=30, follow_redirects=True)
        self._agents: dict[str, Agent[AgentDeps, Any]] = {}
        self._mcp_toolsets: list[AbstractToolset[Any]] | None = None

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.http.aclose()

    # -- building ---------------------------------------------------------------------------

    def _mcp(self) -> list[AbstractToolset[Any]]:
        if self._mcp_toolsets is None:
            self._mcp_toolsets = load_toolsets(self.settings.mcp_config)
        return self._mcp_toolsets

    def get_agent(self, name: str) -> Agent[AgentDeps, Any]:
        if name not in self._agents:
            definition = self.registry.get(name)
            ctx = BuildContext(
                settings=self.settings,
                model=self.settings.model_for(name),
                mcp_toolsets=self._mcp() if definition.use_mcp else [],
            )
            self._agents[name] = definition.factory(ctx)
        return self._agents[name]

    def make_deps(self, session_id: str, user_id: str | None = None) -> AgentDeps:
        return AgentDeps(
            settings=self.settings,
            http=self.http,
            runtime=self,
            session_id=session_id,
            user_id=user_id,
        )

    def usage_limits(self) -> UsageLimits:
        return UsageLimits(
            request_limit=self.settings.max_requests,
            total_tokens_limit=self.settings.max_total_tokens,
        )

    # -- running ----------------------------------------------------------------------------

    async def run(
        self,
        agent_name: str,
        prompt: str,
        *,
        session_id: str | None = None,
        user_id: str | None = None,
    ) -> RunOutcome:
        session_id = session_id or uuid.uuid4().hex
        agent = self.get_agent(agent_name)
        history = await self.store.load(session_id)
        result = await agent.run(
            prompt,
            deps=self.make_deps(session_id, user_id),
            message_history=history,
            usage_limits=self.usage_limits(),
        )
        await self.store.save(session_id, result.all_messages())
        return RunOutcome(
            agent=agent_name,
            session_id=session_id,
            output=result.output,
            usage=_usage_dict(result.usage),
        )

    async def stream_text(
        self,
        agent_name: str,
        prompt: str,
        *,
        session_id: str,
        user_id: str | None = None,
    ) -> AsyncIterator[str]:
        """Stream text deltas from a text-output agent and persist history at the end."""
        agent = self.get_agent(agent_name)
        history = await self.store.load(session_id)
        async with agent.run_stream(
            prompt,
            deps=self.make_deps(session_id, user_id),
            message_history=history,
            usage_limits=self.usage_limits(),
        ) as result:
            async for delta in result.stream_text(delta=True):
                yield delta
        await self.store.save(session_id, result.all_messages())

    async def delegate(
        self, agent_name: str, prompt: str, *, deps: AgentDeps, usage: RunUsage
    ) -> Any:
        """Run a sub-agent from inside a tool. Usage rolls up into the parent run."""
        agent = self.get_agent(agent_name)
        result = await agent.run(prompt, deps=deps, usage=usage, usage_limits=self.usage_limits())
        return result.output


def _usage_dict(usage: RunUsage) -> dict[str, int]:
    return {
        "requests": usage.requests,
        "tool_calls": usage.tool_calls,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
    }
