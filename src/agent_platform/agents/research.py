"""Research agent: returns a validated, structured report."""

from pydantic import BaseModel, Field
from pydantic_ai import Agent, ModelRetry, RunContext

from agent_platform.core.deps import AgentDeps
from agent_platform.core.registry import BuildContext, registry
from agent_platform.tools import web_toolset


class Source(BaseModel):
    title: str
    url: str


class ResearchReport(BaseModel):
    """Structured output — PydanticAI validates the model's answer against this schema."""

    summary: str = Field(description="2-4 sentence answer to the question.")
    key_findings: list[str] = Field(description="Bullet-point findings.")
    sources: list[Source] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)


@registry.register(
    "research",
    description="Investigates a question and returns a structured report with sources.",
    tags=("research",),
)
def build(ctx: BuildContext) -> Agent[AgentDeps, ResearchReport]:
    agent = Agent(
        ctx.model,
        name="research",
        deps_type=AgentDeps,
        output_type=ResearchReport,
        instructions=(
            "You are a careful researcher. Fetch pages when useful, cite sources, "
            "and calibrate your confidence."
        ),
        toolsets=[web_toolset],
        retries=2,
        defer_model_check=True,
    )

    @agent.output_validator
    def check(run: RunContext[AgentDeps], report: ResearchReport) -> ResearchReport:
        if report.confidence > 0.8 and not report.sources:
            raise ModelRetry("High confidence requires at least one source.")
        return report

    return agent
