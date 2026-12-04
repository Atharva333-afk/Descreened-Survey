"""Prepare survey results for the dashboard."""

import json

from ..survey.definition import REPORT_METRICS, VERSION
from .policy import (
    BANDS,
    BATCH_SIZE,
    CELL_MIN,
    COUNTRY_MIN,
    DIMENSIONS,
    GROUP_METRICS,
    PAIRS,
    PAIR_MIN,
    visible_labels,
)
from .statistics import correlation, incorporate


def safe_mean(cell, minimum):
    if not cell or cell[0] < minimum:
        return None, None

    count, total = cell
    return round(total / count, 2), count


def render(state, total, stamp):
    means = {}
    answered = {}

    for metric in REPORT_METRICS:
        cell = state.get("metrics", {}).get(metric)
        means[metric], answered[metric] = safe_mean(
            cell,
            CELL_MIN,
        )

    groups = {}

    for name in DIMENSIONS:
        cells = state.get("groups", {}).get(name, {})
        multi = name in ("aiTasks", "screenPurposes")

        minimum = COUNTRY_MIN if name == "country" else CELL_MIN

        counts = {
            label: cell["n"]
            for label, cell in cells.items()
        }

        visible = visible_labels(
            counts,
            minimum,
            exclusive=not multi,
        )

        rows = []

        for label in sorted(
            visible,
            key=lambda item: (-cells[item]["n"], item),
        ):
            cell = cells[label]

            row = {
                "label": label,
                "n": cell["n"],
            }

            if not multi:
                row["answered"] = {}

                for metric in GROUP_METRICS:
                    average, count = safe_mean(
                        cell["metrics"].get(metric),
                        minimum,
                    )

                    row[metric] = average
                    row["answered"][metric] = count

            rows.append(row)

        groups[name] = rows

    bands = state.get("bands", {})
    visible_bands = visible_labels(
        bands,
        CELL_MIN,
        exclusive=True,
    )

    screen_time_bands = [
        {"label": label, "n": bands[label]}
        for label in BANDS
        if label in visible_bands
    ]

    correlations = {}
    pair_counts = {}

    for key in PAIRS:
        pair = state.get("pairs", {}).get(key)

        if pair and pair[0] >= PAIR_MIN:
            correlations[key] = correlation(pair)
            pair_counts[key] = pair[0]
        else:
            correlations[key] = None
            pair_counts[key] = None

    reduction_attempts = next(
        (
            row["n"]
            for row in groups["reductionAttempt"]
            if row["label"] == "Yes"
        ),
        None,
    )

    return {
        "source": "live_self_report",
        "version": VERSION,
        "count": total,
        "publishedAt": stamp,
        "means": means,
        "answered": answered,
        "groups": groups,
        "reductionAttempts": reduction_attempts,
        "screenTimeBands": screen_time_bands,
        "correlations": correlations,
        "pairCounts": pair_counts,
        "policy": {
            "batchSize": BATCH_SIZE,
            "cellMinimum": CELL_MIN,
            "countryMinimum": COUNTRY_MIN,
            "pairMinimum": PAIR_MIN,
        },
    }


EMPTY_SUMMARY = json.dumps(
    render({}, 0, None),
    separators=(",", ":"),
)


def maybe_publish(db, sequence, timestamp):
    last = db.execute(
        "SELECT through_seq FROM publication WHERE id = 1"
    ).fetchone()[0]

    if sequence - last < BATCH_SIZE:
        return

    saved_state = db.execute(
        "SELECT accumulator FROM publication WHERE id = 1"
    ).fetchone()[0]

    state = json.loads(saved_state)

    rows = db.execute(
        """
        SELECT answers
        FROM submissions
        WHERE seq > ? AND seq <= ?
        ORDER BY seq
        """,
        (last, sequence),
    ).fetchall()

    if len(rows) != sequence - last:
        raise RuntimeError(
            "The publication sequence is inconsistent."
        )

    for row in rows:
        answers = json.loads(row["answers"])
        incorporate(state, answers)

    summary = render(state, sequence, timestamp)

    snapshot = json.dumps(
        summary,
        separators=(",", ":"),
        allow_nan=False,
    )

    db.execute(
        """
        UPDATE publication
        SET through_seq = ?,
            accumulator = ?,
            summary = ?,
            published_at = ?
        WHERE id = 1
        """,
        (
            sequence,
            json.dumps(state, allow_nan=False),
            snapshot,
            timestamp,
        ),
    )
