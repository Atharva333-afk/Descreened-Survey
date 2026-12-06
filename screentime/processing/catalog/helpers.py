"""Shared helpers for analysis queries."""

from dataclasses import dataclass

from ..schema import DIMENSIONS, METRICS


@dataclass(frozen=True)
class Query:
    key: str
    family: str
    left: str
    right: str

    @property
    def filename(self):
        return f"{self.family.lower()}.sql"


def name(field):
    allowed = (
        METRICS
        + DIMENSIONS
        + (
            "Usage_Template_ID",
            "Region_ID",
        )
    )

    if field not in allowed:
        raise ValueError(
            "Field is outside the analytical catalog."
        )

    return f'"{field}"'



def label(field):
    return f"'{field}'"