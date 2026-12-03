"""Remove published answer bodies while keeping receipts and the released aggregates."""

from contextlib import closing
from datetime import UTC, date, datetime

from .db import connect, transaction


def prune_answers(path, cutoff, *, apply=False):
    cutoff = date.fromisoformat(cutoff).isoformat()
    if cutoff > datetime.now(UTC).date().isoformat():
        raise ValueError("Choose today's UTC date or an earlier cutoff.")
    predicate = """seq <= (SELECT through_seq FROM publication WHERE id=1)
                   AND received_at < ? AND answers <> 'null'"""
    with closing(connect(path, readonly=not apply)) as db:
        if not apply:
            count = db.execute("SELECT count(*) FROM submissions WHERE " + predicate, (cutoff,)).fetchone()[0]
        else:
            with transaction(db):
                count = db.execute("UPDATE submissions SET answers='null' WHERE " + predicate, (cutoff,)).rowcount
                db.execute(
                    "INSERT INTO operator_events(occurred_at,action,affected,cutoff_date) VALUES (?,?,?,?)",
                    (datetime.now(UTC).isoformat(), "prune_answers", count, cutoff),
                )
    return {"cutoffExclusiveUTC": cutoff, "matchingPublishedAnswers": count, "applied": apply}
