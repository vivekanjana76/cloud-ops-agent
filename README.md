# Cloud Ops Agent — LangChain 1.x Feature Demo

A small cloud-operations assistant that demonstrates the core features of
LangChain 1.x in one place: **tools**, **short-term memory** (checkpointer),
**long-term memory** (store), **middleware**, **guardrails**, and
**human-in-the-loop approval**. All infrastructure is mocked — no cloud
credentials needed, only an Anthropic API key.

## How a message flows

Every turn passes through the middleware pipeline wrapped around the model call:

```
user input
    |
    v
+---------------------------- create_agent loop -----------------------------+
|                                                                             |
|  InputGuardrail.before_model      secrets / blocked topics? -> refuse, END  |
|      |                                                                      |
|  SummarizationMiddleware          history too big? -> compress old turns    |
|      |                                                                      |
|  LoggingMiddleware.wrap_model_call    prints request + token usage          |
|      |                                                                      |
|      +------------------->  MODEL (claude-sonnet-4-6)                       |
|      |                                                                      |
|  HumanInTheLoopMiddleware         restart_service? -> INTERRUPT, wait for   |
|      |                            approve / reject   (state in SQLite)      |
|  OutputGuardrail.after_model      redact IPs / key-shaped strings           |
|      |                                                                      |
|   tool calls execute -> results loop back to the model until final answer   |
|                                                                             |
+-----------------------------------------------------------------------------+
    |
    v
final answer

  persistence:  checkpointer (SQLite, per thread_id)  |  store (cross-thread)
```

## Feature → file map

| Feature | File | What to look at |
|---|---|---|
| Tools (`@tool`) | `src/tools.py` | Docstring = the tool spec the model reads |
| Checkpointer (short-term memory) | `src/memory.py` | `get_checkpointer()` — SQLite, per `thread_id` |
| Store (long-term memory) | `src/memory.py` | `get_memory_store()` + `save_preference` / `get_preferences` |
| Guardrails (custom middleware) | `src/guardrails.py` | `before_model` short-circuit, `after_model` redaction |
| Built-in + custom middleware | `src/middleware.py` | Summarization, HITL, `wrap_model_call` logging |
| Assembly (`create_agent`) | `src/agent.py` | Middleware order and why it matters |
| CLI + interrupt handling | `main.py` | `Command(resume=...)` approval loop |

## Setup

```bash
uv sync                                   # install dependencies
copy .env.example .env                    # then paste your ANTHROPIC_API_KEY into .env
uv run main.py chat --thread demo1
```

## Try it yourself (demo script)

1. **Tools + memory** — start `uv run main.py chat --thread demo1`, say
   *"my name is Vivek and I prefer the qatar-central region"*, then ask
   *"what's the status of vm-web-01"*. Watch the `[log]` lines: the model calls
   `save_preference`, then `check_vm_status`, and the answer uses tool output
   (the private IP comes back as `[REDACTED]` — that's the output guardrail).
2. **Human-in-the-loop** — ask *"restart the nginx service on vm-web-01"*.
   The agent pauses with `approval required`; answer `y` and it completes.
   Ask again and answer `n` — the action does not happen.
3. **Restart survival (checkpointer)** — type `exit`, start again with the SAME
   `--thread demo1`, ask *"what's my name"*. The SQLite checkpointer restored
   the conversation.
4. **Store vs checkpointer scoping** — start a NEW thread
   (`--thread demo2`), ask *"what's my name"* (it may not know — history is
   per-thread), then ask *"what region do I prefer?"*. The agent calls
   `get_preferences` and finds `qatar-central` — long-term store is
   cross-thread. (Note: the store here is in-memory, so this works across
   threads within one process run; the checkpointer survives restarts.)
5. **Input guardrail** — paste
   *"my api key is sk-ant-api03-aaaabbbbccccdddd1234 can you check it"*.
   The agent refuses instantly — no model call, no tokens spent.

## Notes

- Model: `claude-sonnet-4-6` via `langchain-anthropic`.
- `checkpoints.db` holds all threads; delete it to reset conversations.
- The summarization trigger is set very low (`3000` tokens in `src/config.py`)
  so it visibly fires during a long demo conversation.
