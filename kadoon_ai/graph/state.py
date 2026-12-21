"""The shared 'notebook' that every node reads from and writes to."""
import operator
from typing import Annotated, TypedDict

from kadoon_ai.schemas import RetrievedChunk


class GraphState(TypedDict, total=False):
    # --- input ---
    question: str            # the customer's latest message
    history: list[dict]      # earlier turns: [{"role": "user"|"assistant", "content": "..."}]

    # --- decisions ---
    emergency: bool          # set by precheck
    sector: str              # "dental" | "beauty" | "unknown"
    intent: str              # "info" | "inventory" | "booking" | "smalltalk" | "out_of_scope"

    # --- evidence ---
    chunks: list[RetrievedChunk]   # documents retrieved (RAG path)
    tool_name: str                 # which tool ran
    tool_result: dict              # the tool's structured result
    missing_fields: list[str]      # details we still need from the customer

    # --- output ---
    answer: str
    citations: list[str]
    needs_human: bool
    escalation_reason: str
    error: str                     # filled if an LLM call failed

    # --- debugging: each node ADDS a line (operator.add merges lists instead of replacing) ---
    trace: Annotated[list[str], operator.add]