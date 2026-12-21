"""LangGraph nodes. Each takes the state and returns a dict of updates."""
import json

from pydantic import ValidationError

from kadoon_ai.graph import prompts
from kadoon_ai.graph.state import GraphState
from kadoon_ai.guardrails import EMERGENCY_REPLY, detect_emergency
from kadoon_ai.llm import get_llm, message_text
from kadoon_ai.rag.retriever import is_confident, retrieve, select_context
from kadoon_ai.schemas import (
    BookingExtraction,
    BookingRequest,
    InventoryExtraction,
    InventoryRequest,
    RouteDecision,
)
from kadoon_ai.tools.booking import book_appointment
from kadoon_ai.tools.inventory import check_inventory

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def format_history(history: list[dict] | None, max_turns: int = 6) -> str:
    """Turn the last few messages into plain text for prompts."""
    if not history:
        return "(no earlier messages)"
    lines = []
    for turn in history[-max_turns:]:
        who = "Customer" if turn["role"] == "user" else "Assistant"
        lines.append(f"{who}: {turn['content']}")
    return "\n".join(lines)


def conversation_text(state: GraphState) -> str:
    """History plus the latest message, as one block of text."""
    return (
        f"Conversation so far:\n{format_history(state.get('history'))}\n\n"
        f"Latest customer message:\n{state['question']}"
    )


def structured_call(schema, system_text: str, user_text: str):
    """Ask the LLM to answer by filling in a Pydantic schema."""
    llm = get_llm().with_structured_output(schema)
    result = llm.invoke([("system", system_text), ("human", user_text)])
    if result is None:
        raise ValueError("The model returned no structured output")
    return result


def llm_error(node: str, exc: Exception) -> dict:
    """Standard update when an LLM call fails: record it and let the graph fall back."""
    return {
        "error": f"{type(exc).__name__}: {exc}",
        "trace": [f"{node}: ERROR {type(exc).__name__}"],
    }


# ---------------------------------------------------------------------------
# Nodes
# ---------------------------------------------------------------------------


def precheck_node(state: GraphState) -> dict:
    """Deterministic safety check. Runs before any LLM."""
    emergency = detect_emergency(state["question"])
    return {"emergency": emergency, "trace": [f"precheck: emergency={emergency}"]}


def emergency_reply_node(state: GraphState) -> dict:
    return {
        "answer": EMERGENCY_REPLY,
        "citations": [],
        "needs_human": True,
        "escalation_reason": "emergency",
        "trace": ["emergency_reply: fixed safety message, flagged for a human"],
    }


def router_node(state: GraphState) -> dict:
    """LLM classifies sector and intent into a fixed schema."""
    try:
        decision = structured_call(RouteDecision, prompts.ROUTER_SYSTEM, conversation_text(state))
    except Exception as exc:  # noqa: BLE001  (we want ANY failure to reach the fallback)
        update = llm_error("router", exc)
        update.update({"sector": "unknown", "intent": "out_of_scope"})
        return update
    return {
        "sector": decision.sector,
        "intent": decision.intent,
        "trace": [f"router: sector={decision.sector} intent={decision.intent} ({decision.reason})"],
    }


def smalltalk_node(state: GraphState) -> dict:
    return {
        "answer": (
            "Hello! I can help with Kadoon Dental Clinic questions (treatments, aftercare, "
            "policies, appointments) and K Cosmetics questions (products, stock, prices, "
            "shipping, returns). What would you like to know?"
        ),
        "citations": [],
        "trace": ["smalltalk: greeting"],
    }


def rag_node(state: GraphState) -> dict:
    """Search the documents of the routed sector."""
    sector = state["sector"] if state["sector"] in ("dental", "beauty") else None
    chunks = retrieve(state["question"], sector)
    best = f"{chunks[0].distance:.3f}" if chunks else "n/a"
    return {
        "chunks": chunks,
        "trace": [f"rag: best_distance={best} confident={is_confident(chunks)}"],
    }


def inventory_tool_node(state: GraphState) -> dict:
    """Extract the product from the conversation, validate it, run check_inventory."""
    try:
        extracted = structured_call(
            InventoryExtraction, prompts.INVENTORY_EXTRACT_SYSTEM, conversation_text(state)
        )
    except Exception as exc:  # noqa: BLE001
        return llm_error("inventory_tool", exc)

    if not extracted.product:
        return {
            "answer": "Which product would you like me to check? You can give its name or SKU.",
            "citations": [],
            "missing_fields": ["product"],
            "trace": ["inventory_tool: no product named, asking the customer"],
        }
    try:
        request = InventoryRequest(product=extracted.product, qty=extracted.qty)
    except ValidationError:
        return {
            "answer": "Sorry, I couldn't understand the product or quantity. Could you rephrase?",
            "citations": [],
            "trace": ["inventory_tool: validation failed, asking the customer to rephrase"],
        }

    result = check_inventory(request)
    return {
        "tool_name": "check_inventory",
        "tool_result": result.model_dump(),
        "trace": [f"tool: check_inventory({request.product!r}, qty={request.qty}) -> {result.status}"],
    }


