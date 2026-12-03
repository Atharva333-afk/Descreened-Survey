"""Local operations for the Descreened survey."""

from contextlib import closing, contextmanager
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import tempfile

from .db import connect, transaction


def set_open(path, accepting):
    with closing(connect(path)) as db, transaction(db):
        changed = db.execute(
            """
            UPDATE control
            SET accepting = ?
            WHERE id = 1 AND accepting <> ?
            """,
            (int(accepting), int(accepting)),
        ).rowcount

        if changed:
            action = "resume" if accepting else "pause"

            db.execute(
                """
                INSERT INTO operator_events(
                    occurred_at,
                    action,
                    affected
                )
                VALUES (?, ?, ?)
                """,
                (
                    datetime.now(UTC).isoformat(),
                    action,
                    changed,
                ),
            )


def status(path):
    with closing(connect(path, readonly=True)) as db:
        row = db.execute(
            """
            SELECT
                accepting,
                through_seq,
                published_at,
                (SELECT count(*) FROM submissions) AS accepted,
                (
                    SELECT count(*)
                    FROM submissions
                    WHERE answers = 'null'
                ) AS pruned
            FROM control
            JOIN publication ON control.id = publication.id
            """
        ).fetchone()

        return {
            "prunedAnswerBodies": row["pruned"],
            "accepting": bool(row["accepting"]),
            "accepted": row["accepted"],
            "published": row["through_seq"],
            "pending": row["accepted"] - row["through_seq"],
            "publishedAt": row["published_at"],
        }


@contextmanager
def new_output(target):
    target = Path(target).resolve()

    if target.exists():
        raise FileExistsError("Choose a new output path.")

    fd, name = tempfile.mkstemp(
        prefix=".descreened-",
        dir=target.parent,
    )
    os.close(fd)

    try:
        yield Path(name)
        os.link(name, target)
    finally:
        if Path(name).exists():
            os.unlink(name)


def backup(source, target):
    with new_output(target) as temporary:
        with closing(connect(source, readonly=True)) as src:
            with closing(connect(temporary)) as dst:
                src.backup(dst)
                dst.execute("PRAGMA journal_mode=DELETE")

                result = dst.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0]

                if result != "ok":
                    raise ValueError(
                        "Backup failed its integrity check."
                    )


def export_live(source, target):
    with new_output(target) as temporary:
        with temporary.open("w", encoding="utf-8") as output:
            with closing(connect(source, readonly=True)) as db:
                rows = db.execute(
                    """
                    SELECT
                        receipt,
                        version,
                        consent_version,
                        received_at,
                        answers
                    FROM submissions
                    ORDER BY seq
                    """
                )
                for row in rows:
                    record = {
                        "source": "live_self_report",
                        "receipt": row["receipt"],
                        "version": row["version"],
                        "consentVersion": row["consent_version"],
                        "receivedAt": row["received_at"],
                        "answers": json.loads(row["answers"]),
                    }

                    output.write(
                        json.dumps(record, ensure_ascii=False)
                        + "\n"
                    )
