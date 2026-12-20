"""Try the tools. Run from the project root:

    python -m scripts.try_tools

Note: each run books real (mock) slots. To reset everything: python -m scripts.seed_db
"""
from datetime import date, timedelta

from pydantic import ValidationError

from kadoon_ai.schemas import BookingRequest, InventoryRequest
from kadoon_ai.tools.booking import book_appointment, list_available_slots
from kadoon_ai.tools.inventory import check_inventory


def section(title: str) -> None:
    print(f"\n=== {title} ===")


def show_inventory(product: str, qty: int = 1) -> None:
    result = check_inventory(InventoryRequest(product=product, qty=qty))
    line = f"{product!r} x{qty} -> {result.status}"
    if result.product:
        p = result.product
        line += f" | {p.name} | SAR {p.price_sar:.2f} | stock={p.stock}"
    if result.candidates:
        line += " | candidates: " + "; ".join(c.name for c in result.candidates)
    print(line)


def show_validation_error(label: str, build) -> None:
    """Run `build()` and print what Pydantic rejects."""
    try:
        build()
        print(f"{label}: accepted (unexpected)")
    except ValidationError as exc:
        print(f"{label}: REJECTED")
        for err in exc.errors():
            print(f"   - {'.'.join(str(part) for part in err['loc'])}: {err['msg']}")


def main() -> None:
    section("1. Inventory lookups")
    show_inventory("Aurelle Repair Conditioner")          # sold out
    show_inventory("Repair Shampoo", qty=2)               # plenty
    show_inventory("Lumea color care conditioner", qty=2) # low stock
    show_inventory("Lumea color care conditioner", qty=5) # asked for more than exists
    show_inventory("nail polish remover")                 # exactly 5 left = low stock
    show_inventory("AUR-MK-200")                          # by SKU
    show_inventory("shampoo")                             # two products match
    show_inventory("perfume")                             # not in catalogue

    section("2. Structured output (this is what the LLM will receive)")
    result = check_inventory(InventoryRequest(product="Hydrating Hyaluronic Serum", qty=1))
    print(result.model_dump_json(indent=2))

    section("3. Validation rejects bad input BEFORE touching the database")
    show_validation_error("inventory", lambda: InventoryRequest(product="x", qty=0))
    show_validation_error(
        "booking",
        lambda: BookingRequest(
            patient_name="A",
            phone="123",
            reason="cleaning",
            branch="Olaya",
            preferred_date=date.today() - timedelta(days=1),
            consent_to_store_contact=False,
        ),
    )

    section("4. Appointment slots")
    slots = list_available_slots(branch="Olaya Branch", limit=3)
    if not slots:
        print("No future slots found. Run: python -m scripts.seed_db")
        return
    for slot in slots:
        print(f"slot {slot.slot_id}: {slot.slot_start} at {slot.branch} with {slot.doctor}")

    section("5. Booking")
    day = date.fromisoformat(slots[0].slot_start[:10])
    first = BookingRequest(
        patient_name="Sara Test",
        phone="+966 50 123 4567",   # fake number
        reason="teeth cleaning",
        branch="olaya",             # lowercase on purpose: the validator normalises it
        preferred_date=day,
        consent_to_store_contact=True,
    )
    print(book_appointment(first).model_dump_json(indent=2))

    second = first.model_copy(update={"patient_name": "Omar Test"})
    result2 = book_appointment(second)
    print(f"\nSecond patient, same request -> {result2.status}, slot {result2.slot.slot_start}")

    far_future = first.model_copy(update={"preferred_date": date.today() + timedelta(days=60)})
    result3 = book_appointment(far_future)
    print(f"Date 60 days away -> {result3.status}")
    for alt in result3.alternatives:
        print(f"   alternative: {alt.slot_start} at {alt.branch}")


if __name__ == "__main__":
    main()