"""Dental appointment tools: list free slots and book one."""
import sqlite3
from datetime import date, datetime

from kadoon_ai.privacy import mask_phone
from kadoon_ai.schemas import BookingRequest, BookingResult, SlotInfo
from kadoon_ai.tools.db import get_connection


def _find_free_slots(
    conn: sqlite3.Connection,
    branch: str | None,
    day: date | None,
    limit: int,
) -> list[SlotInfo]:
    """Free, future slots ordered by time. Filters are optional."""
    now_text = datetime.now().strftime("%Y-%m-%d %H:%M")
    sql = (
        "SELECT slot_id, branch, doctor, slot_start FROM appointment_slots "
        "WHERE is_booked = 0 AND slot_start >= ?"
    )
    params: list = [now_text]
    if branch:
        sql += " AND branch = ?"
        params.append(branch)
    if day:
        sql += " AND slot_start LIKE ?"
        params.append(f"{day.isoformat()}%")
    sql += " ORDER BY slot_start, slot_id LIMIT ?"
    params.append(limit)

    rows = conn.execute(sql, params).fetchall()
    return [
        SlotInfo(
            slot_id=row["slot_id"],
            branch=row["branch"],
            doctor=row["doctor"],
            slot_start=row["slot_start"],
        )
        for row in rows
    ]


def list_available_slots(
    branch: str | None = None, day: date | None = None, limit: int = 5
) -> list[SlotInfo]:
    """Public tool: show upcoming free slots (read-only)."""
    with get_connection() as conn:
        return _find_free_slots(conn, branch, day, limit)


def book_appointment(request: BookingRequest) -> BookingResult:
    """Book the earliest free slot that matches the request."""
    with get_connection() as conn:
        candidates = _find_free_slots(conn, request.branch, request.preferred_date, limit=3)

        for slot in candidates:
            # Atomic claim: succeeds only if nobody booked this slot a moment ago.
            claimed = conn.execute(
                "UPDATE appointment_slots SET is_booked = 1 "
                "WHERE slot_id = ? AND is_booked = 0",
                (slot.slot_id,),
            )
            if claimed.rowcount != 1:
                continue  # someone else got it first: try the next candidate

            cursor = conn.execute(
                "INSERT INTO appointments (slot_id, patient_name, phone, reason, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    slot.slot_id,
                    request.patient_name,
                    request.phone,
                    request.reason,
                    datetime.now().isoformat(timespec="seconds"),
                ),
            )
            appointment_id = cursor.lastrowid
            return BookingResult(
                status="booked",
                confirmation_code=f"KD-{appointment_id:05d}",
                appointment_id=appointment_id,
                slot=slot,
                patient_name=request.patient_name,
                phone_masked=mask_phone(request.phone),
            )

        # Nothing matched: offer the next free slots instead (ignoring the date filter).
        alternatives = _find_free_slots(conn, request.branch, None, limit=3)
        return BookingResult(status="no_slots", alternatives=alternatives)