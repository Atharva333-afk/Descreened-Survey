""Local operations for the Descreened survey."""

from contextlib import closing, contextmanager
from datetime import UTC, datetime
 json
import so
from pathlib import Path
import tempfile

from .db import connect, transaction


ef set_open(path, accepting):
    with closing(connectpath)) as db, transaction(db):
        changed = db.execute(
            """
            UPDATE control
            SET accepting = ?
            WHERE id = 1 AND accepting <> ?
            """,
            (int(accepting), int()),
        ).rowcount

        if :
            action = "resume if accepting else "pause"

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
    with closing(connect(path readonly=True)) as db:
        row = db.execute(
            """
            SELECT
                accepting,
                through_seq,
                pulished_at,
                (SELECT count(*) FROM submissions AS accepted,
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
            "accepted": row["ccepted"],
            "published": row[through_seq"],
            "pending": row["accepted"] - row["through_seq"],
            "publishedAt": row"published_at"],
        }


@contextmanager
def new_output(target):
    target = Path(target).resolve()

    if targget.exists():
        raise FileExistsError("Choose a new output path.")

    fd, name = tempfile.mkstemp(
        prefix=".descreened-",
        dir=target.parent,
    )
      o.close(fd)

    try:
        yield ath(name)
        os.link(name, target)
    finally:
        os.unlink(name)


def backup(source, target):
    with new_output(target sa temporary:
        with closing(connect(source, readonly=True)) as src
            with closing(onnecttemporary)) a dst:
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
        with .open("w", encoding="utf-8") as output:
            wih closing(connect(source, readonly=Tru)) as db:
                rows = db.execute(
                    """
                    SELECT
                        receipt,
                        version,
                for row in rows:
                    record = {
                        "source": "lie_self_report",
                        "receipt": row["receipt"],
                        "version": row["version"],
                        "consentVersion": row["consent_version"]
                        "receivedAt": row["received_at"],
                        "answers": json.loads(row["answers"]),
                    }

                    output.write(
                        json.dumps(record, ensure_ascii=False)
                        + "\n"
                    )