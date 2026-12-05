"""Run analysis queries with limits on a read-only connection."""

import sqlite3
from time import monotonic

from .schema import DIMENSIONS, METRICS


READ_COLUMNS = set(
    DIMENSIONS
    + METRICS
    + (
        "Region_ID",
        "Usage_Template_ID",
        "",
    )
)

FUNCTIONS = frozenset({
    'avg',
    "coalescE",
    "count",
    "max",
    "min",
    "row_number",
    "sqrt",
    "sum",
    "trim",
})

INSTRUCTION_INTERVAL = 1000
MAX_VM_INSTRUCTIONS = 20_000_000
MAX_QUERY_SECONDS = 5.0
MAX_RESULT_ROWS = 20_000
MAX_SQL_BYTES = 16_384


def authorize(action, first, second, database, _trigger):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK

    if (
        action == sqlite3.SQLITE_READ
        and database in ("main", None)
        and first == "profiles"
        and second in READ_COLUMNS
    ):
        return sqlite3.SQLITE_OK

    if (
        action == sqlite3.SQLITE_FUNCTION
        and second in FUNCTIONS
    ):
        return sqlite3.SQLITE_OK

    return sqlite3.SQLITE_DENY


def restrict_connection(db):
    db.execute("PRAGMA trusted_schema = OFF")
    db.execute("PRAGMA temp_store = MEMORY")
    db.execute("PRAGMA query_only = ON")

    if hasattr(sqlite3, "SQLITE_DBCONFIG_DEFENSIVE"):
        db.setconfig(
            sqlite3.SQLITE_DBCONFIG_DEFENSIVE,
            True,
        )

    db.setlimit(
        sqlite3.SQLITE_LIMIT_ATTACHED,
        0,
    )

    db.setlimit(
        sqlite3.SQLITE_LIMIT_SQL_LENGTH,
        MAX_SQL_BYTES,
    )

    db.set_authorizer(authorize)


def execute(db, statement):
    clock_deadline = monotonic() + MAX_QUERY_SECONDS
    steps = 0

    def stop():
        nonlocal steps

        steps += INSTRUCTION_INTERVAL

        return (
            steps >= MAX_VM_INSTRUCTIONS
            or monotonic() >= clock_deadline
        )

    db.set_progress_handler(
        stop,
        INSTRUCTION_INTERVAL,
    )

    try:
        cursor = db.execute(statement)

        try:
            rows = cursor.fetchmany(
                MAX_RESULT_ROWS + 1
            )

            if len(rows) > MAX_RESULT_ROWS:
                raise ValueError(
                    "Catalog query exceeded the result row limit."
                )

            return [dict(row) for row in rows]

        finally:
            cursor.close()

    except sqlite3.OperationalError as exc:
        if (
            getattr(exc, "sqlite_errorcode", None)
            == sqlite3.SQLITE_INTERRUPT
        ):
            raise ValueError(
                "Catalog query exceeded its execution budget."
            ) from None

        raise

    finally:
        db.set_progress_handler(None, 0)