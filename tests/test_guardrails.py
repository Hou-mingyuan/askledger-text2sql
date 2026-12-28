import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import patch

from backend.database import read_only
from backend.guardrails import (
    MAX_ROWS,
    InvalidQuery,
    QueryRejected,
    QueryTimeout,
    execute_query,
)
from data.seed import seed_database


class GuardrailTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(cls.enterClassContext(TemporaryDirectory()))
        cls.path = root / "test.db"
        seed_database(cls.path)
        with closing(sqlite3.connect(cls.path)) as db, db:
            db.execute("CREATE TABLE outside_policy (id INTEGER)")
            db.execute("INSERT INTO outside_policy VALUES (1)")

    def query(self, sql):
        return execute_query(self.path, sql)

    def assert_blocked(self, *queries):
        for sql in queries:
            with self.subTest(sql=sql[:70]), self.assertRaises(QueryRejected):
                self.query(sql)

    def test_single_select_allows_aggregates_joins_and_quoted_text(self):
        result = self.query("""
            SELECT s.name, COUNT(*) AS n, 'text; -- /* */' AS note
            FROM suppliers AS s JOIN invoices AS i ON s.supplier_id = i.supplier_id
            WHERE i.status = 'overdue' GROUP BY s.supplier_id ORDER BY n DESC LIMIT 1;
        """)
        self.assertEqual(result.columns, ["name", "n", "note"])
        self.assertEqual(result.rows, [("Supplier 08 Packaging", 7, "text; -- /* */")])
        with read_only(self.path) as db:
            self.assertEqual(result.rows, db.execute(result.sql).fetchall())

    def test_only_select_statements(self):
        self.assert_blocked(
            "PRAGMA table_info(invoices)", "VALUES (1)", "BEGIN", "EXPLAIN SELECT 1"
        )

    def test_reject_ddl(self):
        self.assert_blocked(
            "DROP TABLE invoices",
            "CREATE TABLE sample(id INTEGER)",
            "ALTER TABLE suppliers ADD COLUMN region TEXT",
            "SELECT * INTO sample FROM suppliers",
        )

    def test_reject_dml(self):
        self.assert_blocked(
            "DELETE FROM invoices",
            "UpDaTe payments SET amount = 0",
            "INSERT INTO suppliers(name) VALUES ('Demo')",
            "WITH q AS (SELECT 1) DELETE FROM inventory",
        )

    def test_reject_multiple_statements(self):
        self.assert_blocked(
            "SELECT 1; SELECT 2",
            "SELECT * FROM suppliers; DELETE FROM suppliers",
            "; SELECT * FROM invoices",
            "SELECT 1;;",
        )

    def test_reject_sql_comments(self):
        self.assert_blocked(
            "SELECT * FROM suppliers -- note",
            "SELECT /**/ 1",
            "/* note */ SELECT 1",
            "SELECT * FROM suppliers; -- note\nSELECT 2",
        )

    def test_table_allowlist_including_joins_and_subqueries(self):
        self.assert_blocked(
            "SELECT * FROM outside_policy",
            "SELECT * FROM sqlite_schema",
            "SELECT * FROM suppliers s JOIN outside_policy x ON x.id = s.supplier_id",
            "SELECT name FROM suppliers WHERE supplier_id IN (SELECT id FROM outside_policy)",
            "SELECT * FROM other.invoices",
            "SELECT COUNT(*) FROM MAIN.OUTSIDE_POLICY",
            "SELECT * FROM pragma_table_info('inventory')",
        )

    def test_count_accepts_mixed_case_and_qualified_table_names(self):
        for table in ('main."SUPPLIERS"', "SuPpLiErS", "MAIN.[SUPPLIERS]"):
            with self.subTest(table=table):
                self.assertEqual(self.query(f"SELECT COUNT(*) FROM {table}").rows, [(12,)])

    def test_sqlite_rechecks_table_policy_at_execution(self):
        with patch(
            "backend.guardrails._validate", return_value="SELECT * FROM outside_policy LIMIT 1"
        ):
            self.assert_blocked("SELECT 1")

    def test_sqlite_connection_is_read_only(self):
        with read_only(self.path) as db:
            self.assertEqual(db.execute("PRAGMA query_only").fetchone(), (1,))
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM suppliers")
            db.execute("PRAGMA query_only = OFF")
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM suppliers")
        self.assertEqual(self.query("SELECT count(*) FROM suppliers").rows, [(12,)])

    def test_function_allowlist(self):
        self.assert_blocked("SELECT sqlite_version()", "SELECT randomblob(4)")
        self.assertGreater(
            self.query("SELECT round(sum(quantity_on_hand), 2) FROM inventory").rows[0][0], 0
        )

    def test_sku_prefix_grouping_supports_both_sqlite_spellings(self):
        for function in ("substr", "substring"):
            with self.subTest(function=function):
                result = self.query(
                    f"SELECT {function}(sku, 1, 3), count(*) FROM inventory GROUP BY 1 ORDER BY 1"
                )
                self.assertEqual(result.rows, [("ELE", 20), ("HAR", 20), ("PAC", 20)])

    def test_results_are_json_compatible(self):
        self.assert_blocked("SELECT 1e999 AS amount", "SELECT CAST(sku AS BLOB) FROM inventory")
        self.assertEqual(self.query("SELECT NULL AS received_date").rows, [(None,)])

    def test_force_limit_on_unbounded_and_nested_queries(self):
        for sql in (
            "SELECT * FROM invoices;",
            "SELECT * FROM (SELECT * FROM invoices LIMIT 150) AS i",
        ):
            result = self.query(sql)
            self.assertTrue(result.sql.endswith(f"LIMIT {MAX_ROWS}"), result.sql)
            self.assertEqual(len(result.rows), MAX_ROWS)

    def test_clamp_limit_and_preserve_smaller_requests(self):
        self.assertEqual(len(self.query("SELECT * FROM invoices LIMIT 5000").rows), MAX_ROWS)
        self.assertEqual(len(self.query("SELECT * FROM invoices LIMIT 0").rows), 0)
        page = self.query("SELECT invoice_id FROM invoices ORDER BY invoice_id LIMIT 2 OFFSET 3")
        self.assertEqual(page.rows, [(4,), (5,)])
        self.assertTrue(page.sql.endswith("LIMIT 2 OFFSET 3"))

    def test_row_cap_preserves_sqlite_casts_and_results(self):
        queries = (
            (
                "SELECT CAST(issue_date AS DATE) AS period, COUNT(*) FROM invoices "
                "GROUP BY 1 ORDER BY 1"
            ),
            (
                "SELECT sku, CAST(quantity_on_hand AS NUMERIC) / reorder_level AS coverage "
                "FROM inventory ORDER BY sku LIMIT 4"
            ),
        )
        with read_only(self.path) as db:
            for sql in queries:
                with self.subTest(sql=sql):
                    expected = db.execute(sql).fetchall()
                    actual = self.query(sql)
                    self.assertEqual(actual.rows, expected)
                    self.assertEqual(db.execute(actual.sql).fetchall(), expected)

    def test_row_cap_changes_only_the_outer_count(self):
        base = (
            "SELECT '€ LIMIT 5000' AS label, invoice_id "
            "FROM (SELECT invoice_id FROM invoices ORDER BY invoice_id LIMIT 150) AS i "
            "ORDER BY invoice_id"
        )
        for clause, bounded in (
            ("LIMIT 5000 OFFSET 3", f"LIMIT {MAX_ROWS} OFFSET 3"),
            ("LIMIT 3, 5000", f"LIMIT 3, {MAX_ROWS}"),
        ):
            with self.subTest(clause=clause):
                result = self.query(f"  {base} {clause}; ")
                self.assertEqual(result.sql, f"{base} {bounded}")
                self.assertEqual(len(result.rows), MAX_ROWS)
                self.assertEqual(result.rows[0], ("€ LIMIT 5000", 4))
                self.assertEqual(result.rows[-1][1], 3 + MAX_ROWS)

    def test_reject_negative_or_computed_limits(self):
        self.assert_blocked(
            "SELECT * FROM invoices LIMIT -1",
            "SELECT * FROM invoices LIMIT 2 + 1",
            "SELECT * FROM invoices LIMIT '10'",
            "SELECT * FROM invoices LIMIT ?",
        )

    def test_timeout_interrupts_real_query_and_next_query_works(self):
        sql = """SELECT COUNT(*) FROM invoices a CROSS JOIN invoices b
                 CROSS JOIN invoices c CROSS JOIN invoices d"""
        with patch("backend.guardrails.TIMEOUT_SECONDS", 0.02):
            started = monotonic()
            with self.assertRaises(QueryTimeout):
                self.query(sql)
            self.assertLess(monotonic() - started, 2.0)
        self.assertEqual(self.query("SELECT count(*) FROM invoices").rows, [(183,)])

    def test_invalid_input_and_query_errors_are_distinct_from_policy(self):
        for sql in ("", "  ", "SELECT * FROM", "SELECT unknown_column FROM invoices"):
            with self.subTest(sql=sql), self.assertRaises(InvalidQuery):
                self.query(sql)
        self.assert_blocked("SELECT 1\x00", "SELECT '" + "a" * 10000 + "'")
