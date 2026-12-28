"""Data passed between question providers, guarded execution and the API."""

from dataclasses import dataclass
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from backend.guardrails import QueryResult
from data import AS_OF


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=500)


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)
    sql: str | None
    explanation: str = Field(min_length=1, max_length=500, pattern=r"^[^\r\n]+$")


@dataclass(frozen=True)
class Answer(QueryResult):
    explanation: str
    mode: Literal["demo", "model"]
    attempts: int
    as_of: date = AS_OF
