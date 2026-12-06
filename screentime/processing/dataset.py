"""Load real survey answers for analysis."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from math import sqrt
from pathlib import Path

import gzip
import sqlite3

import numpy as np

from .archive.source import MAX_BYTES, SOURCE_SHA, decode_verified
from .files import read_bounded, regular_input
from .schema import DIMENSIONS, KEY_FIELDS, METRICS
from .sql_guard import restrict_connection


@dataclass
class Profiles:
    fields: tuple
    rows: list
    dictionary: list
    original_audit: dict
    historical_snapshot_count: int
    source_hash: str = SOURCE_SHA

    @classmethod
    def from_html(cls, source: Path):
        source = Path(source)

        with regular_input(source, MAX_BYTES) as stream:
            if source.suffix == ".gz":
                with gzip.GzipFile(fileobj=stream) as decoded:
                    content = read_bounded(
                        decoded,
                        MAX_BYTES,
                    )
            else:
                content = read_bounded(
                    stream,
                    MAX_BYTES,
                )

        analysis, profiles, snapshot = decode_verified(
            content
        )

        fields = tuple(profiles["fields"])
        expected_fields = set(
            METRICS + DIMENSIONS + KEY_FIELDS
        )

        if set(fields) != expected_fields:
            raise ValueError(
                "The source fields differ from "
                "the analysis catalog."
            )

        return cls(
            fields,
            profiles["rows"],
            analysis["dictionary"],
            analysis["checks"],
            snapshot["count"],
        )

    @property
    def count(self):
        return len(self.rows)

    def columns(self):
        values = {}

        columns = zip(
            *self.rows,
            strict=True,
        )

        for field, column in zip(
            self.fields,
            columns,
            strict=True,
        ):
            if field in METRICS:
                if any(
                    value is not None
                    and type(value) not in (int, float)
                    for value in column
                ):
                    raise ValueError(
                        f"Expected numeric values for {field}."
                    )

                numeric = np.array(
                    column,
                    dtype=float,
                )

                if any(
                    value is not None
                    and not np.isfinite(number)
                    for value, number in zip(
                        column,
                        numeric,
                        strict=True,
                    )
                ):
                    raise ValueError(
                        f"Expected finite numbers for {field}."
                    )

                values[field] = numeric

            else:
                if any(
                    value is not None
                    and not isinstance(value, str)
                    for value in column
                ):
                    raise ValueError(
                        f"Expected text values for {field}."
                    )

                values[field] = np.array(
                    column,
                    dtype=object,
                )

        return values

    @contextmanager
    def sql_ocnnection(self):
        allowed_fields = set(
            METRICS + DIMENSIONS + KEY_FIELDS
        )

        if (
            not self.fields
            or len(set(self.fields)) != len(self.fields)
            or not set(self.fields) <= allowed_fields
        ):
            raise ValueError(
                "Unexpected columns in the archive schema."
            )

        definitions = ", ".join(
            f'"{key}" {"REAL" if key in METRICS else "TEXT"}'
            for key in self.fields
        )

        placeholders = ", ".join(
            "?" for _ in self.fields
        )

        fields = ", ".join(
            f'"{key}"' for key in self.fields
        )

        with closing(sqlite3.connect(":memory:")) as db:
            db.row_factory = sqlite3.Row

            # Some SQLite builds don't include sqrt.
            try:
                db.execute("SELECT sqrt(4)").fetchone()

            except sqlite3.OperationalError:
                db.create_function(
                    "sqrt",
                    1,
                    lambda value: (
                        None
                        if value is None
                        else sqrt(value)
                    ),
                    deterministic=True,
                )

            db.execute(
                f"CREATE TABLE profiles ({definitions})"
            )

            db.executemany(
                f"INSERT INTO profiles ({fields}) "
                f"VALUES ({placeholders})",
                self.rows,
            )

            db.commit()
            restrict_connection(db)

            yield db