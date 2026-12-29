"""FastAPI entry point for AskLedger."""

from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend import demo, guardrails
from backend.database import DatabaseUnavailable, read_schema
from backend.model import (
    ChatModel,
    InvalidModelOutput,
    ModelConfigurationError,
    ModelTimeout,
    ModelUnavailable,
)
from backend.pipeline import UnsupportedQuestion, answer_question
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


def create_app(path: Path, *, demo_only: bool = False, frontend: Path | None = None) -> FastAPI:
    app = FastAPI(title="AskLedger")
    model = None if demo_only else ChatModel.from_env()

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
            mode="model" if model else "demo",
            questions=list(demo.EXAMPLES),
            guardrail_example=None if model else demo.GUARDRAIL_EXAMPLE,
        )

    @app.post("/ask")
    def ask(request: Question) -> Answer:
        try:
            return answer_question(path, request.question, model)
        except UnsupportedQuestion:
            if model is None:
                raise error(
                    422, "demo_question_unknown", "Choose a bundled question in demo mode."
                ) from None
            raise error(
                422, "unsupported_question", "Ask about the available synthetic data."
            ) from None
        except ModelConfigurationError:
            raise error(503, "model_configuration", "Check LLM_MODEL and LLM_BASE_URL.") from None
        except ModelTimeout:
            raise error(504, "model_timeout", "The model timed out.") from None
        except InvalidModelOutput:
            raise error(
                502, "invalid_model_output", "The model returned an invalid proposal."
            ) from None
        except ModelUnavailable:
            raise error(
                502, "model_unavailable", "The model did not return a usable response."
            ) from None
        except guardrails.QueryTimeout as exc:
            raise error(504, "query_timeout", str(exc)) from None
        except guardrails.QueryRejected as exc:
            raise error(422, "query_rejected", str(exc)) from None
        except guardrails.InvalidQuery as exc:
            raise error(422, "invalid_query", str(exc)) from None

    if frontend is not None:
        if not (frontend / "index.html").is_file():
            raise FileNotFoundError("Build the Vue frontend before starting the packaged app")
        # The root mount must come after the API routes.
        app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
    return app


def web_app() -> FastAPI:
    dist = Path(__file__).resolve().parents[1] / "frontend" / "dist"
    return create_app(database_path(), frontend=dist)


app = create_app(database_path())
