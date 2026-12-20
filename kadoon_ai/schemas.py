"""Pydantic models shared across the app."""
from pydantic import BaseModel


class RetrievedChunk(BaseModel):
    """One piece of a document returned by the retriever."""

    text: str        # the chunk text (title + section + body)
    source: str      # file name, e.g. "clinic_policies.md"
    section: str     # heading, e.g. "Cancellation policy"
    sector: str      # "dental" or "beauty"
    distance: float  # cosine distance: lower = closer match

    @property
    def citation(self) -> str:
        """Human-readable citation shown to the user."""
        return f"{self.source} > {self.section}"