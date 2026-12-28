import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from data import AS_OF, TABLES
from data.seed import seed_database


class SeedTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.path = root / "askledger.db"
        seed_database(self.path)
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)

    def test_reproducible_five_table_snapshot(self):
        other = self.path.with_name("second.db")
        seed_database(other)
        copy = sqlite3.connect(other)
        self.addCleanup(copy.close)
        self.assertEqual(list(self.db.iterdump()), list(copy.iterdump()))
        tables = self.db.execute("SELECT name FROM sqlite_schema WHERE type = 'table'")
        self.assertEqual({name for (name,) in tables}, set(TABLES))
        self.assertEqual(len(TABLES), 5)
        counts = {
            name: self.db.execute(f"SELECT count(*) FROM {name}").fetchone()[0] for name in TABLES
        }
        self.assertEqual(
            counts,
            {
                "suppliers": 12,
                "purchase_orders": 216,
                "invoices": 183,
                "payments": 185,
                "inventory": 60,
            },
        )
        self.assertEqual(list(self.db.execute("PRAGMA foreign_key_check")), [])
        self.assertEqual(self.db.execute("PRAGMA integrity_check").fetchone(), ("ok",))

    def test_existing_file_is_preserved(self):
        existing = self.path.with_name("existing.db")
        existing.write_bytes(b"leave this file alone")
        with self.assertRaises(FileExistsError):
            seed_database(existing)
        self.assertEqual(existing.read_bytes(), b"leave this file alone")

    def test_failed_seed_leaves_no_partial_snapshot(self):
        output = self.path.with_name("partial.db")
        with (
            patch("data.seed._seed_inventory", side_effect=sqlite3.IntegrityError),
            self.assertRaises(sqlite3.IntegrityError),
        ):
            seed_database(output)
        self.assertFalse(output.exists())

    def test_invoices_match_received_orders_and_supplier_terms(self):
        invalid = self.db.execute(
            """
            SELECT po.po_id FROM purchase_orders po
            JOIN suppliers s USING (supplier_id)
            LEFT JOIN invoices i USING (po_id)
            WHERE s.created_at > po.order_date OR po.order_date > :today
               OR po.expected_date <= po.order_date OR po.received_date < po.order_date
               OR (po.status = 'received') != (po.received_date IS NOT NULL)
               OR (po.status = 'received') != (i.invoice_id IS NOT NULL)
               OR po.supplier_id != i.supplier_id OR po.currency != i.currency
               OR po.total_amount != i.amount OR po.received_date > i.issue_date
               OR i.issue_date > :today
               OR date(i.issue_date, '+' || s.payment_terms_days || ' days') != i.due_date
        """,
            {"today": AS_OF.isoformat()},
        )
        self.assertEqual(list(invalid), [])

    def test_payments_reconcile_in_cents_and_statuses_match_the_snapshot(self):
        rows = self.db.execute("""
            SELECT i.status, i.due_date, i.amount, coalesce(sum(p.amount), 0),
                   i.issue_date, min(p.payment_date), max(p.payment_date)
            FROM invoices i LEFT JOIN payments p USING (invoice_id)
            GROUP BY i.invoice_id
        """)
        statuses = set()
        for status, due, amount, paid, issued, first, last in rows:
            statuses.add(status)
            cents, settled = round(amount * 100), round(paid * 100)
            self.assertGreater(cents, 0)
            self.assertTrue(0 <= settled <= cents)
            self.assertEqual(status == "paid", settled == cents)
            self.assertEqual(status == "partially_paid", 0 < settled < cents)
            if status in {"overdue", "unpaid", "partially_paid"}:
                self.assertEqual(status == "overdue", due < AS_OF.isoformat())
            if settled:
                self.assertLessEqual(issued, first)
                self.assertLessEqual(last, AS_OF.isoformat())
        self.assertEqual(statuses, {"unpaid", "paid", "partially_paid", "disputed", "overdue"})

    def test_examples_cover_date_and_quantity_boundaries(self):
        for comparison in ("<", "=", ">"):
            with self.subTest(comparison=comparison):
                stock = f"SELECT 1 FROM inventory WHERE quantity_on_hand {comparison} reorder_level"
                orders = (
                    "SELECT 1 FROM purchase_orders "
                    f"WHERE received_date {comparison} date(expected_date, '+7 days')"
                )
                self.assertIsNotNone(self.db.execute(stock).fetchone())
                self.assertIsNotNone(self.db.execute(orders).fetchone())
        previous = self.db.execute("""
            SELECT 1 FROM payments WHERE payment_date >= '2026-07-01' AND payment_date < '2026-10-01'
        """)
        self.assertIsNotNone(previous.fetchone())
