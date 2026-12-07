from fastapi.testclient import TestClient
from pydantic_ai.models.test import TestModel

from agent_platform.api.app import create_app
from agent_platform.core.runtime import AgentRuntime


def test_api_run_and_stream(settings, runtime: AgentRuntime):
    app = create_app(settings, runtime=runtime)
    agent = runtime.get_agent("assistant")
    with (
        TestClient(app) as client,
        agent.override(model=TestModel(call_tools=[], custom_output_text="hello there")),
    ):
        agents = client.get("/agents").json()
        assert any(a["name"] == "assistant" for a in agents)

        r = client.post("/agents/assistant/run", json={"prompt": "hi"})
        assert r.status_code == 200
        assert r.json()["output"] == "hello there"

        r = client.post("/agents/assistant/stream", json={"prompt": "hi"})
        assert r.status_code == 200
        assert r.text == "hello there"
        assert r.headers["x-session-id"]

        assert client.post("/agents/nope/run", json={"prompt": "x"}).status_code == 404
