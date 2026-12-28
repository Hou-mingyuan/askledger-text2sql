import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient

from backend import guardrails
from backend.main import create_app
from data import AS_OF
from data.seed import seed_database

QUESTIONS = json.loads(
    (Path(__file__).parents[1] / "eval" / "questions.json").read_text(encoding="utf-8")
)["questions"]


class AskTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "test.db"
        seed_database(self.path)
        with patch.dict("os.environ", {"LLM_API_KEY": ""}):
            app = create_app(self.path)
        self.client = await self.enterAsyncContext(
            AsyncClient(
                transport=ASGITransport(app=app),
                base_url="http://test",
                trust_env=False,
            )
        )

    async def ask(self, question):
        return await self.client.post("/ask", json={"question": question})

    async def test_each_demo_example_executes_once_through_guardrails_offline(self):
        original = self.path.read_bytes()
        with (
            patch(
                "socket.socket.connect",
                side_effect=AssertionError("unexpected network"),
            ),
            patch.object(guardrails, "execute_query", wraps=guardrails.execute_query) as execute,
        ):
            examples = (await self.client.get("/examples")).json()
            self.assertEqual(examples["mode"], "demo")
            self.assertCountEqual(examples["questions"], [q["question"] for q in QUESTIONS])
            for case in QUESTIONS:
                question = case["question"]
                with self.subTest(question=question):
                    execute.reset_mock()
                    response = await self.ask(question)
                    self.assertEqual(response.status_code, 200, response.text)
                    answer = response.json()
                    execute.assert_called_once()
                    self.assertEqual(execute.call_args.args[0], self.path)
                    self.assertEqual(answer["mode"], "demo")
                    self.assertEqual(answer["attempts"], 1)
                    self.assertEqual(answer["as_of"], AS_OF.isoformat())
                    self.assertTrue(answer["explanation"])
                    self.assertIn("LIMIT", answer["sql"].upper())
                    self.assertEqual(answer["columns"], case["expected"]["columns"])
                    self.assertEqual(answer["rows"], case["expected"]["rows"])
                    self.assertLessEqual(len(answer["rows"]), guardrails.MAX_ROWS)
        self.assertEqual(self.path.read_bytes(), original)

    async def test_normalized_example_returns_the_executed_sql(self):
        response = await self.ask("   WHICH suppliers have  the most overdue invoices  ")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["columns"], ["supplier", "overdue_invoices"])
        self.assertEqual(body["rows"][0], ["Supplier 08 Packaging", 7])
        self.assertEqual(len(body["rows"]), 10)
        checked = guardrails.execute_query(self.path, body["sql"])
        self.assertEqual(body["rows"], list(map(list, checked.rows)))
        self.assertEqual(body["sql"], checked.sql)

    async def test_guardrail_example_is_rejected_by_the_real_table_policy(self):
        examples = (await self.client.get("/examples")).json()
        with patch.object(guardrails, "execute_query", wraps=guardrails.execute_query) as execute:
            response = await self.ask(examples["guardrail_example"])
            execute.assert_called_once()
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"]["code"], "query_rejected")
        self.assertIn("five synthetic tables", response.json()["detail"]["message"])

    async def test_demo_never_treats_arbitrary_input_as_sql(self):
        with patch.object(guardrails, "execute_query") as execute:
            for question in (
                "SELECT * FROM suppliers",
                "Tell me a joke",
                "List invoices",
            ):
                response = await self.ask(question)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["detail"]["code"], "demo_question_unknown")
            execute.assert_not_called()

    async def test_invalid_payload_cannot_select_provider_or_supply_sql(self):
        for body in (
            {},
            {"question": "   "},
            {"question": 5},
            {"question": "x" * 501},
            {"question": QUESTIONS[0]["question"], "sql": "SELECT 1"},
            {"question": QUESTIONS[0]["question"], "mode": "model"},
        ):
            with self.subTest(fields=list(body)):
                response = await self.client.post("/ask", json=body)
                self.assertEqual(response.status_code, 422)
                self.assertNotIn("SELECT 1", response.text)

    async def test_missing_snapshot_is_unavailable(self):
        self.path.unlink()
        response = await self.ask(QUESTIONS[0]["question"])
        self.assertEqual(response.status_code, 503)
        self.assertFalse(self.path.exists())
