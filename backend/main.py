"""FastAPI entry point for AskLedger."""

from datetime import date
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from backend.database import DatabaseUnavailable, read_schema
from data import AS_OF, database_path


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    as_of: date = AS_OF


class DatasetSchema(BaseModel):
    as_of: date = AS_OF
    tables: dict[str, dict[str, str]]


def create_app(path: Path) -> FastAPI:
    app = FastAPI(title="AskLedger")

    def schema_or_503() -> dict[str, dict[str, str]]:
        try:
            return read_schema(path)
        except DatabaseUnavailable:
            raise HTTPException(status_code=503, detail="Synthetic database unavailable") from None

    @app.get("/health")
    def health() -> Health:
        schema_or_503()
        return Health()

    @app.get("/schema")
    def schema() -> DatasetSchema:
        return DatasetSchema(tables=schema_or_503())

    return app


app = create_app(database_path())
