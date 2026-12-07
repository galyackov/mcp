"""Optional Logfire / OpenTelemetry instrumentation."""

from agent_platform.config import Settings


def setup_observability(settings: Settings) -> None:
    if not settings.logfire:
        return
    try:
        import logfire
    except ImportError as e:  # pragma: no cover
        raise RuntimeError("Install the `observability` extra to enable Logfire") from e
    logfire.configure(service_name="agent-platform")
    logfire.instrument_pydantic_ai()
    logfire.instrument_httpx(capture_all=False)
