"""Command line: `agent-platform list | run <agent> <prompt> | chat <agent> | serve`."""

from __future__ import annotations

import argparse
import asyncio
import uuid

from pydantic import BaseModel

from agent_platform.config import get_settings
from agent_platform.core.runtime import AgentRuntime
from agent_platform.observability import setup_observability


def _print_output(output: object) -> None:
    if isinstance(output, BaseModel):
        print(output.model_dump_json(indent=2))
    else:
        print(output)


async def _list() -> None:
    async with AgentRuntime() as rt:
        for d in rt.registry.list():
            print(f"{d.name:<14} {d.description}")


async def _run(agent: str, prompt: str) -> None:
    async with AgentRuntime() as rt:
        outcome = await rt.run(agent, prompt)
        _print_output(outcome.output)


async def _chat(agent: str) -> None:
    session_id = uuid.uuid4().hex
    async with AgentRuntime() as rt:
        while True:
            try:
                prompt = input("you> ").strip()
            except (EOFError, KeyboardInterrupt):
                return
            if prompt in {"exit", "quit"}:
                return
            if prompt:
                outcome = await rt.run(agent, prompt, session_id=session_id)
                print(f"{agent}> ", end="")
                _print_output(outcome.output)


def main() -> None:
    parser = argparse.ArgumentParser(prog="agent-platform")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="List registered agents")
    p_run = sub.add_parser("run", help="Run an agent once")
    p_run.add_argument("agent")
    p_run.add_argument("prompt")
    p_chat = sub.add_parser("chat", help="Interactive chat with an agent")
    p_chat.add_argument("agent")
    p_serve = sub.add_parser("serve", help="Start the HTTP API")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.cmd != "serve":  # the API sets this up in its lifespan
        setup_observability(get_settings())
    if args.cmd == "list":
        asyncio.run(_list())
    elif args.cmd == "run":
        asyncio.run(_run(args.agent, args.prompt))
    elif args.cmd == "chat":
        asyncio.run(_chat(args.agent))
    elif args.cmd == "serve":
        import uvicorn

        from agent_platform.api.app import create_app

        uvicorn.run(create_app(), host=args.host, port=args.port)


if __name__ == "__main__":
    main()
