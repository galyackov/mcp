"""Agent registry: the platform's catalogue of agents.

Each agent lives in its own module under `agent_platform.agents` and registers a factory:

    @registry.register("assistant", description="General-purpose helper")
    def build(ctx: BuildContext) -> Agent[AgentDeps, str]:
        return Agent(ctx.model, deps_type=AgentDeps, ...)

Factories (rather than module-level Agent instances) let the platform pick the model per
agent from settings and inject shared toolsets such as MCP servers.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from pydantic_ai import Agent
from pydantic_ai.toolsets import AbstractToolset

from agent_platform.config import Settings
from agent_platform.core.deps import AgentDeps


@dataclass(frozen=True)
class BuildContext:
    settings: Settings
    model: str
    mcp_toolsets: list[AbstractToolset[Any]] = field(default_factory=list)


AgentFactory = Callable[[BuildContext], Agent[AgentDeps, Any]]


@dataclass(frozen=True)
class AgentDefinition:
    name: str
    description: str
    factory: AgentFactory
    tags: tuple[str, ...] = ()
    use_mcp: bool = False


class AgentRegistry:
    def __init__(self) -> None:
        self._defs: dict[str, AgentDefinition] = {}

    def register(
        self,
        name: str,
        *,
        description: str,
        tags: tuple[str, ...] = (),
        use_mcp: bool = False,
    ) -> Callable[[AgentFactory], AgentFactory]:
        def decorator(factory: AgentFactory) -> AgentFactory:
            if name in self._defs:
                raise ValueError(f"Agent {name!r} is already registered")
            self._defs[name] = AgentDefinition(name, description, factory, tags, use_mcp)
            return factory

        return decorator

    def get(self, name: str) -> AgentDefinition:
        try:
            return self._defs[name]
        except KeyError:
            raise KeyError(f"Unknown agent {name!r}. Available: {sorted(self._defs)}") from None

    def list(self) -> list[AgentDefinition]:
        return list(self._defs.values())

    def __contains__(self, name: str) -> bool:
        return name in self._defs


registry = AgentRegistry()
