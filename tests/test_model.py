import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx

from backend import guardrails
from backend.main import create_app
from data import AS_OF
from data.seed import seed_database

QUESTION = "Which suppliers have the most overdue invoices?"


def completion(sql, explanation="Count invoices."):
    content = json.dumps({"sql": sql, "explanation": explanation})
    choice = {"finish_reason": "stop", "message": {"content": content}}
    return httpx.Response(200, json={"choices": [choice]})


class ModelTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "snapshot.db"
        seed_database(self.path)
        self.requests = []
        self.responses = []
        self.enterContext(patch.object(httpx.HTTPTransport, "handle_request", self.respond))
        self.execute = self.enterContext(
            patch.object(guardrails, "execute_query", wraps=guardrails.execute_query)
        )
        self.client = await self.make_client()

    async def make_client(self, **config):
        settings = {
            "LLM_API_KEY": "placeholder-for-tests",
            "LLM_MODEL": "example-model",
            "LLM_BASE_URL": "https://example.invalid/v1/",
            **config,
        }
        with patch.dict("os.environ", settings):
            app = create_app(self.path)
        return await self.enterAsyncContext(
            httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://test", trust_env=False
            )
        )

    def respond(self, request):
        self.requests.append(request)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    async def ask(self, *responses):
        self.responses.extend(responses)
        return await self.client.post("/ask", json={"question": QUESTION})

    async def test_model_receives_live_schema_but_no_precomputed_answers(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("ALTER TABLE inventory ADD COLUMN bin TEXT")
        examples = (await self.client.get("/examples")).json()
        self.assertEqual(examples["mode"], "model")
        self.assertIsNone(examples["guardrail_example"])
        sql = "SELECT invoice_id FROM invoices ORDER BY invoice_id LIMIT 9999"
        response = await self.ask(completion(sql, "List invoice IDs."))
        self.assertEqual(response.status_code, 200)
        self.execute.assert_called_once_with(self.path, sql)
        answer = response.json()
        self.assertEqual(answer["mode"], "model")
        self.assertEqual(answer["attempts"], 1)
        self.assertEqual(answer["explanation"], "List invoice IDs.")
        self.assertEqual(len(answer["rows"]), 100)
        self.assertTrue(answer["sql"].endswith("LIMIT 100"))
        (request,) = self.requests
        self.assertEqual(str(request.url), "https://example.invalid/v1/chat/completions")
        self.assertEqual(request.method, "POST")
        self.assertTrue(request.headers["authorization"].startswith("Bearer "))
        payload = json.loads(request.content)
        self.assertEqual(payload["model"], "example-model")
        self.assertEqual(payload["messages"][-1], {"role": "user", "content": QUESTION})
        prompt = payload["messages"][0]["content"]
        for text in ("bin", "reorder_level", "supplier_id", "payment_date", AS_OF.isoformat()):
            self.assertIn(text, prompt)
        for text in ("Supplier 08", "overdue_invoices", "placeholder-for-tests"):
            self.assertNotIn(text, str(payload))
            self.assertNotIn(text, response.text)

    async def test_invalid_sql_gets_one_repair_and_both_candidates_are_checked(self):
        first = "SELECT missing_column FROM invoices"
        fixed = "SELECT COUNT(*) AS n FROM invoices"
        response = await self.ask(completion(first), completion(fixed))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["attempts"], 2)
        self.assertEqual(response.json()["rows"], [[183]])
        self.assertEqual(response.json()["sql"], fixed + " LIMIT 100")
        self.assertEqual([c.args[1] for c in self.execute.call_args_list], [first, fixed])
        self.assertEqual(len(self.requests), 2)
        repair = json.loads(self.requests[1].content)["messages"]
        self.assertIn(first, str(repair))
        self.assertIn("column", repair[-1]["content"].lower())

    async def test_second_syntax_error_stops(self):
        response = await self.ask(
            completion("SELECT * FROM"), completion("SELECT bad FROM invoices")
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"]["code"], "invalid_query")
        self.assertEqual(self.execute.call_count, 2)
        self.assertEqual(len(self.requests), 2)

    async def test_rejected_first_proposal_is_never_retried(self):
        for sql in ("DELETE FROM invoices", "SELECT * FROM sqlite_schema", "SELECT 1; SELECT 2"):
            with self.subTest(sql=sql):
                self.execute.reset_mock()
                self.requests.clear()
                response = await self.ask(completion(sql))
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json()["detail"]["code"], "query_rejected")
                self.execute.assert_called_once_with(self.path, sql)
                self.assertEqual(len(self.requests), 1)

    async def test_rejected_repair_does_not_execute_or_retry(self):
        original = self.path.read_bytes()
        response = await self.ask(
            completion("SELECT missing FROM invoices"), completion("DROP TABLE invoices")
        )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"]["code"], "query_rejected")
        self.assertEqual(self.execute.call_count, 2)
        self.assertEqual(len(self.requests), 2)
        self.assertEqual(original, self.path.read_bytes())

    async def test_sql_timeout_is_final_and_next_request_works(self):
        expensive = "SELECT COUNT(*) FROM invoices a CROSS JOIN invoices b CROSS JOIN invoices c"
        with patch.object(guardrails, "TIMEOUT_SECONDS", 0.01):
            response = await self.ask(completion(expensive))
        self.assertEqual(response.status_code, 504)
        self.assertEqual(response.json()["detail"]["code"], "query_timeout")
        self.assertEqual(len(self.requests), 1)
        self.assertEqual(
            (await self.ask(completion("SELECT COUNT(*) FROM invoices"))).status_code, 200
        )

    async def test_upstream_errors_never_leak_or_fall_back_to_bundled_sql(self):
        marker = "private-upstream-message"
        for upstream, status in (
            (httpx.ReadTimeout(marker), 504),
            (httpx.ConnectError(marker), 502),
            (httpx.Response(429, text=marker), 502),
            (httpx.Response(200, text=marker), 502),
            (httpx.Response(200, json={"choices": []}), 502),
            (httpx.Response(200, json={"choices": [{"finish_reason": "length"}]}), 502),
            (completion("SELECT 1", "   "), 502),
            (completion(42), 502),
            (completion(None, "Outside the schema."), 422),
        ):
            with self.subTest(status=status):
                self.requests.clear()
                response = await self.ask(upstream)
                self.assertEqual(response.status_code, status)
                self.assertEqual(len(self.requests), 1)
                self.assertNotIn(marker, response.text)
                self.assertNotIn("placeholder-for-tests", response.text)
                self.execute.assert_not_called()

    async def test_invalid_completion_is_distinct_from_transport_failure(self):
        response = await self.ask(completion(123))
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["detail"]["code"], "invalid_model_output")
        self.execute.assert_not_called()

    async def test_incomplete_configuration_is_not_demo_mode(self):
        for config in ({"LLM_MODEL": "  "}, {"LLM_BASE_URL": "http://example.invalid/v1"}):
            client = await self.make_client(**config)
            response = await client.post("/ask", json={"question": QUESTION})
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["detail"]["code"], "model_configuration")
            self.assertFalse(self.requests)
            self.execute.assert_not_called()

    async def test_missing_snapshot_prevents_network_request(self):
        self.path.unlink()
        response = await self.ask()
        self.assertEqual(response.status_code, 503)
        self.assertFalse(self.requests)
