"""General-purpose tools with no external side effects."""

from __future__ import annotations

import ast
import operator
from datetime import UTC, datetime

from pydantic_ai import FunctionToolset, ModelRetry

from agent_platform.core.deps import AgentDeps

common_toolset: FunctionToolset[AgentDeps] = FunctionToolset(id="common")


@common_toolset.tool_plain
def current_time() -> str:
    """Return the current UTC date and time in ISO 8601 format."""
    return datetime.now(UTC).isoformat()


_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
    ast.Mod: operator.mod,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.left), _eval(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("unsupported expression")


@common_toolset.tool_plain
def calculate(expression: str) -> float:
    """Evaluate an arithmetic expression.

    Args:
        expression: e.g. "(2 + 3) * 4 / 7". Supports + - * / ** % and parentheses.
    """
    try:
        return _eval(ast.parse(expression, mode="eval").body)
    except (SyntaxError, ValueError, ZeroDivisionError) as e:
        raise ModelRetry(f"Could not evaluate {expression!r}: {e}") from e
