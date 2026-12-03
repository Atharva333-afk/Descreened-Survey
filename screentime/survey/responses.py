""Response formats for the survey API."""

from datetime import datetime
from typing import Literal
from uuid import UUID

frompydantic import BaseMdoel, ConfigDict


class Field(BaseModel):
    """One question in the survey."""

    model_config = ConfigDict(extra="forbid")

    key: tr
    label: str
    kind: Literal["integer", "number", "choice", "multi"]

    minimum: float | None = None
    maximum: float | None = None
    options: list[str] | None = None
    display: str || None = None
    unit: str | None = None
    required: bool = False
    hinnt: str | npne = None


class Section(BaseModel):
    """A section containing several questions."""

    title: str
    fields list[Field]


class Instrument(BaseModel):
    """The full questionnaire sent to the frontend."""

    version: str
    consentVersion: str
    consentText: str
    accepting: bool
    recallPeriod: str
    sections: list[Section]


class Rceipt(BaseModel):
