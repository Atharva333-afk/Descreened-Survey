from contextlib import closing
from datetime import UTC, datetime
import hashlib
import json
from uuid import uuid4

from ..db import connect, transaction
from ..errors import Problem
from ..results.publication import maybe_publish
from .definition import CONSENT, VERSION
from .limits import reserve


def is_open(path):
    with closing(connect(path, readonly=True)) as db:
        return bool(db.execute("SELECT accepting FROM control WHERE id=1").fetchone()[0])


def submit(path, key, answers, address, rate_limit):
    encoded = json.dumps(answers, sort_keys=True, separators=(",", ":"), allow_nan=False)
    fingerprint = hashlib.sha256(f"{VERSION}|{CONSENT}|{encoded}".encode()).hexdigest()
    now = datetime.now(UTC)
    with closing(connect(path)) as db, transaction(db):
        previous = db.execute("SELECT receipt, received_at, payload_hash FROM submissions WHERE idempotency_key=?",
                              (key,)).fetchone()
        if previous:
            if previous["payload_hash"] != fingerprint:
                raise Problem(409, "key_conflict", "This key already belongs to a different submission.")
            return {"receipt": previous["receipt"], "receivedAt": previous["received_at"], "version": VERSION}, False
        control = db.execute("SELECT accepting, rate_secret FROM control WHERE id=1").fetchone()
        if not control["accepting"]:
            raise Problem(409, "survey_closed", "The survey is paused.")
        reserve(db, address, now.timestamp(), control["rate_secret"], rate_limit)
        receipt, stamp = str(uuid4()), now.isoformat(timespec="seconds")
        sequence = db.execute("""INSERT INTO submissions
            (receipt, idempotency_key, payload_hash, version, consent_version, received_at, answers)
            VALUES (?, ?, ?, ?, ?, ?, ?)""", (receipt, key, fingerprint, VERSION, CONSENT, stamp, encoded)).lastrowid
        maybe_publish(db, sequence, stamp)
    return {"receipt": receipt, "receivedAt": stamp, "version": VERSION}, True
	
	
	a