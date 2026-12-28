"""Independent reference calculations for the seed snapshot, never used by /ask."""

import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path


def money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def reference_rows(path: Path) -> dict[str, list]:
    # Only scan fixed tables. Joins, date logic and arithmetic happen in Python.
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        suppliers = {s["supplier_id"]: s for s in db.execute("SELECT * FROM suppliers")}
        orders = list(db.execute("SELECT * FROM purchase_orders"))
        invoices = {i["invoice_id"]: i for i in db.execute("SELECT * FROM invoices")}
        payments = list(db.execute("SELECT * FROM payments"))
        inventory = list(db.execute("SELECT * FROM inventory"))

    overdue = Counter()
    unpaid = defaultdict(Decimal)
    first_half = defaultdict(list)
    for invoice in invoices.values():
        currency = invoice["currency"]
        amount = Decimal(str(invoice["amount"]))
        if invoice["status"] == "overdue":
            overdue[invoice["supplier_id"]] += 1
        if invoice["status"] == "unpaid":
            unpaid[currency] += amount
        if date(2026, 1, 1) <= date.fromisoformat(invoice["issue_date"]) < date(2026, 7, 1):
            first_half[currency].append(amount)

    last_quarter = defaultdict(Decimal)
    paid_by_method = defaultdict(Decimal)
    paid_by_invoice = defaultdict(Decimal)
    payment_counts = Counter()
    for payment in payments:
        invoice_id = payment["invoice_id"]
        invoice = invoices[invoice_id]
        currency = invoice["currency"]
        amount = Decimal(str(payment["amount"]))
        paid_by_invoice[invoice_id] += amount
        payment_counts[invoice_id] += 1
        paid = date.fromisoformat(payment["payment_date"])
        if paid.year == 2026:
            paid_by_method[payment["method"], currency] += amount
            if 7 <= paid.month <= 9:
                last_quarter[suppliers[invoice["supplier_id"]]["name"], currency] += amount

    late = []
    on_time = 0
    cancelled = defaultdict(Decimal)
    for order in orders:
        if order["status"] == "cancelled":
            cancelled[order["currency"]] += Decimal(str(order["total_amount"]))
        if order["received_date"] is not None:
            expected = date.fromisoformat(order["expected_date"])
            delay = (date.fromisoformat(order["received_date"]) - expected).days
            on_time += delay <= 0
            if delay > 7:
                late.append([order["po_id"], suppliers[order["supplier_id"]]["name"]])

    units = Counter()
    value = defaultdict(Decimal)
    low = []
    shortages = []
    at_level = 0
    for item in inventory:
        quantity = item["quantity_on_hand"]
        units[item["warehouse"]] += quantity
        value[item["category"]] += quantity * Decimal(str(item["unit_cost"]))
        shortage = item["reorder_level"] - quantity
        at_level += shortage == 0
        if shortage > 0:
            low.append([item["sku"], item["product_name"]])
            shortages.append([item["sku"], shortage])

    return {
        "q01": sorted(
            [[suppliers[s]["name"], n] for s, n in overdue.items()], key=lambda r: (-r[1], r[0])
        ),
        "q02": sorted([c, money(total)] for c, total in unpaid.items()),
        "q03": sorted(late),
        "q04": sorted(low),
        "q05": sorted([s, c, money(total)] for (s, c), total in last_quarter.items()),
        "q06": sorted(map(list, Counter(o["status"] for o in orders).items())),
        "q07": sorted(map(list, Counter(s["country"] for s in suppliers.values()).items())),
        "q08": sorted(
            [s["name"], s["payment_terms_days"]]
            for s in suppliers.values()
            if s["payment_terms_days"] >= 45
        ),
        "q09": sorted([c, money(total)] for c, total in cancelled.items()),
        "q10": [[on_time]],
        "q11": sorted(map(list, Counter(i["status"] for i in invoices.values()).items())),
        "q12": [[sum(n > 1 for n in payment_counts.values())]],
        "q13": sorted(
            [iid, i["currency"], money(Decimal(str(i["amount"])) - paid_by_invoice[iid])]
            for iid, i in invoices.items()
            if i["status"] == "partially_paid"
        ),
        "q14": sorted([m, c, money(total)] for (m, c), total in paid_by_method.items()),
        "q15": sorted([c, money(sum(a) / len(a))] for c, a in first_half.items()),
        "q16": sorted(map(list, units.items())),
        "q17": sorted([c, money(total)] for c, total in value.items()),
        "q18": sorted(shortages, key=lambda r: (-r[1], r[0]))[:5],
        "q19": [[at_level]],
        "q20": sorted([s["name"]] for sid, s in suppliers.items() if sid not in overdue),
    }
