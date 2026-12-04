from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Counts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    label: str
    n: int = Field(ge=0)


class Group(Counts):
    answered: dict[str, int | None] | None = None
    screenHours: float | None = None
    schoolMinutes: float | None = None
    aiMinutes: float | None = None
    sleepHours: float | None = None
    wellbeing: float | None = None


class Policy(BaseModel):
    batchSize: int
    cellMinimum: int
    countryMinimum: int
    pairMinimum: int


class Summary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["live_self_report"]
    version: str
    count: int = Field(ge=0)
    publishedAt: datetime | None
    means: dict[str, float | None]
    answered: dict[str, int | None]
    groups: dict[str, list[Group]]
    reductionAttempts: int | None
    screenTimeBands: list[Counts]
    correlations: dict[str, float | None]
    pairCounts: dict[str, int | None]
    policy: Policy
