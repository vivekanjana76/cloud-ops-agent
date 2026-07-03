"""Assembly: wires every feature into one agent via create_agent (LangChain 1.x).

Read this file as the table of contents of the project - each import is a feature,
each argument below is a chapter.
"""

from langchain.agents import create_agent
from langchain_anthropic import ChatAnthropic

from src.config import MODEL_NAME
from src.guardrails import InputGuardrail, OutputGuardrail
from src.memory import get_checkpointer, get_memory_store, get_preferences, save_preference
from src.middleware import LoggingMiddleware, build_hitl, build_summarization
from src.prompts import SYSTEM_PROMPT
from src.tools import check_vm_status, get_disk_usage, restart_service, search_runbook


def build_agent():
    """Assemble the cloud-ops agent from its parts."""
    return create_agent(
        model=ChatAnthropic(model=MODEL_NAME),
        system_prompt=SYSTEM_PROMPT,
        tools=[
            check_vm_status,       # read-only, auto-approved
            get_disk_usage,        # read-only, auto-approved
            restart_service,       # destructive, gated by HITL middleware
            search_runbook,        # read-only, auto-approved
            save_preference,       # writes long-term store
            get_preferences,       # reads long-term store
        ],
        # Order matters. before_model hooks run top-to-bottom, after_model hooks
        # bottom-to-top, so:
        # - InputGuardrail is first: block bad input before anyone spends tokens.
        # - Summarization next: shrink history before the model (and logger) see it.
        # - Logging wraps the model call itself: it observes the final request.
        # - HumanInTheLoop intercepts tool calls after the model asks for them.
        # - OutputGuardrail last in list = first after_model hook: it redacts the
        #   raw model output before any other after-hook can act on it.
        middleware=[
            InputGuardrail(),
            build_summarization(),
            LoggingMiddleware(),
            build_hitl(),
            OutputGuardrail(),
        ],
        checkpointer=get_checkpointer(),  # short-term: per-thread, survives restarts
        store=get_memory_store(),         # long-term: shared across threads
    )
