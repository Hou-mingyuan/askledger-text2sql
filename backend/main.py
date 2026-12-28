"""FastAPI entry point for AskLedger."""

from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from backend import demo, guardrails
from backend.database import DatabaseUnavailable, read_schema
from backend.questions import Answer, Question
from data import AS_OF, database_path


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    as_of: date = AS_OF


class DatasetSchema(BaseModel):
    as_of: date = AS_OF
    tables: dict[str, dict[str, str]]


class Examples(BaseModel):
    mode: Literal["demo", "model"]
    questions: list[str]
    guardrail_example: str | None


def error(status: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status, detail={"code": code, "message": message})


def create_app(path: Path) -> FastAPI:
    app = FastAPI(title="AskLedger")

    @app.exception_handler(DatabaseUnavailable)
    async def database_unavailable(request, exc):
        return JSONResponse(status_code=503, content={"detail": "Synthetic database unavailable"})

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request, exc):
        return JSONResponse(
            status_code=422,
            content={
                "detail": {
                    "code": "invalid_request",
                    "message": "Provide one question of 1 to 500 characters.",
                }
            },
        )

    @app.get("/health")
    def health() -> Health:
        read_schema(path)
        return Health()

    @app.get("/schema")
    def schema() -> DatasetSchema:
        return DatasetSchema(tables=read_schema(path))

    @app.get("/examples")
    def examples() -> Examples:
        return Examples(
            mode="demo",
            questions=list(demo.EXAMPLES),
            guardrail_example=demo.GUARDRAIL_EXAMPLE,
        )

    @app.post("/ask")
    def ask(request: Question) -> Answer:
        read_schema(path)
        proposal = demo.lookup(request.question)
        if proposal is None:
            raise error(422, "demo_question_unknown", "Choose a bundled question in demo mode.")
        try:
            result = guardrails.execute_query(path, proposal.sql)
        except guardrails.QueryTimeout as exc:
            raise error(504, "query_timeout", str(exc)) from None
        except guardrails.QueryRejected as exc:
            raise error(422, "query_rejected", str(exc)) from None
        except guardrails.InvalidQuery as exc:
            raise error(422, "invalid_query", str(exc)) from None
        return Answer(result.sql, result.columns, result.rows, proposal.explanation, "demo", 1)

    return app


app = create_app(database_path())
