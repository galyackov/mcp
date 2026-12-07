# Agent Platform (PydanticAI)

A starter structure for a multi-agent platform built on [PydanticAI](https://ai.pydantic.dev).
It follows PydanticAI's core ideas — type-safe **dependency injection**, **toolsets**,
**structured output**, **MCP** and **agent delegation** — and adds the platform pieces around
them: a registry, a runtime, conversation memory, an HTTP API and a CLI.

## Layout

```
src/agent_platform/
├── config.py            # Settings (env / .env, prefix AGENT_PLATFORM_)
├── observability.py     # Optional Logfire / OpenTelemetry
├── core/
│   ├── deps.py          # AgentDeps: injected into every run via RunContext.deps
│   ├── registry.py      # AgentRegistry + @registry.register factories
│   └── runtime.py       # AgentRuntime: build agents, load/save history, usage limits, delegation
├── agents/              # One module per agent (registers itself)
│   ├── assistant.py     # General agent: shared toolsets + MCP servers + dynamic instructions
│   ├── research.py      # Structured output (ResearchReport) + output validator
│   └── orchestrator.py  # Multi-agent: delegates sub-tasks to other registered agents
├── tools/               # Reusable FunctionToolsets
│   ├── common.py        # current_time, safe calculator
│   └── web.py           # fetch_url via the shared httpx client in deps
├── mcp/loader.py        # mcpServers JSON -> MCPToolset (prefixed per server)
├── memory/store.py      # ConversationStore: in-memory or JSON files (ModelMessagesTypeAdapter)
├── api/app.py           # FastAPI: /agents, /agents/{name}/run, /agents/{name}/stream
└── cli.py               # agent-platform list | run | chat | serve
config/mcp_servers.example.json
tests/                   # Offline tests with TestModel / FunctionModel
```

## How the pieces fit

| PydanticAI concept | Where it's used |
| --- | --- |
| `Agent(deps_type=AgentDeps, output_type=...)` | Each factory in `agents/` |
| `RunContext[AgentDeps]` | Tools and dynamic `@agent.instructions` read the http client, user, runtime |
| `FunctionToolset` | `tools/` — shared by many agents |
| `MCPToolset` / `load_mcp_toolsets` | `mcp/loader.py`, attached to agents registered with `use_mcp=True` |
| Structured output + `@output_validator` + `ModelRetry` | `agents/research.py` |
| Agent delegation (`usage=ctx.usage`) | `agents/orchestrator.py` → `AgentRuntime.delegate` |
| `message_history` + `ModelMessagesTypeAdapter` | `memory/store.py`, `AgentRuntime.run` |
| `UsageLimits` | `AgentRuntime.usage_limits` — caps the whole delegation tree |
| `TestModel` / `FunctionModel` / `agent.override` | `tests/` |

## Quick start

```bash
pip install -e ".[dev]"
```

```bash
cp .env.example .env   # set ANTHROPIC_API_KEY or OPENAI_API_KEY and the default model
```

```bash
agent-platform list
```

```bash
agent-platform run research "What is the Model Context Protocol?"
```

```bash
agent-platform serve   # then: curl -X POST localhost:8000/agents/assistant/run -H 'content-type: application/json' -d '{"prompt":"hi"}'
```

```bash
pytest
```

## Adding an agent

1. Create `src/agent_platform/agents/my_agent.py`:

   ```python
   from pydantic_ai import Agent
   from agent_platform.core.deps import AgentDeps
   from agent_platform.core.registry import BuildContext, registry
   from agent_platform.tools import common_toolset

   @registry.register("my_agent", description="What it does")
   def build(ctx: BuildContext) -> Agent[AgentDeps, str]:
       return Agent(ctx.model, deps_type=AgentDeps, instructions="...",
                    toolsets=[common_toolset], defer_model_check=True)
   ```

2. Import it in `agents/__init__.py`. It's now available in the API, the CLI and to the
   orchestrator.

Pick its model with `AGENT_PLATFORM_AGENT_MODELS='{"my_agent": "openai:gpt-5"}'`.

## Next steps

- Replace `FileStore` with Postgres/Redis for multi-instance deployments.
- Add auth to the API and pass the authenticated user into `user_id`.
- Use `pydantic_graph` for deterministic multi-step workflows, and `pydantic_evals` for evals.
- Mark risky tools `requires_approval=True` for human-in-the-loop.
