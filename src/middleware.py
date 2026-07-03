"""FEATURE: Middleware - one custom (observability) + two built-in (summarization, HITL).

Middleware hooks run around every model call, so cross-cutting concerns
(logging, context management, approvals) stay out of the agent and tool code.
"""

from langchain.agents.middleware import (
    AgentMiddleware,
    HumanInTheLoopMiddleware,
    SummarizationMiddleware,
)

from src.config import MODEL_NAME, SUMMARIZATION_KEEP_MESSAGES, SUMMARIZATION_TRIGGER_TOKENS


class LoggingMiddleware(AgentMiddleware):
    """Custom observability middleware: wrap_model_call sees the exact request
    going to the model and the exact response coming back - the natural place
    for logging, tracing, or metrics."""

    def wrap_model_call(self, request, handler):
        tool_names = [getattr(t, "name", None) or t.get("name", "?") for t in request.tools]
        print(f"  [log] -> model call: {len(request.messages)} messages, tools available: {tool_names}")
        response = handler(request)  # actually run the model
        ai = response.result[0]
        usage = getattr(ai, "usage_metadata", None)
        if usage:
            print(f"  [log] <- tokens: in={usage['input_tokens']} out={usage['output_tokens']}")
        if getattr(ai, "tool_calls", None):
            print(f"  [log] <- model chose tool(s): {[tc['name'] for tc in ai.tool_calls]}")
        else:
            print("  [log] <- model answered directly (no tool call)")
        return response


def build_summarization() -> SummarizationMiddleware:
    """Built-in: compress old history into a summary once the context grows.

    Keeps the context window bounded on long conversations. The trigger is set
    absurdly low in config so it can actually be seen firing in a demo.
    """
    return SummarizationMiddleware(
        model=f"anthropic:{MODEL_NAME}",
        trigger=("tokens", SUMMARIZATION_TRIGGER_TOKENS),
        keep=("messages", SUMMARIZATION_KEEP_MESSAGES),
    )


def build_hitl() -> HumanInTheLoopMiddleware:
    """Built-in: pause the graph for human approval before restart_service runs.

    Read-only tools are not listed, so they auto-approve. This is why the
    checkpointer is mandatory: an interrupt suspends the graph mid-run, and the
    suspended state is persisted by the checkpointer until a human resumes it.
    """
    return HumanInTheLoopMiddleware(
        interrupt_on={"restart_service": {"allowed_decisions": ["approve", "reject"]}}
    )
