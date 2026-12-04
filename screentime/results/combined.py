"""Combine existing dashboard data with new survey answers."""

from contextlib import closing
from functools import lru_cache
import json
import math

from ..config import WEB
from ..db import connect
from ..survey.definition import REPORT_METRICS
from .policy import CELL_MIN


# These fields use matching units in the old and new data.
MATCHED = {
    "screenHours": "Daily_Screen_Hours",
    "pickups": "Daily_Pickups",
    "sessionMinutes": "Avg_Session_Duration_Minutes",
}


@lru_cache(maxsize=1)
def baseline():
    path = WEB / "results" / "reference-data.js"
    text = path.read_text(encoding="utf-8")

    marker = "window.__P="
    start = text.index(marker) + len(marker)

    source, _ = json.JSONDecoder().raw_decode(text[start:])

    fields = source["fields"]
    rows = source["rows"]

    indexes = {
        name: fields.index(column)
        for name, column in MATCHED.items()
    }

    ids = [
        row[fields.index("_ID")]
        for row in rows
    ]

    if len(ids) != 10892 or len(set(ids)) != len(ids):
        raise ValueError(
            "The starting records failed their identity check."
        )

    totals = {}

    for name, index in indexes.items():
        values = [
            row[index]
            for row in rows
            if type(row[index]) in (int, float)
            and math.isfinite(row[index])
        ]

        totals[name] = (
            len(values),
            math.fsum(values)
        )

    return len(rows), totals


@lru_cache(maxsize=1)
def baseline_values():
    path = WEB / "results" / "reference-data.js"
    text = path.read_text(encoding="utf-8")

    marker = "window.__P="
    start = text.index(marker) + len(marker)

    source, _ = json.JSONDecoder().raw_decode(text[start:])

    fields = source["fields"]
    rows = source["rows"]

    result = {}

    for name, column in MATCHED.items():
        index = fields.index(column)

        result[name] = [
            row[index]
            for row in rows
            if type(row[index]) in (int, float)
            and math.isfinite(row[index])
        ]

    return result


def distribution(values):
    ordered = sorted(values)

    def percentile(fraction):
        position = (len(ordered) - 1) * fraction
        lower = int(position)
        upper = min(lower + 1, len(ordered) - 1)

        result = (
            ordered[lower]
            + (ordered[upper] - ordered[lower])
            * (position - lower)
        )

        return round(result, 3)

    return {
        "n": len(ordered),
        "mean": round(math.fsum(ordered) / len(ordered), 3),
        "p25": percentile(0.25),
        "median": percentile(0.5),
        "p75": percentile(0.75),
        "min": ordered[0],
        "max": ordered[-1],
    }


def combined(path):
    base_count, totals = baseline()

    with closing(connect(path, readonly=True)) as db:
        db.execute("BEGIN")

        row = db.execute(
            """
            SELECT through_seq, accumulator, published_at
            FROM publication
            WHERE id = 1
            """
        ).fetchone()

        bodies = db.execute(
            """
            SELECT answers
            FROM submissions
            WHERE seq <= ?
            ORDER BY seq
            """,
            (row["through_seq"],),
        ).fetchall()

        db.commit()

    state = json.loads(row["accumulator"])
    metrics = state.get("metrics", {})

    means = {}
    counts = {}

    for name, (base_n, base_sum) in totals.items():
        added_n, added_sum = metrics.get(name, (0, 0.0))

        count = base_n + added_n

        if count:
            means[name] = round(
                (base_sum + added_sum) / count,
                2,
            )
        else:
            means[name] = None

        counts[name] = count

    # Exact percentiles need the individual retained answers.
    distributions = None
    new_distributions = None

    answers_are_available = (
        len(bodies) == row["through_seq"]
        and all(
            item["answers"] != "null"
            for item in bodies
        )
    )

    if answers_are_available:
        values = {
            key: list(items)
            for key, items in baseline_values().items()
        }

        new_values = {
            key: []
            for key in REPORT_METRICS
        }

        for item in bodies:
            answers = json.loads(item["answers"])

            answers["screenHours"] = (
                answers["screenMinutes"] / 60
            )

            for key in REPORT_METRICS:
                if key in answers:
                    new_values[key].append(answers[key])

            for key in MATCHED:
                if key in answers:
                    values[key].append(answers[key])

        distributions = {
            MATCHED[key]: distribution(items)
            for key, items in values.items()
        }

        new_distributions = {
            key: distribution(items)
            for key, items in new_values.items()
            if key not in MATCHED
            and len(items) >= CELL_MIN
        }

    return {
        "count": base_count + row["through_seq"],
        "baselineCount": base_count,
        "newCount": row["through_seq"],
        "means": means,
        "answered": counts,
        "distributions": distributions,
        "newDistributions": new_distributions,
        "publishedAt": row["published_at"],
    }