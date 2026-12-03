"""Response formats for the survey API."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class Field(BaseModel):
    """One question in the survey."""

    model_config = ConfigDict(extra="forbid")

    key: str
    label: str
    kind: Literal["integer", "number", "choice", "multi"]

    minimum: float | None = None
    maximum: float | None = None
    options: list[str] | None = None
    display: str | None = None
    unit: str | None = None
    required: bool = False
    hint: str | None = None


class Section(BaseModel):
    """A section containing several questions."""

    title: str
    fields: list[Field]


class Instrument(BaseModel):
    """The full questionnaire sent to the frontend."""

    version: str
    consentVersion: str
    consentText: str
    accepting: bool
    recallPeriod: str
    sections: list[Section]


class Receipt(BaseModel):
    receipt: UUID
    version: str
    receivedAt: datetime
