"""Orchestrator: routes work to other registered agents via agent delegation.

Delegation is a tool call that runs another agent with the same deps; its usage is added
to the parent run, so `UsageLimits` cap the whole tree.
"""

from typing import Any

from pydantic_ai import Agent, ModelRetry, RunContext

from agent_platform.core.deps import AgentDeps
from agent_platform.core.registry import BuildContext, registry

NAME = "orchestrator"


@registry.register(
    NAME,
    description="Breaks a task down and delegates parts to specialist agents.",
    tags=("multi-agent",),
)
def build(ctx: BuildContext) -> Agent[AgentDeps, str]:
    agent = Agent(
        ctx.model,
        name=NAME,
        deps_type=AgentDeps,
        output_type=str,
        instructions=(
            "You coordinate specialist agents. Split the user's task into sub-tasks, "
            "delegate each with `delegate`, then combine the results into one answer."
        ),
        defer_model_check=True,
    )

    @agent.instructions
    def available_agents(run: RunContext[AgentDeps]) -> str:
        lines = [
            f"- {d.name}: {d.description}"
            for d in run.deps.runtime.registry.list()
            if d.name != NAME
        ]
        return "Specialist agents you can delegate to:\n" + "\n".join(lines)

    @agent.tool
    async def delegate(run: RunContext[AgentDeps], agent_name: str, task: str) -> Any:
        """Hand a self-contained sub-task to a specialist agent and return its result.

        Args:
            agent_name: Name of a specialist agent from the list in your instructions.
            task: Full description of the sub-task, including any context it needs.
        """
        runtime = run.deps.runtime
        if agent_name == NAME or agent_name not in runtime.registry:
            raise ModelRetry(f"Unknown agent {agent_name!r}; pick one from the list.")
        return await runtime.delegate(agent_name, task, deps=run.deps, usage=run.usage)

    return agent
