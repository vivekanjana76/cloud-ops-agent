"""Central configuration: model, persistence paths, guardrail patterns, thresholds.

Keeping tunables in one file means the demo can be re-pointed (new model,
stricter guardrails, lower summarization threshold) without touching feature code.
"""

# Model served through langchain-anthropic. The "anthropic:" prefix is the
# provider routing syntax LangChain 1.x uses when a plain string is passed.
MODEL_NAME = "claude-sonnet-4-6"

# SQLite file backing the checkpointer. Deleting it wipes all conversation threads.
CHECKPOINT_DB = "checkpoints.db"

# Summarization thresholds - deliberately low so the feature actually fires in a
# short demo. Production values would be in the tens of thousands of tokens.
SUMMARIZATION_TRIGGER_TOKENS = 3000
SUMMARIZATION_KEEP_MESSAGES = 4

# Input guardrail: things that look like credentials. Simple on purpose.
SECRET_PATTERNS = [
    r"sk-[A-Za-z0-9_\-]{16,}",          # Anthropic/OpenAI style API keys
    r"AKIA[0-9A-Z]{16}",                # AWS access key IDs
    r"(?i)password\s*[:=]\s*\S+",       # password=hunter2
]

# Input guardrail: requests the agent should refuse outright.
BLOCKED_TOPICS = [
    r"(?i)\b(delete|destroy|terminate|wipe)\b.{0,40}\bprod(uction)?\b",
]

# Output guardrail: redact anything that looks like an IP address or a key.
REDACTION_PATTERNS = [
    r"\b\d{1,3}(?:\.\d{1,3}){3}\b",     # IPv4 addresses
    r"sk-[A-Za-z0-9_\-]{16,}",          # key-shaped strings
]

REFUSAL_MESSAGE = (
    "I can't help with that request. It either contains something that looks like "
    "a credential (never paste secrets into chat) or asks for a destructive action "
    "against production that this assistant is not allowed to perform."
)
