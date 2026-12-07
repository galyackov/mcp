from pydantic_ai import ModelMessage, ModelResponse, TextPart, ToolCallPart
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

from agent_platform.agents.research import ResearchReport
from agent_platform.core.runtime import AgentRuntime
from agent_platform.tools.common import calculate


def test_registry_has_builtin_agents(runtime: AgentRuntime):
    names = {d.name for d in runtime.registry.list()}
    assert {"assistant", "research", "orchestrator"} <= names


def test_calculate():
    assert calculate("(2 + 3) * 4") == 20


async def test_assistant_runs_and_keeps_history(runtime: AgentRuntime):
    agent = runtime.get_agent("assistant")
    with agent.override(model=TestModel(call_tools=["current_time"])):
        first = await runtime.run("assistant", "what is 2+2?")
        second = await runtime.run("assistant", "and again", session_id=first.session_id)
    assert isinstance(first.output, str)
    history = await runtime.store.load(second.session_id)
    assert len(history) > 2


async def test_research_returns_structured_output(runtime: AgentRuntime):
    agent = runtime.get_agent("research")
    with agent.override(model=TestModel(call_tools=[])):
        outcome = await runtime.run("research", "What is PydanticAI?")
    assert isinstance(outcome.output, ResearchReport)


async def test_orchestrator_delegates(runtime: AgentRuntime):
    def orchestrate(messages: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if len(messages) == 1:
            return ModelResponse(
                parts=[ToolCallPart("delegate", {"agent_name": "assistant", "task": "say hi"})]
            )
        return ModelResponse(parts=[TextPart("done: delegated")])

    orchestrator = runtime.get_agent("orchestrator")
    assistant = runtime.get_agent("assistant")
    with (
        orchestrator.override(model=FunctionModel(orchestrate)),
        assistant.override(model=TestModel(call_tools=[], custom_output_text="hi")),
    ):
        outcome = await runtime.run("orchestrator", "greet")
    assert outcome.output == "done: delegated"
    # parent + child model requests are counted together
    assert outcome.usage["requests"] >= 3
