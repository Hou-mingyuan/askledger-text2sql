"""Run all golden questions via FastAPI with python -m eval.run --mode demo."""

import argparse
import asyncio
from collections import Counter
from datetime import date
from itertools import permutations
from pathlib import Path
from typing import Literal

import httpx
from pydantic import BaseModel, Field

from backend.main import create_app
from backend.model import ChatModel, ModelConfigurationError
from data import AS_OF, database_path


class Expected(BaseModel):
    columns: list[str] = Field(min_length=1, max_length=3)
    rows: list[list[str | int | float]] = Field(min_length=1)
    order: Literal["any", "descending_count", "exact"] = "any"


class Case(BaseModel):
    id: str
    question: str = Field(min_length=1)
    expected: Expected


class Suite(BaseModel):
    as_of: date
    questions: list[Case]


def load_cases() -> list[Case]:
    suite = Suite.model_validate_json(Path(__file__).with_name("questions.json").read_bytes())
    if suite.as_of != AS_OF or [case.id for case in suite.questions] != [
        f"q{n:02}" for n in range(1, 21)
    ]:
        raise ValueError("Expected q01 through q20 for the current snapshot")
    return suite.questions


def mismatch(expected: Expected, columns: list[str], rows: list[list]) -> str | None:
    """Check one consistent column mapping for the entire result, including duplicate rows."""
    width = len(expected.columns)
    if len(columns) != width:
        return f"expected {width} columns, received {len(columns)}"
    if len(rows) != len(expected.rows):
        return f"expected {len(expected.rows)} rows, received {len(rows)}"
    if any(len(row) != width for row in rows):
        return "inconsistent result row width"

    wanted = Counter(map(tuple, expected.rows))
    best_missing = wanted
    for mapping in permutations(range(width)):
        aligned = [tuple(row[index] for index in mapping) for row in rows]
        missing = wanted - Counter(aligned)
        if missing:
            if missing.total() < best_missing.total():
                best_missing = missing
            continue
        if expected.order == "exact" and aligned != list(map(tuple, expected.rows)):
            return "wrong order for the ranked results"
        if expected.order == "descending_count":
            counts = [row[1] for row in aligned]
            if counts != sorted(counts, reverse=True):
                return "counts are out of descending order"
        return None
    return f"missing {best_missing.total()} expected row(s), including {next(iter(best_missing))}"


def failure(response: httpx.Response) -> tuple[str, bool]:
    """Distinguish a failed answer from a run interrupted by a service failure."""
    if response.status_code not in (422, 502, 503, 504):
        return f"HTTP {response.status_code} application error", True
    detail = response.json()["detail"]
    if isinstance(detail, str):
        return f"HTTP {response.status_code} {detail}", True
    code = detail["code"]
    interrupted = response.status_code >= 500 and code not in {
        "query_timeout",
        "invalid_model_output",
    }
    return f"HTTP {response.status_code} {code} - {detail['message']}", interrupted


async def evaluate(mode: Literal["demo", "model"], path: Path) -> int:
    cases = load_cases()
    if mode == "model":
        model = ChatModel.from_env()
        if model is None:
            print("No score. Model evaluation requires LLM_API_KEY. Demo was not used.")
            return 2
        try:
            model.endpoint()
        except ModelConfigurationError:
            print("No score. Check LLM_MODEL and LLM_BASE_URL.")
            return 2

    app = create_app(path, demo_only=mode == "demo")
    transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
    passed = 0
    first_pass = 0
    interruptions = 0
    async with httpx.AsyncClient(
        transport=transport, base_url="http://test", trust_env=False
    ) as client:
        health = await client.get("/health")
        if health.status_code != 200 or health.json()["as_of"] != AS_OF.isoformat():
            print("No score. Check the synthetic snapshot and run python -m data.seed if missing.")
            return 2
        if (await client.get("/examples")).json()["mode"] != mode:
            print("No score. The active provider differs from the requested mode.")
            return 2
        print(f"AskLedger {mode} | {AS_OF} | POST /ask | {len(cases)} questions")
        for case in cases:
            response = await client.post("/ask", json={"question": case.question})
            if response.status_code != 200:
                problem, interrupted = failure(response)
                interruptions += interrupted
            else:
                answer = response.json()
                if answer["mode"] != mode or answer["as_of"] != AS_OF.isoformat():
                    print(f"No score. Provider or snapshot changed at {case.id}.")
                    return 2
                problem = mismatch(case.expected, answer["columns"], answer["rows"])
            if problem:
                print(f"{case.id} FAIL {problem}")
            else:
                passed += 1
                first_pass += answer["attempts"] == 1
                print(f"{case.id} PASS {len(answer['rows'])} rows, {answer['attempts']} attempt(s)")

    if interruptions:
        print(f"No score. Service failures interrupted {interruptions} question(s).")
        return 2

    def score(label: str, correct: int) -> None:
        print(f"{label} = {correct}/{len(cases)} ({correct / len(cases):.1%})")

    if mode == "demo":
        score("Demo SQL result accuracy", passed)
        print("Offline examples use bundled SQL. Model accuracy was not measured.")
    else:
        score("Model first-attempt result accuracy", first_pass)
        score("Model end-to-end result accuracy", passed)
    print(f"Failed questions = {len(cases) - passed}")
    return int(passed != len(cases))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("demo", "model"), default="demo")
    raise SystemExit(asyncio.run(evaluate(parser.parse_args().mode, database_path())))
