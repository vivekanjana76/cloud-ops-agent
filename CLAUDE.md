# CLAUDE.md — Cloud Ops Agent (LangChain 1.x Feature Demo)

## What this project is

A simple, interview-ready LangChain agent that demonstrates the core features of LangChain 1.x in one small application: tools, short-term memory via checkpointers, long-term memory via a store, middleware, guardrails, and human-in-the-loop approval. The theme is a cloud operations assistant that can check (mock) infrastructure status and perform (mock) actions.

This is a demo project. Prioritize clarity over cleverness. Each feature lives in its own module so an interviewer can be walked through one file at a time. No feature should take more than ~60 lines. Do NOT over-engineer. No web UI, no async, no databases beyond SQLite for the checkpointer.

## Tech stack (do not deviate)

- Python 3.12, managed with **uv** (pyproject.toml, `uv add`, `uv run`)
- **LangChain 1.x** — MUST use the modern `create_agent` API from `langchain.agents`. Do NOT use legacy AgentExecutor, initialize_agent, or LCEL chains. Before writing code, check the installed langchain version and consult current docs at https://docs.langchain.com for exact import paths, since middleware APIs evolve.
- **langchain-anthropic** with `claude-sonnet-4-6` as the model (API key from `.env` via python-dotenv)
- **langgraph-checkpoint-sqlite** — SqliteSaver as the checkpointer so conversation memory survives process restarts (stronger demo than InMemorySaver)
- **langgraph** InMemoryStore for long-term cross-thread memory
- Plain CLI with argparse. All tools are mocks returning realistic fake data — no real Azure calls.

## Project structure

```
cloud-ops-agent/
├── CLAUDE.md
├── pyproject.toml
├── .env.example              # ANTHROPIC_API_KEY=
├── .gitignore                # .env, __pycache__, checkpoints.db
├── src/
│   ├── __init__.py
│   ├── config.py             # model name, db path, guardrail patterns, summarization thresholds
│   ├── tools.py              # FEATURE: tools (@tool decorator)
│   ├── memory.py             # FEATURE: checkpointer (short-term) + store (long-term)
│   ├── guardrails.py         # FEATURE: guardrails as custom middleware
│   ├── middleware.py         # FEATURE: built-in + custom observability middleware
│   ├── agent.py              # assembles create_agent from all the pieces
│   └── prompts.py            # system prompt as a constant
├── main.py                   # CLI chat loop with thread_id support
└── README.md
```

## Module responsibilities

### tools.py — Tools
Four mock tools using the `@tool` decorator, each with a clear docstring (the docstring IS the tool description the model sees — add a comment saying exactly that):
1. `check_vm_status(vm_name)` — returns fake status (running/stopped, uptime, region) from a small hardcoded dict of 4-5 VMs
2. `get_disk_usage(vm_name)` — returns fake disk percentages
3. `restart_service(vm_name, service_name)` — a DESTRUCTIVE action; returns a fake success message. This tool is gated by human-in-the-loop approval (see middleware.py)
4. `search_runbook(query)` — keyword search over a small hardcoded dict of 4-5 runbook snippets (patching, backup, incident response)

### memory.py — Checkpointer and Store
Two factory functions with teaching comments:
- `get_checkpointer()` — returns SqliteSaver backed by `checkpoints.db`. Comment must explain: the checkpointer persists the agent's full graph state per `thread_id`, which gives multi-turn conversation memory within a thread, survives restarts, and is also what makes interrupts (human-in-the-loop) possible.
- `get_store()` — returns InMemoryStore. Comment must explain: the store is long-term memory shared ACROSS threads (e.g., user preferences), versus the checkpointer which is scoped to one thread.
- Demonstrate the store with one simple mechanism: a small tool or middleware that saves a user preference (e.g., "preferred region") to the store and reads it back in a new thread.

### guardrails.py — Guardrails (custom middleware)
Two custom middleware classes with before/after model hooks (use whatever the installed LangChain version's middleware base class and hook names are — verify against docs):
1. `InputGuardrail` — before the model runs, scan the latest user message for: secrets patterns (things that look like API keys or passwords, simple regex) and blocked topics (e.g., requests to delete production resources). If matched, short-circuit with a fixed refusal message instead of calling the model.
2. `OutputGuardrail` — after the model responds, redact anything matching an IP-address or key-like regex, replacing it with `[REDACTED]`.
Keep the regexes simple and readable. Comment on the pattern: guardrails as middleware means safety logic is separate from agent logic and reusable.

### middleware.py — Middleware
Demonstrate one built-in and one custom middleware:
1. `SummarizationMiddleware` (built-in) — configured with a low token threshold from config so it can actually be triggered in a demo; comment explains it compresses old history to keep the context window bounded.
2. `HumanInTheLoopMiddleware` (built-in) — `interrupt_on` requiring approval for `restart_service` only; the read-only tools auto-approve. Comment: this is why the checkpointer is mandatory — interrupts pause the graph and the checkpointer stores the paused state.
3. `LoggingMiddleware` (custom) — before the model call, print which tools are available and the message count; after, print token usage if available and which tool the model chose. This is the observability example.

### agent.py — Assembly
One function `build_agent()` that wires everything: model, system prompt, tools list, middleware stack (order: InputGuardrail, Summarization, Logging, HumanInTheLoop, OutputGuardrail — comment on why order matters), checkpointer, store. This file should read like a table of contents for the whole project.

### main.py — CLI
- `chat --thread <id>` — interactive loop. Passing the same thread id in `config={"configurable": {"thread_id": ...}}` resumes that conversation (demo: restart the process, same thread, agent still remembers). A new thread id starts fresh.
- Handle human-in-the-loop: when the agent interrupts for `restart_service` approval, print the proposed tool call, ask the user `approve? (y/n)`, and resume the graph accordingly. Keep this the simplest working version of interrupt-and-resume.
- `exit` quits.

## Comments style (this is for an interview walkthrough)

Every module opens with a docstring naming the LangChain feature it demonstrates and one sentence on why it matters in production. Inline comments teach concepts (what a thread_id scopes, why the docstring is the tool spec, why guardrails run as middleware), not narrate obvious code. No emojis anywhere.

## Workflow rules

- Build in order: config → prompts → tools → memory → guardrails → middleware → agent → main. Verify each module imports cleanly before moving on.
- After building, run this exact verification sequence and show real output:
  1. Start `chat --thread demo1`, say "my name is Vivek and I prefer the qatar-central region", then ask "what's the status of vm-web-01" — confirm the tool is called and the answer uses tool output.
  2. Ask "restart the nginx service on vm-web-01" — confirm the agent pauses for approval, approve it, confirm it completes. Run it again and deny — confirm the action does not happen.
  3. Exit the process, restart with the SAME thread id, ask "what's my name" — confirm the checkpointer restored memory.
  4. Start a NEW thread id and confirm the conversation history is gone but the stored preference (region) is still retrievable — proving store vs checkpointer scoping.
  5. Paste a fake API key into a message — confirm the input guardrail blocks it.
- Total code under ~450 lines across src/. If bigger, simplify.
- Finish with a README.md: what it is, an ASCII diagram of the middleware pipeline around the model call, feature-to-file map, setup, and the demo script above as "try it yourself" steps.
