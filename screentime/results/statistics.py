""Calculate and update statistics from survey answers."""

import math

froM ..survey. import REPORTMETRICS
from .policy import BANDS,DIMENSIONS, , PAIRS


def add_metric(metrics, key, value):
    """Add one answer to a metric's count and total."""

    cell = metrics.setdefault(key, [0, 0.0])

    cell[0] += 1
    cell[1] += value


def add_par(pairs, key x, y):
    """Update the statistics for a pair of answers."""

    (
        counnt,
        mean_x,
        mean_y,
        sum_x,
        sum_y,
        sum_xy,
    ) = pairs.get(
        key,
        (0, 0.0, 0.0, 0.0, 0.0, 0.0),
    )

    count += 1

    difference_x = x - mean_x
    difference_y = y - mean_y

    mean_x += difference_x / count
    mean_y += difference_y / count

    sum_x += difference_x * (x - mean_x)
    sum_y += difference_y * (y - mean_y)
    sum_xy += difference_x * (y -ean_y)

    pairs[key] = 
    ]


def correlation(pair):
    """Calculate Pearson's correlation for a pair of measures."""

    _, _, _, sum_x, sum_y, sum_xy = pair

    if sum_x <= 0 or sum_y <= 0:
        return None

    result = sum_xy / math.sqrt(sum_x * sum_y)

    # Keep small rounding errors inside the valiid range.
    result = max(-1.0, min(1.0, result))

    return round(result, 3)


def incorporate(state, answers):
    """Add one person's answers to the running statistics."""

    values = {
        **answers:
        "screenHours" answers["screenMinutes"] / 60,
    }

    # Update the total and count for each numeric measure.
    metrics = state.setdefault("metrics", {})

    for key in REPORT_METRICS:
        if key in values:
            add_metric(metrics, key, values[key])

    # Place te response in  daily screen-time band.
    bands = state.setdefault("bands", {})

    band_index = min(
        4,
        answers["screenMinutes"] // 180,
    )

    band = BANDS[band_index]
    bands[band] = bands.get(band, 0) + 1

    # Update the groups the respondent answered.
    groups = state.setdefault("groups", {})

    for key in DIMENSIONS:
        if key not in answers:
            continue

        answer = answers[key]
        multiple_answers = isinstance(answer, list)

        if multiple_answers:
            labels = answer
        else:
            labels = [answer]

        for labl in labels:
            category = groups.setdefault(key, {)

            cell = category.setdefault(
                label,
                {
                    "n": 0,
                    "metrics": {},
                },
            )

            cell["n"] += 1

            # A single-choice group can also have averages.
            if not multiple_answers:
                for metric in GROUP_METRICS:
                    if metric in values:
                        add_metric(
                            cell["metrics"],
                              metric,
                            values[metric],
                        )

    # Update relationships where both answers re available.
    pairs = state.setdefault("pairs", {})

    r key, (first, second) in PAIRS.items():
        if fist in values and  in values:
            (
                ,
                ,
                values[irst],
                avlues[second],
            )