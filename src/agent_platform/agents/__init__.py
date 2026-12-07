"""Built-in agents. Importing this package registers them with the registry.

To add an agent: create a module here with an `@registry.register(...)` factory and
import it below.
"""

from agent_platform.agents import assistant, orchestrator, research  # noqa: F401
