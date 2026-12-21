"""Assemble the nodes and edges into a runnable LangGraph."""
from functools import lru_cache

from langgraph.graph import END, START, StateGraph

from kadoon_ai.graph import nodes
from kadoon_ai.graph.state import GraphState


def build_graph():
    graph = StateGraph(GraphState)

    # Node names must NOT equal state keys (that is why the node is "write_answer", not "answer").
    graph.add_node("precheck", nodes.precheck_node)
    graph.add_node("emergency_reply", nodes.emergency_reply_node)
    graph.add_node("router", nodes.router_node)
    graph.add_node("smalltalk", nodes.smalltalk_node)
    graph.add_node("rag", nodes.rag_node)
    graph.add_node("inventory_tool", nodes.inventory_tool_node)
    graph.add_node("booking_tool", nodes.booking_tool_node)
    graph.add_node("write_answer", nodes.write_answer_node)
    graph.add_node("fallback", nodes.fallback_node)

    graph.add_edge(START, "precheck")
    graph.add_conditional_edges(
        "precheck", nodes.after_precheck, {"emergency": "emergency_reply", "router": "router"}
    )
    graph.add_conditional_edges(
        "router",
        nodes.after_router,
        {
            "smalltalk": "smalltalk",
            "fallback": "fallback",
            "inventory_tool": "inventory_tool",
            "booking_tool": "booking_tool",
            "rag": "rag",
        },
    )
    graph.add_conditional_edges(
        "rag", nodes.after_rag, {"write_answer": "write_answer", "fallback": "fallback"}
    )
    for tool_node in ("inventory_tool", "booking_tool"):
        graph.add_conditional_edges(
            tool_node,
            nodes.after_tool,
            {"write_answer": "write_answer", "fallback": "fallback", "end": END},
        )
    for last_node in ("emergency_reply", "smalltalk", "write_answer", "fallback"):
        graph.add_edge(last_node, END)

    return graph.compile()


@lru_cache(maxsize=1)
def get_graph():
    """Build the graph once and reuse it."""
    return build_graph()


def ask(question: str, history: list[dict] | None = None) -> dict:
    """Run one customer message through the graph and return the final state."""
    initial_state = {"question": question.strip(), "history": history or [], "trace": []}
    return get_graph().invoke(initial_state)