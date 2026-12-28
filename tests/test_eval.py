import io
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from backend import demo
from backend.model import ChatModel, InvalidModelOutput, ModelUnavailable
from backend.questions import Proposal
from data.seed import seed_database
from eval.run import evaluate, load_cases, mismatch

MOCK_SETTINGS = {
    "LLM_API_KEY": "placeholder",
    "LLM_MODEL": "test",
    "LLM_BASE_URL": "https://example.invalid/v1",
}


class ResultTests(unittest.TestCase):
    def setUp(self):
        self.cases = load_cases()

    def test_compares_values_even_if_aliases_columns_or_unranked_rows_change_order(self):
        target = self.cases[1].expected
        actual = [[value, code] for code, value in reversed(target.rows)]
        self.assertIsNone(mismatch(target, ["sum", "code"], actual))
        actual[0][0] += 0.01
        self.assertIn("missing", mismatch(target, ["sum", "code"], actual))

    def test_preserves_duplicates_and_checks_the_full_shape(self):
        target = self.cases[2].expected
        rows = target.rows.copy()
        rows[-1] = rows[0]
        self.assertIn("missing", mismatch(target, target.columns, rows))
        self.assertIn("rows", mismatch(target, target.columns, rows[:-1]))
        self.assertIn("columns", mismatch(target, ["po_id"], rows))
        self.assertIn("width", mismatch(target, target.columns, [[]] + rows[1:]))

    def test_rank_checks_preserve_ties_and_top_five_order(self):
        counts = self.cases[0].expected
        tied = counts.rows.copy()
        tied[2], tied[3] = tied[3], tied[2]
        self.assertIsNone(mismatch(counts, counts.columns, tied))
        for target in (counts, self.cases[17].expected):
            self.assertIn("order", mismatch(target, target.columns, target.rows[::-1]))


class EvaluationTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "evaluation.db"
        seed_database(self.path)

    async def run_report(self, mode):
        with redirect_stdout(io.StringIO()) as output:
            status = await evaluate(mode, self.path)
        return status, output.getvalue()

    async def test_demo_always_runs_offline_even_with_model_settings(self):
        with (
            patch.dict("os.environ", {"LLM_API_KEY": "placeholder", "LLM_MODEL": "example"}),
            patch("socket.socket.connect", side_effect=AssertionError("unexpected network")),
        ):
            status, report = await self.run_report("demo")
        self.assertEqual(status, 0)
        self.assertIn("Demo SQL result accuracy", report)
        self.assertIn("20/20 (100.0%)", report)
        self.assertIn("Model accuracy was not measured", report)
        self.assertEqual(report.count("PASS"), 20)

    async def test_reports_each_failed_id_and_reason_and_keeps_scoring(self):
        cases = load_cases()
        errors = {
            cases[1].question: Proposal(sql="SELECT 'USD', 0", explanation="Incorrect totals."),
            cases[9].question: Proposal(sql="SELECT 49", explanation="Incorrect count."),
            cases[15].question: Proposal(sql="SELECT * FROM sqlite_schema", explanation="Blocked."),
        }
        with patch.dict(demo.EXAMPLES, errors):
            status, report = await self.run_report("demo")
        self.assertEqual(status, 1)
        self.assertIn("17/20 (85.0%)", report)
        self.assertRegex(report, r"q02 FAIL .*rows")
        self.assertRegex(report, r"q10 FAIL .*missing")
        self.assertRegex(report, r"q16 FAIL .*query_rejected")
        self.assertIn("q20 PASS", report)

    async def test_model_without_configuration_never_scores_offline_answers(self):
        for key in ("", "placeholder"):
            with patch.dict("os.environ", {"LLM_API_KEY": key, "LLM_MODEL": ""}):
                status, report = await self.run_report("model")
                self.assertEqual(status, 2)
                self.assertIn("No score", report)
                self.assertNotIn("%", report)
                self.assertNotIn("PASS", report)

    async def test_missing_snapshot_does_not_count_as_twenty_wrong_answers(self):
        self.path.unlink()
        status, report = await self.run_report("demo")
        self.assertEqual(status, 2)
        self.assertIn("No score", report)
        self.assertNotIn("%", report)

    async def test_provider_outage_reports_each_failure_without_a_model_score(self):
        with (
            patch.dict("os.environ", MOCK_SETTINGS),
            patch.object(ChatModel, "generate", side_effect=ModelUnavailable) as generate,
            patch.object(demo, "lookup", side_effect=AssertionError("unexpected fallback")),
        ):
            status, report = await self.run_report("model")
        self.assertEqual(generate.call_count, 20)
        self.assertEqual(report.count("FAIL HTTP 502 model_unavailable"), 20)
        self.assertEqual(status, 2)
        self.assertIn("No score", report)
        self.assertNotIn("%", report)

    async def test_model_score_separates_first_attempts_from_repairs(self):
        cases = load_cases()

        def propose(question, tables, repair):
            sql = None
            if question == cases[0].question:
                raise InvalidModelOutput
            if question == cases[9].question:
                sql = "SELECT count(*) FROM purchase_orders WHERE expected_date >= received_date"
            if question == cases[18].question:
                sql = (
                    "SELECT count(*) FROM inventory WHERE quantity_on_hand = reorder_level"
                    if repair
                    else "SELECT bad_column FROM inventory"
                )
            return Proposal(sql=sql, explanation="Simulated response.")

        with (
            patch.dict("os.environ", MOCK_SETTINGS),
            patch.object(ChatModel, "generate", side_effect=propose) as generate,
            patch.object(demo, "lookup", side_effect=AssertionError("unexpected fallback")),
        ):
            status, report = await self.run_report("model")
        self.assertEqual(generate.call_count, 21)
        self.assertEqual(status, 1)
        self.assertIn("q01 FAIL HTTP 502 invalid_model_output", report)
        self.assertEqual(report.count("unsupported_question"), 17)
        self.assertIn("Model first-attempt result accuracy = 1/20", report)
        self.assertIn("Model end-to-end result accuracy = 2/20", report)
        self.assertNotIn("Demo SQL result accuracy", report)
