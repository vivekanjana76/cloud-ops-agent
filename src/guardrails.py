"""FEATURE: Guardrails as custom middleware.

The pattern: safety logic lives in middleware, completely separate from agent
logic and tools. The same two classes could be dropped into any other agent
unchanged - that reusability is why guardrails belong in the middleware layer.
"""

import re

from langchain.agents.middleware import AgentMiddleware, hook_config
from langchain_core.messages import AIMessage, HumanMessage

from src.config import BLOCKED_TOPICS, REDACTION_PATTERNS, REFUSAL_MESSAGE, SECRET_PATTERNS


class InputGuardrail(AgentMiddleware):
    """Scan the latest user message BEFORE the model runs; refuse without calling it."""

    # can_jump_to declares the short-circuit edge so LangGraph wires it into the graph.
    @hook_config(can_jump_to=["end"])
    def before_model(self, state, runtime):
        last_user = next(
            (m for m in reversed(state["messages"]) if isinstance(m, HumanMessage)), None
        )
        if last_user is None:
            return None
        text = last_user.text if isinstance(last_user.text, str) else str(last_user.content)
        for pattern in SECRET_PATTERNS + BLOCKED_TOPICS:
            if re.search(pattern, text):
                # Short-circuit: append a fixed refusal and jump straight to the
                # end of the graph. The model is never called, no tokens spent.
                return {"jump_to": "end", "messages": [AIMessage(content=REFUSAL_MESSAGE)]}
        return None


class OutputGuardrail(AgentMiddleware):
    """Redact IPs / key-shaped strings from the model's reply AFTER it responds."""

    def after_model(self, state, runtime):
        last = state["messages"][-1]
        if not isinstance(last, AIMessage) or not isinstance(last.content, str):
            return None
        redacted = last.content
        for pattern in REDACTION_PATTERNS:
            redacted = re.sub(pattern, "[REDACTED]", redacted)
        if redacted == last.content:
            return None
        # Returning a message with the SAME id replaces it in state (add_messages
        # reducer semantics) - the un-redacted text never reaches the user.
        return {"messages": [last.model_copy(update={"content": redacted})]}
