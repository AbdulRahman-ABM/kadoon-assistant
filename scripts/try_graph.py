"""Try the graph. Run from the project root:

    python -m scripts.try_graph           (scripted single questions)
    python -m scripts.try_graph booking   (a 3-turn booking conversation)
    python -m scripts.try_graph chat      (type your own messages; 'quit' to stop)
    python -m scripts.try_graph diagram   (save the graph as a Mermaid file)

Note: booking runs book real (mock) slots. Reset with: python -m scripts.seed_db
"""
import sys
import time

from kadoon_ai.graph.build import ask, get_graph

PAUSE_SECONDS = 3  # small pause between questions to stay inside free-tier rate limits

SCRIPTED = [
    "What should I do after having a tooth pulled?",
    "Do you have the Aurelle Repair Conditioner in stock?",
    "How much is the Repair Shampoo?",
    "How long does delivery take?",
    "Do you offer braces for children?",
    "Do you sell perfume?",
    "How much does a sauna installation cost?",
    "Hello!",
    "I have severe swelling in my face and I can't breathe",
]

BOOKING_TURNS = [
    "I'd like to book a dental appointment at the Olaya branch.",
    "My name is Sara Test, my phone is +966 50 123 4567, and it's for a teeth cleaning.",
    "Yes, I agree that you can store my name and phone number.",
]


def show(result: dict) -> None:
    print(f"   route  : {result.get('sector')} / {result.get('intent')}")
    print(f"   answer : {result.get('answer')}")
    if result.get("citations"):
        print("   sources: " + " | ".join(result["citations"]))
    if result.get("needs_human"):
        print(f"   >>> ESCALATE TO HUMAN (reason: {result.get('escalation_reason')})")
    if result.get("error"):
        print(f"   ERROR  : {result['error'][:300]}")
    print("   trace  : " + "  ->  ".join(result.get("trace", [])))


def run_conversation(turns: list[str]) -> None:
    history: list[dict] = []
    for message in turns:
        print(f"\nCustomer: {message}")
        result = ask(message, history)
        show(result)
        history.append({"role": "user", "content": message})
        history.append({"role": "assistant", "content": result.get("answer", "")})
        time.sleep(PAUSE_SECONDS)


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "scripted"

    if mode == "scripted":
        for question in SCRIPTED:
            print(f"\nCustomer: {question}")
            show(ask(question))
            time.sleep(PAUSE_SECONDS)
    elif mode == "booking":
        run_conversation(BOOKING_TURNS)
    elif mode == "chat":
        history: list[dict] = []
        print("Type a message (or 'quit').")
        while True:
            message = input("\nCustomer: ").strip()
            if message.lower() in {"quit", "exit", ""}:
                break
            result = ask(message, history)
            show(result)
            history.append({"role": "user", "content": message})
            history.append({"role": "assistant", "content": result.get("answer", "")})
    elif mode == "diagram":
        mermaid = get_graph().get_graph().draw_mermaid()
        with open("docs/langgraph_actual.mmd", "w", encoding="utf-8") as file:
            file.write(mermaid)
        print("Saved docs/langgraph_actual.mmd (paste it into mermaid.live to view)")
    else:
        print(f"Unknown mode: {mode}")


if __name__ == "__main__":
    main()