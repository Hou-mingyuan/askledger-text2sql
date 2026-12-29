import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from httpx import ASGITransport, AsyncClient

from backend.main import create_app
from data.seed import seed_database


class WebAppTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.db = root / "askledger.db"
        self.dist = root / "dist"
        self.dist.mkdir()

    async def test_requires_an_index_when_serving_the_ui(self):
        with self.assertRaises(FileNotFoundError):
            create_app(self.db, demo_only=True, frontend=self.dist)

    async def test_serves_only_the_bundle_alongside_the_live_api(self):
        seed_database(self.db)
        (self.dist / "index.html").write_text("<title>AskLedger</title>", encoding="utf-8")
        (self.dist / "assets").mkdir()
        (self.dist / "assets/app.js").write_text("export {}", encoding="utf-8")
        app = create_app(self.db, demo_only=True, frontend=self.dist)
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            self.assertIn("<title>AskLedger", (await client.get("/")).text)
            self.assertEqual((await client.get("/assets/app.js")).text, "export {}")
            self.assertEqual((await client.get("/askledger.db")).status_code, 404)
            self.assertEqual((await client.get("/assets/missing.js")).status_code, 404)
            self.assertEqual((await client.get("/health")).json()["status"], "ok")
            self.assertEqual(len((await client.get("/schema")).json()["tables"]), 5)
            examples = (await client.get("/examples")).json()
            reply = await client.post("/ask", json={"question": examples["questions"][0]})
            self.assertEqual(reply.json()["mode"], "demo")
            blocked = await client.post("/ask", json={"question": examples["guardrail_example"]})
            self.assertEqual(blocked.status_code, 422)
            self.assertEqual(blocked.json()["detail"]["code"], "query_rejected")
