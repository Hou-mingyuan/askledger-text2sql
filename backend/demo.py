"""Bundled question-to-SQL examples. Results come from the live snapshot."""

from backend.questions import Proposal

EXAMPLES = {
    "Which suppliers have the most overdue invoices?": Proposal(
        sql="""SELECT s.name AS supplier, COUNT(*) AS overdue_invoices
FROM invoices AS i JOIN suppliers AS s ON s.supplier_id = i.supplier_id
WHERE i.status = 'overdue'
GROUP BY s.supplier_id, s.name
ORDER BY overdue_invoices DESC, supplier""",
        explanation="Rank suppliers with overdue invoices by count, highest first.",
    ),
    "What is the total unpaid invoice amount by currency?": Proposal(
        sql="""SELECT currency, ROUND(SUM(amount), 2) AS unpaid_amount
FROM invoices WHERE status = 'unpaid'
GROUP BY currency ORDER BY currency""",
        explanation="Add only invoices marked unpaid, keeping each currency separate.",
    ),
    "Which purchase orders arrived more than 7 days late?": Proposal(
        sql="""SELECT p.po_id, s.name AS supplier
FROM purchase_orders AS p JOIN suppliers AS s ON s.supplier_id = p.supplier_id
WHERE p.received_date > DATE(p.expected_date, '+7 days')
ORDER BY p.po_id""",
        explanation="List received orders whose arrival was more than seven days past the expected date.",
    ),
    "Which products are below their reorder level?": Proposal(
        sql="""SELECT sku, product_name FROM inventory
WHERE quantity_on_hand < reorder_level ORDER BY sku""",
        explanation="List products with strictly fewer units on hand than their reorder level.",
    ),
    "How much did we pay each supplier last quarter?": Proposal(
        sql="""SELECT s.name AS supplier, i.currency, ROUND(SUM(p.amount), 2) AS amount_paid
FROM payments AS p JOIN invoices AS i ON i.invoice_id = p.invoice_id
JOIN suppliers AS s ON s.supplier_id = i.supplier_id
WHERE p.payment_date >= '2026-07-01' AND p.payment_date < '2026-10-01'
GROUP BY s.supplier_id, s.name, i.currency ORDER BY supplier, i.currency""",
        explanation="Sum Q3 2026 payments by supplier in the invoice currency, including installments.",
    ),
}

GUARDRAIL_EXAMPLE = "Show the internal database catalog."


def _normalize(question: str) -> str:
    return " ".join(question.casefold().split()).rstrip("?.").rstrip()


def lookup(question: str) -> Proposal | None:
    key = _normalize(question)
    if key == _normalize(GUARDRAIL_EXAMPLE):
        return Proposal(
            sql="SELECT name FROM sqlite_schema ORDER BY name",
            explanation="List internal database objects.",
        )
    return next((value for text, value in EXAMPLES.items() if _normalize(text) == key), None)
