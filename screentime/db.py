"""Database connections for Descreened."""

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3

from .config import ROOT


def connect(path, *, readonly=False):
    path = Path(path).resolve()

    if readonly:
        db = sqlite3.connect(
            path.as_uri() + "?mode=ro",
            uri=True,
            timeout=8,
            isolation_level=None,
        )
    else:
        db = sqlite3.connect(
            path,
            timeout=8,
            isolation_level=None,
        )

    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


@contextmanager
def transaction(db):
    db.execute("BEGIN IMMEDIATE")

    try:
        yield
        db.commit()
    except BaseException:
        db.rollback()
        raise


def migrate(path):
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)

    with closing(connect(path)) as db:
        db.execute("PRAGMA journal_mode = WAL")

        with transaction(db):
            version = db.execute(
                "PRAGMA user_version"
            ).fetchone()[0]

            scripts = sorted(
                (ROOT / "migrations").glob("*.sql")
            )

            if version > len(scripts):
                raise RuntimeError(
                    "This database requires a newer application."
                )

            for index, script in enumerate(scripts, 1):
                if int(script.name.split("_")[0]) != index:
                    raise RuntimeError(
                        "Migrations must be numbered consecutively."
                    )

                if index <= version:
                    continue

                statement = ""

                for line in script.read_text().splitlines(
                    keepends=True
                ):
                    statement += line

                    if sqlite3.complete_statement(statement):
                        db.execute(statement)
                        statement = ""

                if statement.strip():
                    raise ValueError("Incomplete migration statement")

                db.execute(f"PRAGMA user_version = {index}")