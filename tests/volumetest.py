"""Exercise intake and publication at the size of the supplied report on disposable data."""

from argparse import ArgumentParser
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from uuid import uuid4

from screentime.config import Settings
from screentime.db import connect, migrate
from screentime.operations import status
from screentime.results.policy import BATCH_SIZE
from screentime.results.router import released
from screentime.survey.service import submit
from screentime.survey.validation import validate
from tests.support import envelope


def check(total):
    published = total // BATCH_SIZE * BATCH_SIZE
    screen_sum = sleep_sum = sleep_n = 0
    start = monotonic()
    with TemporaryDirectory() as folder:
        db_path = Settings(Path(folder)).live_db
        migrate(db_path)
        for i in range(total):
            screen = i % 1441
            sample = {"screenMinutes": screen, "country": "IN" if i % 2 else "US"}
            if i % 3:
                sample["sleepHours"] = i % 12 + 0.5
            answers = validate(envelope(**sample))
            submit(db_path, str(uuid4()), answers, "volume-test", total)
            if i < published:
                screen_sum += screen
                if "sleepHours" in sample:
                    sleep_sum += sample["sleepHours"]
                    sleep_n += 1
        snapshot = json.loads(released(db_path))
        tally = status(db_path)
        assert snapshot["means"]["screenHours"] == round(screen_sum / 60 / published, 2)
        assert snapshot["answered"]["sleepHours"] == sleep_n
        assert snapshot["means"]["sleepHours"] == round(sleep_sum / sleep_n, 2)
        with closing(connect(db_path, readonly=True)) as db:
            assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        print(json.dumps({**tally, "elapsedSeconds": round(monotonic() - start, 2)}, indent=2))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--responses", type=int, default=10892)
    args = parser.parse_args()
    if args.responses < BATCH_SIZE:
        parser.error(f"Use at least {BATCH_SIZE} responses.")
    check(args.responses)
