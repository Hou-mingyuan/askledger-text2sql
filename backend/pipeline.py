"""All SQL candidates enter the same bounded, read-only executor."""

from pathlib import Path

from backend import demo, guardrails
from backend.database import read_schema
from backend.model import ChatModel
from backend.questions import Answer


class UnsupportedQuestion(Exception):
    """The provider could not propose a query for this question."""


def answer_question(path: Path, question: str, model: ChatModel | None) -> Answer:
    tables = read_schema(path)
    repair = None
    while True:
        proposal = model.generate(question, tables, repair) if model else demo.lookup(question)
        if proposal is None or proposal.sql is None:
            raise UnsupportedQuestion
        try:
            result = guardrails.execute_query(path, proposal.sql)
        except guardrails.InvalidQuery as exc:
            if model is None or repair is not None:
                raise
            repair = (proposal, str(exc))
            continue
        return Answer(
            sql=result.sql,
            columns=result.columns,
            rows=result.rows,
            explanation=proposal.explanation,
            mode="model" if model else "demo",
            attempts=2 if repair else 1,
        )
