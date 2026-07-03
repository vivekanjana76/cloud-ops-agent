"""FEATURE: Short-term memory (checkpointer) + long-term memory (store).

Two different memories with two different scopes:
- Checkpointer: persists the agent's FULL graph state per thread_id. Same thread_id
  = same conversation, even across process restarts.
- Store: key-value memory shared ACROSS threads. A preference saved in thread A is
  readable from thread B.
"""

import sqlite3

from langchain.tools import tool
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.config import get_store
from langgraph.store.memory import InMemoryStore

from src.config import CHECKPOINT_DB


def get_checkpointer() -> SqliteSaver:
    """Return a SQLite-backed checkpointer.

    The checkpointer saves the agent's full graph state after every step, keyed by
    thread_id. That gives us three things:
    1. Multi-turn memory within a thread (the state IS the conversation).
    2. Persistence across process restarts (it's a file, not RAM).
    3. Interrupts: human-in-the-loop pauses the graph mid-run, and the paused
       state has to live somewhere - the checkpointer is that somewhere.
    """
    # check_same_thread=False because LangGraph may touch the connection from
    # worker threads; fine for a demo, use a server checkpointer in production.
    conn = sqlite3.connect(CHECKPOINT_DB, check_same_thread=False)
    return SqliteSaver(conn)


def get_memory_store() -> InMemoryStore:
    """Return the long-term store.

    Unlike the checkpointer (scoped to ONE thread), the store is shared across
    ALL threads - the right place for durable facts like user preferences.
    In-memory here for simplicity; swap for a Postgres store in production.
    """
    return InMemoryStore()


# Store demo: two tiny tools that read/write the store. get_store() resolves the
# store that create_agent was built with, from anywhere inside the running graph.
_NAMESPACE = ("preferences", "default_user")


@tool
def save_preference(key: str, value: str) -> str:
    """Save a user preference (e.g. key='preferred_region', value='qatar-central') to long-term memory."""
    get_store().put(_NAMESPACE, key, {"value": value})
    return f"Saved preference {key}={value}."


@tool
def get_preferences() -> str:
    """Read all saved user preferences from long-term memory. Works across conversations."""
    items = get_store().search(_NAMESPACE)
    if not items:
        return "No preferences saved yet."
    return "; ".join(f"{item.key}={item.value['value']}" for item in items)
