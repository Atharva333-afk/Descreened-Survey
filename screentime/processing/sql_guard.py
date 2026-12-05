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
