"""CLI chat loop with thread support and interrupt-and-resume for approvals.

Run:  uv run main.py chat --thread demo1
Same --thread id resumes that conversation (even after a restart); a new id
starts fresh. Type 'exit' to quit.
"""

import argparse

from dotenv import load_dotenv

load_dotenv()  # ANTHROPIC_API_KEY from .env, before any Anthropic client is built

from langgraph.types import Command  # noqa: E402

from src.agent import build_agent  # noqa: E402


def run_turn(agent, payload, config):
    """Invoke the agent; if it interrupts for approval, ask the human and resume."""
    result = agent.invoke(payload, config)
    while "__interrupt__" in result:
        # The graph is paused; its state is sitting in the checkpointer. The
        # interrupt payload lists every tool call awaiting review.
        request = result["__interrupt__"][0].value
        decisions = []
        for action in request["action_requests"]:
            print(f"\n[approval required] tool: {action['name']}  args: {action['args']}")
            answer = input("approve? (y/n) > ").strip().lower()
            if answer == "y":
                decisions.append({"type": "approve"})
            else:
                decisions.append({"type": "reject", "message": "Human denied this action."})
        # Command(resume=...) feeds the decisions back into the paused graph,
        # which picks up exactly where it stopped.
        result = agent.invoke(Command(resume={"decisions": decisions}), config)
    return result


def chat(thread_id: str) -> None:
    agent = build_agent()
    # thread_id scopes the checkpointer: it is the conversation's identity.
    config = {"configurable": {"thread_id": thread_id}}
    print(f"cloud-ops-agent | thread '{thread_id}' | type 'exit' to quit")
    while True:
        try:
            user_input = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not user_input:
            continue
        if user_input.lower() == "exit":
            break
        result = run_turn(agent, {"messages": [{"role": "user", "content": user_input}]}, config)
        print(f"\nagent> {result['messages'][-1].text}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Cloud Ops Agent demo CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    chat_parser = sub.add_parser("chat", help="Start an interactive chat session")
    chat_parser.add_argument("--thread", default="default", help="Conversation thread id")
    args = parser.parse_args()
    if args.command == "chat":
        chat(args.thread)


if __name__ == "__main__":
    main()
