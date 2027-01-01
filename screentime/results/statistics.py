"""Calculate and update statistics from survey answers."""

import math

from ..survey.definition import REPORT_METRICS
from .policy import BANDS, DIMENSIONS, GROUP_METRICS, PAIRS


def add_metric(metrics, key, value):
    """Add one answer to a metric's count and total."""

    cell = metrics.setdefault(key, [0, 0.0])

    cell[0] += 1
    cell[1] += value


def add_pair(pairs, key, x, y):
    """Update the statistics for a pair of answers."""

    n, mx, my, xx, yy, xy = pairs.get(
        key,
        (0, 0.0, 0.0, 0.0, 0.0, 0.0),
    )

    n += 1

    dx, dy = x - mx, y - my

    mx += dx / n
    my += dy / n

    pairs[key] = [
        n,
        mx,
        my,
        xx + dx * (x - mx),
        yy + dy * (y - my),
        xy + dx * (y - my),
    ]


def correlation(pair):
    """Calculate Pearson's correlation for a pair of measures."""

    _, _, _, xx, yy, xy = pair

    if xx <= 0 or yy <= 0:
        return None

    # Keep small rounding errors inside the valid range.
    return round(max(-1.0, min(1.0, xy / math.sqrt(xx * yy))), 3)


def incorporate(state, answers):
    """Add one person's answers to the running statistics."""

    values = {
        **answers,
        "screenHours": answers["screenMinutes"] / 60,
    }

    # Update the total and count for each numeric measure.
    metrics = state.setdefault("metrics", {})

    for key in REPORT_METRICS:
        if key in values:
            add_metric(metrics, key, values[key])

    # Place the response in a daily screen-time band.
    bins = state.setdefault("bands", {})
    band = BANDS[min(4, int(answers["screenMinutes"] // 180))]
    bins[band] = bins.get(band, 0) + 1

    # Update the groups the respondent answered.
    groups = state.setdefault("groups", {})

    for key in DIMENSIONS:
        if key not in answers:
            continue

        multi = isinstance(answers[key], list)

        for label in (answers[key] if multi else [answers[key]]):
            cell = groups.setdefault(key, {}).setdefault(
                label,
                {
                    "n": 0,
                    "metrics": {},
                },
            )

            cell["n"] += 1

            # A single-choice group can also have averages.
            if not multi:
                for metric in GROUP_METRICS:
                    if metric in values:
                        add_metric(
                            cell["metrics"],
                            metric,
                            values[metric],
                        )

    # Update relationships where both answers are available.
    pairs = state.setdefault("pairs", {})

    for key, (x, y) in PAIRS.items():
        if x in values and y in values:
            add_pair(pairs, key, values[x], values[y])
