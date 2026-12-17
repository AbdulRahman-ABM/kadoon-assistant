"""Create and fill the mock SQLite database (live data used by tool calls).

Run from the project root:
    python -m scripts.seed_db

Safe to run repeatedly: every run rebuilds the tables from scratch.
"""
import sqlite3
from datetime import date, datetime, timedelta

from kadoon_ai.config import DB_PATH

# (sku, name, brand, category, price_sar, stock)
PRODUCTS = [
    ("AUR-SH-250", "Repair Shampoo 250ML", "Aurelle", "hair", 79.00, 25),
    ("AUR-CO-250", "Repair Conditioner 250ML", "Aurelle", "hair", 85.00, 0),   # sold out
    ("AUR-MK-200", "Deep Repair Hair Mask 200ML", "Aurelle", "hair", 129.00, 7),
    ("LUM-SH-300", "Sulfate-Free Color Care Shampoo 300ML", "Lumea", "hair", 95.00, 18),
    ("LUM-CO-300", "Color Care Conditioner 300ML", "Lumea", "hair", 99.00, 3),   # low stock
    ("LUM-SE-100", "Shine Serum 100ML", "Lumea", "hair", 110.00, 12),
    ("NOV-CL-150", "Gentle Foaming Cleanser 150ML", "Novaskin", "skin", 68.00, 30),
    ("NOV-MO-50", "Daily Moisturizer SPF 30 50ML", "Novaskin", "skin", 145.00, 9),
    ("NOV-SE-30", "Hydrating Hyaluronic Serum 30ML", "Novaskin", "skin", 189.00, 0),  # sold out
    ("NOV-EX-75", "Exfoliating Scrub 75ML", "Novaskin", "skin", 74.00, 14),
    ("PET-NA-15", "Nail Strengthener 15ML", "Petalia", "nails", 52.00, 22),
    ("PET-PO-15", "Gel Effect Nail Polish Rose 15ML", "Petalia", "nails", 39.00, 40),
    ("PET-RM-100", "Nail Polish Remover 100ML", "Petalia", "nails", 29.00, 5),   # low stock
    ("BRN-BD-200", "Shea Body Butter 200ML", "Brenna", "body", 92.00, 16),
    ("BRN-HC-75", "Hand Cream 75ML", "Brenna", "body", 45.00, 33),
]

BRANCHES = {
    "Olaya Branch": "Dr. Lina (mock)",
    "Malaz Branch": "Dr. Omar (mock)",
}
TIMES = ["09:00", "11:00", "14:00", "16:00"]


def create_schema(conn: sqlite3.Connection) -> None:
    """Drop and recreate all tables."""
    conn.executescript(
        """
        DROP TABLE IF EXISTS appointments;
        DROP TABLE IF EXISTS appointment_slots;
        DROP TABLE IF EXISTS products;

        CREATE TABLE products (
            sku         TEXT PRIMARY KEY,
            name        TEXT NOT NULL,
            brand       TEXT NOT NULL,
            category    TEXT NOT NULL,
            price_sar   REAL NOT NULL,
            stock       INTEGER NOT NULL,
            updated_at  TEXT NOT NULL
        );

        CREATE TABLE appointment_slots (
            slot_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            branch      TEXT NOT NULL,
            doctor      TEXT NOT NULL,
            slot_start  TEXT NOT NULL,
            is_booked   INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE appointments (
            appt_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            slot_id       INTEGER NOT NULL REFERENCES appointment_slots(slot_id),
            patient_name  TEXT NOT NULL,
            phone         TEXT NOT NULL,
            reason        TEXT,
            created_at    TEXT NOT NULL
        );
        """
    )


def seed_products(conn: sqlite3.Connection) -> None:
    now = datetime.now().isoformat(timespec="seconds")
    rows = [(*product, now) for product in PRODUCTS]
    conn.executemany(
        "INSERT INTO products (sku, name, brand, category, price_sar, stock, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        rows,
    )


def build_slots() -> list[tuple[str, str, str, int]]:
    """Five days of slots starting tomorrow. Every 5th slot is already booked."""
    slots: list[tuple[str, str, str, int]] = []
    index = 0
    for day_offset in range(1, 6):
        day = date.today() + timedelta(days=day_offset)
        for branch, doctor in BRANCHES.items():
            for time_text in TIMES:
                is_booked = 1 if index % 5 == 0 else 0
                slots.append((branch, doctor, f"{day.isoformat()} {time_text}", is_booked))
                index += 1
    return slots


def seed_slots(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT INTO appointment_slots (branch, doctor, slot_start, is_booked) "
        "VALUES (?, ?, ?, ?)",
        build_slots(),
    )


def print_summary(conn: sqlite3.Connection) -> None:
    count = lambda sql: conn.execute(sql).fetchone()[0]  # noqa: E731
    total_products = count("SELECT COUNT(*) FROM products")
    sold_out = conn.execute("SELECT sku, name FROM products WHERE stock = 0").fetchall()
    low = conn.execute("SELECT sku, name, stock FROM products WHERE stock BETWEEN 1 AND 5").fetchall()
    total_slots = count("SELECT COUNT(*) FROM appointment_slots")
    booked = count("SELECT COUNT(*) FROM appointment_slots WHERE is_booked = 1")
    first_free = conn.execute(
        "SELECT slot_start, branch FROM appointment_slots WHERE is_booked = 0 "
        "ORDER BY slot_start, slot_id LIMIT 1"
    ).fetchone()

    print(f"Created {DB_PATH}")
    print(f"products: {total_products} rows ({len(sold_out)} sold out, {len(low)} low stock)")
    print("  sold out:", "; ".join(f"{sku} {name}" for sku, name in sold_out))
    print("  low stock:", "; ".join(f"{sku} (only {stock})" for sku, _, stock in low))
    print(f"appointment_slots: {total_slots} rows ({booked} already booked)")
    print(f"  first free slot: {first_free[0]} at {first_free[1]}")


def main() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    try:
        create_schema(conn)
        seed_products(conn)
        seed_slots(conn)
        conn.commit()
        print_summary(conn)
    finally:
        conn.close()


if __name__ == "__main__":
    main()