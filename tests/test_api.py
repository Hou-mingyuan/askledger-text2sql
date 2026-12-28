import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from httpx import ASGITransport, AsyncClient

from backend.main import create_app
from data import AS_OF, TABLES
from data.seed import seed_database


class ApiTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.path = root / "snapshot #1.db"
        transport = ASGITransport(app=create_app(self.path))
        self.client = await self.enterAsyncContext(
            AsyncClient(transport=transport, base_url="http://testserver", trust_env=False)
        )

    async def test_health_reports_the_snapshot_without_a_key(self):
        seed_database(self.path)
        response = await self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "as_of": AS_OF.isoformat()})

    async def test_schema_reads_live_columns_and_ignores_other_tables(self):
        seed_database(self.path)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE outside_policy (id INTEGER)")
            db.execute("ALTER TABLE suppliers ADD COLUMN region TEXT")
        response = await self.client.get("/schema")
        self.assertEqual(response.status_code, 200)
        schema = response.json()
        self.assertEqual(schema["as_of"], AS_OF.isoformat())
        self.assertEqual(set(schema["tables"]), set(TABLES))
        self.assertEqual(schema["tables"]["suppliers"]["region"], "TEXT")
        self.assertEqual(schema["tables"]["invoices"]["amount"], "REAL")
        self.assertNotIn("outside_policy", response.text)
        self.assertNotIn("Supplier 01", response.text)

    async def test_missing_database_is_never_created_by_a_request(self):
        await self.assert_unavailable()
        self.assertFalse(self.path.exists())

    async def test_locked_snapshot_recovers_after_release(self):
        seed_database(self.path)
        with closing(sqlite3.connect(self.path)) as writer:
            writer.execute("BEGIN EXCLUSIVE")
            await self.assert_unavailable()
        self.assertEqual((await self.client.get("/health")).status_code, 200)

    async def test_incomplete_or_unreadable_snapshot_is_unavailable(self):
        self.path.touch()
        await self.assert_unavailable()
        self.path.write_bytes(b"invalid snapshot")
        await self.assert_unavailable()

    async def assert_unavailable(self):
        for endpoint in ("/health", "/schema"):
            with self.subTest(endpoint=endpoint):
                response = await self.client.get(endpoint)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), {"detail": "Synthetic database unavailable"})
