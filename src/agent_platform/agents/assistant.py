"""General-purpose assistant: shared tools + any configured MCP servers."""

from pydantic_ai import Agent, RunContext

from agent_platform.core.deps import AgentDeps
from agent_platform.core.registry import BuildContext, registry
from agent_platform.tools import common_toolset, web_toolset

INSTRUCTIONS = """\
You are a helpful, concise assistant.
Use tools when they give a more accurate answer than your own knowledge.
"""


@registry.register(
    "assistant",
    description="General-purpose assistant with utility, web and MCP tools.",
    tags=("general",),
    use_mcp=True,
)
def build(ctx: BuildContext) -> Agent[AgentDeps, str]:
    agent = Agent(
        ctx.model,
        name="assistant",
        deps_type=AgentDeps,
        output_type=str,
        instructions=INSTRUCTIONS,
        toolsets=[common_toolset, web_toolset, *ctx.mcp_toolsets],
        defer_model_check=True,
    )

    @agent.instructions
    def user_context(run: RunContext[AgentDeps]) -> str:
        return f"Current user id: {run.deps.user_id or 'anonymous'}."

    return agent
