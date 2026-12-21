"""Pydantic models shared across the app: RAG chunks, tool inputs, tool results."""
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

#RAG (Step2)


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


# ---------------------------------------------------------------------------
# Beauty: inventory tool
# ---------------------------------------------------------------------------

InventoryStatus = Literal[
    "in_stock",            # enough stock
    "low_stock",           # enough stock, but 5 or fewer units left
    "insufficient_stock",  # some stock, but less than requested
    "out_of_stock",        # zero units
    "not_found",           # no product matched the text
    "ambiguous",           # several products matched equally well
]


class InventoryRequest(BaseModel):
    """Input to check_inventory. The LLM will fill this in (Step 4)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    product: str = Field(min_length=2, max_length=100, description="Product name or SKU")
    qty: int = Field(default=1, ge=1, le=50, description="Units the customer wants")


class ProductInfo(BaseModel):
    """One product row from the database."""

    sku: str
    name: str
    brand: str
    category: str
    price_sar: float
    stock: int
    updated_at: str  # when the row was last updated (shown as "last updated")


class InventoryResult(BaseModel):
    """Structured answer from check_inventory."""

    status: InventoryStatus
    query: str
    requested_qty: int
    product: ProductInfo | None = None                       # the matched product
    candidates: list[ProductInfo] = Field(default_factory=list)  # filled when ambiguous


# ---------------------------------------------------------------------------
# Dental: appointment tools
# ---------------------------------------------------------------------------

Branch = Literal["Olaya Branch", "Malaz Branch"]


class SlotInfo(BaseModel):
    """One appointment slot."""

    slot_id: int
    branch: str
    doctor: str
    slot_start: str  # "YYYY-MM-DD HH:MM"


class BookingRequest(BaseModel):
    """Input to book_appointment."""

    model_config = ConfigDict(str_strip_whitespace=True)

    patient_name: str = Field(min_length=2, max_length=80)
    phone: str
    reason: str = Field(min_length=3, max_length=200)
    branch: Branch | None = None          # None = any branch
    preferred_date: date | None = None    # None = earliest available
    consent_to_store_contact: bool        # must be True to book

    @field_validator("branch", mode="before")
    @classmethod
    def normalise_branch(cls, value):
        """Accept 'olaya' / 'Malaz' etc. and map them to the official names."""
        if value is None:
            return value
        text = str(value).lower()
        if "olaya" in text:
            return "Olaya Branch"
        if "malaz" in text:
            return "Malaz Branch"
        return value  # unknown text: let the Literal check raise a clear error

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: str) -> str:
        digits = re.sub(r"\D", "", value)
        if not 8 <= len(digits) <= 15:
            raise ValueError("phone number must contain 8 to 15 digits")
        return value

    @field_validator("preferred_date")
    @classmethod
    def check_not_in_past(cls, value: date | None) -> date | None:
        if value is not None and value < date.today():
            raise ValueError("preferred_date cannot be in the past")
        return value

    @field_validator("consent_to_store_contact")
    @classmethod
    def check_consent(cls, value: bool) -> bool:
        if not value:
            raise ValueError("consent to store contact details is required to book")
        return value


class BookingResult(BaseModel):
    """Structured answer from book_appointment."""

    status: Literal["booked", "no_slots"]
    confirmation_code: str | None = None
    appointment_id: int | None = None
    slot: SlotInfo | None = None
    patient_name: str | None = None
    phone_masked: str | None = None
    alternatives: list[SlotInfo] = Field(default_factory=list)  # offered when no_slots
    
    


# ---------------------------------------------------------------------------
# Graph: what the LLM must fill in (Step 4)
# ---------------------------------------------------------------------------


class RouteDecision(BaseModel):
    """The router's structured decision."""

    sector: Literal["dental", "beauty", "unknown"]
    intent: Literal["info", "inventory", "booking", "smalltalk", "out_of_scope"]
    reason: str = Field(description="One short sentence explaining the choice")


class InventoryExtraction(BaseModel):
    """What the LLM pulls out of the conversation for an inventory check."""

    product: str | None = Field(
        default=None, description="Product name or SKU the customer asked about, if any"
    )
    qty: int = Field(default=1, description="How many units; 1 if not stated")


class BookingExtraction(BaseModel):
    """What the LLM pulls out of the conversation for a booking. All optional."""

    patient_name: str | None = Field(default=None, description="Customer's full name")
    phone: str | None = Field(default=None, description="Customer's phone number")
    reason: str | None = Field(default=None, description="Reason for the visit")
    branch: str | None = Field(default=None, description="Olaya or Malaz, if mentioned")
    preferred_date: str | None = Field(
        default=None, description="Preferred date as YYYY-MM-DD, if mentioned"
    )
    consent_to_store_contact: bool | None = Field(
        default=None,
        description="True ONLY if the customer explicitly agreed to storing their contact details",
    )