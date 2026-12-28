import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from data import AS_OF, TABLES
from data.seed import seed_database
from eval.reference import reference_rows


class ReferenceTests(unittest.TestCase):
    def test_every_expected_row_matches_an_independent_calculation(self):
        fixture = json.loads(
            (Path(__file__).parents[1] / "eval" / "questions.json").read_text(encoding="utf-8")
        )
        self.assertEqual(fixture["as_of"], AS_OF.isoformat())
        questions = fixture["questions"]
        self.assertEqual([q["id"] for q in questions], [f"q{n:02}" for n in range(1, 21)])
        self.assertEqual(len({q["question"] for q in questions}), 20)
        with TemporaryDirectory() as folder:
            path = Path(folder) / "reference.db"
            seed_database(path)
            rows = reference_rows(path)
        for question in questions:
            with self.subTest(question=question["id"]):
                self.assertTrue(set(question["tables"]) <= set(TABLES))
                expected = question["expected"]
                self.assertTrue(expected["rows"])
                self.assertEqual(expected["rows"], rows[question["id"]])
                for row in expected["rows"]:
                    self.assertEqual(len(row), len(expected["columns"]))
