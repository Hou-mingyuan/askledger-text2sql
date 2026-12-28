"""Create the reproducible synthetic database with python -m data.seed."""

import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path
from random import Random

from data import AS_OF, TABLES, database_path

SCHEMA = Path(__file__).with_name("schema.sql")
REGIONS = (("US", "USD"), ("DE", "EUR"), ("GB", "GBP"), ("CA", "CAD"))
CATEGORIES = ("electronics", "packaging", "hardware")
METHODS = ("bank_transfer", "card", "wire", "check")


def _seed_orders(db: sqlite3.Connection, rng: Random) -> None:
    for supplier_id in range(1, 13):
        country, currency = REGIONS[(supplier_id - 1) % len(REGIONS)]
        category = CATEGORIES[(supplier_id - 1) % len(CATEGORIES)]
        terms = rng.choice((15, 30, 45, 60))
        name = f"Supplier {supplier_id:02} {category.title()}"
        created = date(2024, supplier_id, rng.randint(1, 28))
        db.execute(
            "INSERT INTO suppliers VALUES (?, ?, ?, ?, ?, ?)",
            (supplier_id, name, country, category, terms, created.isoformat()),
        )
        for cycle in range(18):
            ordered = AS_OF - timedelta(days=cycle * 20 + rng.randrange(20))
            expected = ordered + timedelta(days=rng.randint(8, 24))
            arrival = expected + timedelta(days=rng.randint(-4, 15))
            cents = rng.randint(10_000, 2_500_000)
            if rng.randrange(12) == 0:
                status = "cancelled"
            elif arrival > AS_OF:
                status = rng.choice(("open", "partially_received"))
            else:
                status = "received"
            received = arrival.isoformat() if status == "received" else None
            po = db.execute(
                """INSERT INTO purchase_orders
                   (supplier_id, order_date, expected_date, received_date, status, currency, total_amount)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    supplier_id,
                    ordered.isoformat(),
                    expected.isoformat(),
                    received,
                    status,
                    currency,
                    cents / 100,
                ),
            )
            if status == "received":
                _bill_order(db, rng, po.lastrowid, arrival, terms, cents)


def _bill_order(
    db: sqlite3.Connection, rng: Random, po_id: int, issued: date, terms: int, cents: int
) -> None:
    due = issued + timedelta(days=terms)
    age = (AS_OF - issued).days
    settlement_days = rng.randint(1, terms + 10)
    payments = []
    if rng.randrange(15) == 0:
        status = "disputed"
    elif settlement_days <= age and rng.randrange(5):
        status = "paid"
        if rng.randrange(3) == 0:
            payments.append((settlement_days // 2, cents // 2))
            cents -= cents // 2
        payments.append((settlement_days, cents))
    elif due < AS_OF:
        status = "overdue"
    elif age > 0 and rng.randrange(2):
        status = "partially_paid"
        payments.append((age // 2, cents // 2))
    else:
        status = "unpaid"
    invoice = db.execute(
        """INSERT INTO invoices (po_id, supplier_id, issue_date, due_date, amount, currency, status)
           SELECT po_id, supplier_id, ?, ?, total_amount, currency, ?
           FROM purchase_orders WHERE po_id = ?""",
        (issued.isoformat(), due.isoformat(), status, po_id),
    )
    for days, amount in payments:
        paid_on = issued + timedelta(days=days)
        db.execute(
            "INSERT INTO payments (invoice_id, payment_date, amount, method) VALUES (?, ?, ?, ?)",
            (invoice.lastrowid, paid_on.isoformat(), amount / 100, rng.choice(METHODS)),
        )


def _seed_inventory(db: sqlite3.Connection, rng: Random) -> None:
    for category, product in zip(CATEGORIES, ("Sensor", "Carton", "Bracket"), strict=True):
        for number in range(1, 21):
            sku = f"{category[:3].upper()}-{number:03}"
            warehouse = rng.choice(("North", "East", "West"))
            level = rng.randrange(2, 15) * 10
            quantity = level if number == 1 else rng.randint(0, 3 * level)
            restocked = AS_OF - timedelta(days=rng.randrange(120))
            db.execute(
                "INSERT INTO inventory VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    sku,
                    f"{product} {number:02}",
                    category,
                    warehouse,
                    quantity,
                    level,
                    rng.randint(100, 30_000) / 100,
                    restocked.isoformat(),
                ),
            )


def seed_database(path: Path) -> dict[str, int]:
    """Create a new snapshot. Never replace a pre-existing file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch(exist_ok=False)
    try:
        rng = Random(20261228)
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("PRAGMA foreign_keys = ON")
            db.executescript("BEGIN;\n" + SCHEMA.read_text(encoding="utf-8"))
            _seed_orders(db, rng)
            _seed_inventory(db, rng)
            return {
                table: db.execute(f"SELECT count(*) FROM {table}").fetchone()[0] for table in TABLES
            }
    except BaseException:
        path.unlink(missing_ok=True)
        raise


if __name__ == "__main__":
    destination = database_path()
    try:
        counts = seed_database(destination)
    except FileExistsError:
        raise SystemExit(
            f"File already exists at {destination}. Choose a new DATABASE_PATH to reseed."
        )
    print(f"Synthetic snapshot as of {AS_OF}")
    for table, count in counts.items():
        print(f"{table} {count}")