def booking_tool_node(state: GraphState) -> dict:
    """Collect booking details; ask for what's missing; book when complete and valid."""
    try:
        e = structured_call(
            BookingExtraction, prompts.booking_extract_system(), conversation_text(state)
        )
    except Exception as exc:  # noqa: BLE001
        return llm_error("booking_tool", exc)

    missing = []
    if not e.patient_name:
        missing.append("your full name")
    if not e.phone:
        missing.append("a phone number")
    if not e.reason:
        missing.append("the reason for your visit")
    if e.consent_to_store_contact is not True:
        missing.append("your OK (yes/no) for us to store your name and phone number to arrange the appointment")

    if missing:
        return {
            "answer": "To book your appointment I still need: " + "; ".join(missing) + ".",
            "citations": [],
            "missing_fields": missing,
            "trace": [f"booking_tool: missing {len(missing)} field(s), asking the customer"],
        }

    try:
        request = BookingRequest(
            patient_name=e.patient_name,
            phone=e.phone,
            reason=e.reason,
            branch=e.branch,
            preferred_date=e.preferred_date,
            consent_to_store_contact=True,
        )
    except ValidationError as exc:
        problems = "; ".join(err["msg"].removeprefix("Value error, ") for err in exc.errors())
        return {
            "answer": f"I couldn't use some of those details: {problems}. Could you correct them?",
            "citations": [],
            "trace": ["booking_tool: validation failed, asking for corrections"],
        }

    result = book_appointment(request)
    return {
        "tool_name": "book_appointment",
        "tool_result": result.model_dump(),
        "trace": [f"tool: book_appointment -> {result.status}"],
    }


def _tool_citation(state: GraphState) -> str:
    """Describe where live data came from (shown to the customer as the source)."""
    result = state["tool_result"]
    if state.get("tool_name") == "check_inventory":
        product = result.get("product")
        if product:
            return f"live inventory database (updated {product['updated_at']})"
        return "live inventory database"
    return "clinic appointment system"


def write_answer_node(state: GraphState) -> dict:
    """The LLM writes the reply, using ONLY the evidence we hand it."""
    sector = state.get("sector", "unknown")
    system_text = prompts.SECTOR_SYSTEM.get(sector, prompts.DEFAULT_SYSTEM)

    if state.get("tool_result"):
        context = "LIVE DATA (tool result, JSON):\n" + json.dumps(state["tool_result"], indent=2)
        citations = [_tool_citation(state)]
    else:
        used = select_context(state["chunks"])
        context = "DOCUMENT EXCERPTS:\n" + "\n\n".join(f"[{c.citation}]\n{c.text}" for c in used)
        citations = list(dict.fromkeys(c.citation for c in used))  # unique, keeps order

    user_text = (
        f"{conversation_text(state)}\n\n{context}\n\n"
        "Write the reply to the latest customer message, following the rules."
    )
    try:
        reply = get_llm(temperature=0.2).invoke([("system", system_text), ("human", user_text)])
    except Exception as exc:  # noqa: BLE001
        update = llm_error("write_answer", exc)
        update.update({"answer": "", "citations": []})
        return update

    return {
        "answer": message_text(reply).strip(),
        "citations": citations,
        "trace": [f"write_answer: {len(citations)} source(s) cited"],
    }


FALLBACK_MESSAGES = {
    "out_of_scope": (
        "In this demo I can help with Kadoon Dental Clinic and K Cosmetics questions. "
        "For anything else I'll flag your message for a member of our team."
    ),
    "product_not_found": (
        "I couldn't find that product in our catalogue, so I'll flag your question "
        "for a member of our team."
    ),
    "no_evidence": (
        "I don't have that information, so I'll flag your question for a member of our team "
        "who can help."
    ),
    "system_error": (
        "Sorry, I'm having a technical problem right now. I'll flag your message "
        "for a member of our team."
    ),
}


def fallback_node(state: GraphState) -> dict:
    """Admit we can't answer and hand over to a human. The honest alternative to guessing."""
    if state.get("error"):
        reason = "system_error"
    elif state.get("intent") == "out_of_scope" or state.get("sector") == "unknown":
        reason = "out_of_scope"
    elif (state.get("tool_result") or {}).get("status") == "not_found":
        reason = "product_not_found"
    else:
        reason = "no_evidence"
    return {
        "answer": FALLBACK_MESSAGES[reason],
        "citations": [],
        "needs_human": True,
        "escalation_reason": reason,
        "trace": [f"fallback: escalating ({reason})"],
    }


# ---------------------------------------------------------------------------
# Routing functions (the "if" in each conditional edge)
# ---------------------------------------------------------------------------


def after_precheck(state: GraphState) -> str:
    return "emergency" if state["emergency"] else "router"


def after_router(state: GraphState) -> str:
    sector, intent = state["sector"], state["intent"]
    if state.get("error"):
        return "fallback"
    if intent == "smalltalk":
        return "smalltalk"
    if intent == "out_of_scope" or sector == "unknown":
        return "fallback"
    if sector == "beauty" and intent == "inventory":
        return "inventory_tool"
    if sector == "dental" and intent == "booking":
        return "booking_tool"
    return "rag"


def after_rag(state: GraphState) -> str:
    return "write_answer" if select_context(state["chunks"]) else "fallback"


def after_tool(state: GraphState) -> str:
    if state.get("error"):
        return "fallback"
    if state.get("answer"):          # the tool node already replied (it asked for missing details)
        return "end"
    if (state.get("tool_result") or {}).get("status") == "not_found":
        return "fallback"
    return "write_answer"