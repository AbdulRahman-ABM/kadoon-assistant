"""Smallest useful LangGraph: a router that sends a question to one of two nodes."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END


class State(TypedDict):            # the shared "notebook"
    question: str
    sector: str
    answer: str


def router(state: State) -> dict:  # a node: reads state, returns updates
    q = state["question"].lower()
    sector = "dental" if ("tooth" in q or "dental" in q) else "beauty"
    return {"sector": sector}


def dental(state: State) -> dict:
    return {"answer": "[dental specialist] I can share general info and book you in."}


def beauty(state: State) -> dict:
    return {"answer": "[beauty specialist] Let me check stock and price."}


def pick_next(state: State) -> str:   # decides which edge to follow
    return state["sector"]


graph = StateGraph(State)
graph.add_node("router", router)
graph.add_node("dental", dental)
graph.add_node("beauty", beauty)

graph.add_edge(START, "router")
graph.add_conditional_edges("router", pick_next, {"dental": "dental", "beauty": "beauty"})
graph.add_edge("dental", END)
graph.add_edge("beauty", END)

app = graph.compile()

print(app.invoke({"question": "My tooth hurts", "sector": "", "answer": ""}))
print(app.invoke({"question": "Is the conditioner in stock?", "sector": "", "answer": ""}))