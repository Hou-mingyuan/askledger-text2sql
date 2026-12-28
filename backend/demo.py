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
    "How many purchase orders are in each status?": Proposal(
        sql="""SELECT status, COUNT(*) AS orders FROM purchase_orders
GROUP BY status ORDER BY status""",
        explanation="Count purchase orders in each current status, including cancellations.",
    ),
    "How many suppliers are based in each country?": Proposal(
        sql="""SELECT country, COUNT(*) AS suppliers FROM suppliers
GROUP BY country ORDER BY country""",
        explanation="Count each supplier once under its country code.",
    ),
    "Which suppliers have payment terms of at least 45 days? Show their names and terms in days.": Proposal(
        sql="""SELECT name AS supplier, payment_terms_days FROM suppliers
WHERE payment_terms_days >= 45 ORDER BY supplier""",
        explanation="Include suppliers offering 45 days or more for payment.",
    ),
    "What is the total value of cancelled purchase orders by currency?": Proposal(
        sql="""SELECT currency, ROUND(SUM(total_amount), 2) AS cancelled_amount
FROM purchase_orders WHERE status = 'cancelled'
GROUP BY currency ORDER BY currency""",
        explanation="Total the original value of cancelled orders in each currency.",
    ),
    "How many received orders arrived on or before their expected date?": Proposal(
        sql="""SELECT COUNT(*) AS on_time_orders FROM purchase_orders
WHERE status = 'received' AND received_date <= expected_date""",
        explanation="Count orders received early or on the expected date.",
    ),
    "How many invoices are in each status?": Proposal(
        sql="""SELECT status, COUNT(*) AS invoices FROM invoices
GROUP BY status ORDER BY status""",
        explanation="Count invoices by their recorded status at the snapshot date.",
    ),
    "How many invoices have more than one payment?": Proposal(
        sql="""SELECT COUNT(*) AS split_invoices FROM (
  SELECT invoice_id FROM payments GROUP BY invoice_id HAVING COUNT(*) > 1
) AS split""",
        explanation="Count each invoice with multiple payment records once.",
    ),
    "What balance remains on each partially paid invoice? Show invoice ID, currency and balance.": Proposal(
        sql="""SELECT i.invoice_id, i.currency, ROUND(i.amount - SUM(p.amount), 2) AS balance
FROM invoices AS i JOIN payments AS p ON p.invoice_id = i.invoice_id
WHERE i.status = 'partially_paid'
GROUP BY i.invoice_id, i.currency, i.amount ORDER BY i.invoice_id""",
        explanation="Subtract all payments from the face value of each partially paid invoice.",
    ),
    "How much did we pay by payment method and invoice currency in 2026?": Proposal(
        sql="""SELECT p.method, i.currency, ROUND(SUM(p.amount), 2) AS amount_paid
FROM payments AS p JOIN invoices AS i ON i.invoice_id = p.invoice_id
WHERE p.payment_date >= '2026-01-01' AND p.payment_date < '2027-01-01'
GROUP BY p.method, i.currency ORDER BY p.method, i.currency""",
        explanation="Group payments made in 2026 by payment method and the related invoice currency.",
    ),
    "What was the average invoice amount in each currency in the first half of 2026? Use the issue date and round to cents.": Proposal(
        sql="""SELECT currency, ROUND(AVG(amount), 2) AS average_amount
FROM invoices WHERE issue_date >= '2026-01-01' AND issue_date < '2026-07-01'
GROUP BY currency ORDER BY currency""",
        explanation="Average invoices issued from January through June 2026 within each currency.",
    ),
    "How many units are on hand in each warehouse?": Proposal(
        sql="""SELECT warehouse, SUM(quantity_on_hand) AS units FROM inventory
GROUP BY warehouse ORDER BY warehouse""",
        explanation="Add units of every SKU stocked at each warehouse.",
    ),
    "What is the total inventory value by product category? Multiply units on hand by unit cost.": Proposal(
        sql="""SELECT category, ROUND(SUM(quantity_on_hand * unit_cost), 2) AS inventory_value
FROM inventory GROUP BY category ORDER BY category""",
        explanation="Multiply each SKU's stock by its unit cost, then add values by category.",
    ),
    "Which five SKUs have the largest shortages below their reorder levels? Show SKU and units short, breaking ties by SKU.": Proposal(
        sql="""SELECT sku, reorder_level - quantity_on_hand AS units_short
FROM inventory WHERE quantity_on_hand < reorder_level
ORDER BY units_short DESC, sku LIMIT 5""",
        explanation="Rank positive shortages from largest to smallest, using SKU order for ties.",
    ),
    "How many SKUs are exactly at their reorder level?": Proposal(
        sql="""SELECT COUNT(*) AS at_reorder_level FROM inventory
WHERE quantity_on_hand = reorder_level""",
        explanation="Count SKUs whose on-hand quantity equals the reorder threshold.",
    ),
    "Which suppliers have no overdue invoices? Show their names.": Proposal(
        sql="""SELECT s.name AS supplier FROM suppliers AS s
WHERE NOT EXISTS (
  SELECT 1 FROM invoices AS i WHERE i.supplier_id = s.supplier_id AND i.status = 'overdue'
) ORDER BY supplier""",
        explanation="List suppliers with zero invoices marked overdue.",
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
