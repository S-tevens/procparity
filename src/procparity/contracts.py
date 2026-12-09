import json
import math
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from .database import FixtureError


class TestInput(BaseModel):
    args: list
    purpose: str = Field(min_length=1, max_length=180)
    branch: str = Field(default="", max_length=100)


class ModelCase(BaseModel):
    args_json: str
    purpose: str
    branch: str

    def to_input(self):
        return TestInput(args=json.loads(self.args_json), purpose=self.purpose, branch=self.branch)


class CaseList(BaseModel):
    cases: list[ModelCase] = Field(min_length=2, max_length=16)


class Interpretation(BaseModel):
    summary: str
    parameters: list[str]
    reads: list[str]
    writes: list[str]
    risks: list[str]


class Mapping(BaseModel):
    sql_start: int = Field(gt=0)
    sql_end: int = Field(gt=0)
    python_start: int = Field(gt=0)
    python_end: int = Field(gt=0)
    explanation: str

    @model_validator(mode="after")
    def correct_order(self):
        if self.sql_start > self.sql_end or self.python_start > self.python_end:
            raise ValueError("Line map starts must precede their ends")
        return self


class Translation(BaseModel):
    code: str = Field(min_length=1, max_length=50_000)
    line_map: list[Mapping]
    changes: list[str]


class ReviewNotes(BaseModel):
    notes: list[str]


def convert(value, kind):
    if value is None:
        return None
    if kind.endswith("[]") and isinstance(value, list):
        return [convert(item, kind[:-2]) for item in value]
    if kind in ("smallint", "integer", "bigint") and type(value) is int:
        bits = {"smallint": 16, "integer": 32, "bigint": 64}[kind]
        if -(2 ** (bits - 1)) <= value < 2 ** (bits - 1):
            return value
    if kind == "boolean" and isinstance(value, bool):
        return value
    if kind in ("real", "double precision") and type(value) in (int, float):
        if math.isfinite(value):
            return float(value)
    if kind == "numeric" and type(value) in (int, float, str):
        number = Decimal(str(value))
        if number.is_finite() and abs(number.adjusted()) <= 1000 and len(number.as_tuple().digits) <= 1001:
            return number
    if isinstance(value, str):
        if kind in ("text", "character", "character varying", "name"):
            return value
        if kind == "date":
            return date.fromisoformat(value)
        if kind in ("timestamp without time zone", "timestamp with time zone"):
            timestamp = datetime.fromisoformat(value)
            if ("with time zone" in kind) == (timestamp.tzinfo is not None):
                return timestamp
        if kind in ("time without time zone", "time with time zone"):
            clock = time.fromisoformat(value)
            if ("with time zone" in kind) == (clock.tzinfo is not None):
                return clock
        if kind == "uuid":
            return UUID(value)
    raise ValueError(f"Expected a value of PostgreSQL type {kind}")


def case_args(case, routine):
    parameters = [param for param in routine.params if param["mode"] in ("i", "b")]
    if len(case.args) != len(parameters):
        raise FixtureError(f"Expected {len(parameters)} inputs, received {len(case.args)}.")
    try:
        return [convert(value, param["type"]) for value, param in zip(case.args, parameters)]
    except (ValueError, InvalidOperation, OverflowError) as exc:
        raise FixtureError(str(exc)) from None
