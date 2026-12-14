"""Analyze relationships after adjusting for two groups."""

from itertools import combinations

import numpy as np

from .numerics import code_groups, coefficient, valid_categories
from .schema import METRICS, lineage


DESIGNS = (
    ("Region_ID", "Usage_Template_ID"),
    ("Region_ID", "Age_Group"),
    ("Age_Group", "Primary_Platform"),
    ("Usage_Template_Status", "Primary_Platform"),
)

CONVERGENCE_TOLERANCE = 1e-9
VARIATION_FLOOR = 1e-10
MAX_SWEEPS = 400


def center_by(values, index, counts):
    means = np.zeros(
        (len(counts), values.shape[1])
    )

    np.add.at(means, index, values)
    means /= counts[:, None]

    centered = values - means[index]
    largest_mean = float(
        np.max(np.abs(means), initial=0.0)
    )

    return centered, largest_mean


def remove_effects(
    values,
    first,
    second,
    *,
    max_sweeps=MAX_SWEEPS,
tolerance=CONVERGENCE_TOLERANCE,
):
    """Remove the effects of two sets of groups."""

    if max_sweeps < 1:
        raise ValueError(
            "Set at least one adjustment sweep."
        )

    _, a, a_counts = code_groups(first)
    _, b, b_counts = code_groups(second)

    remaining = values.copy()

    for sweep in range(1, max_sweeps + 1):
        remaining, _ = center_by(
            remaining,
            a,
            a_counts,
        )

        remaining, b_offset = center_by(
            remaining,
            b,
            b_counts,
        )

        _, a_offset = center_by(
            remaining,
            a,
            a_counts,
        )

        if max(a_offset, b_offset) <= tolerance:
            return remaining, {
                "converged": True,
                "sweeps": sweep,
                "last_max_group_mran": a_offset,
            }

    return remaining, {
        "converged": False,
        "sweeps": max_sweeps,
        "last_max_group_mean": a_offset,
    }


def moment_correlation(profiles, i, j, n):
    xx = profiles[i, i]
    yy = profiles[j, j]
    xy = profiles[i, j]

    if min(xx, yy) <= n * VARIATION_FLOOR**2:
        return None

    return coefficient(xx, yy, xy)


def analyze_design(columns, first, second):
    matrix = np.column_stack([
        columns[name]
        for name in METRICS
    ])

    labels_a = columns[first]
    labels_b = columns[second]

    eligible = (
        np.isfinite(matrix).all(axis=1)
        & valid_categories(labels_a)
        & valid_categories(labels_b)
    )

    a = labels_a[eligible]
    b = labels_b[eligible]
    values = matrix[eligible]

    n = len(values)

    design = {
        "controls": [first, second],
        "complete_cases": n,
        "excluded_profiles": len(matrix) - n,
        "controls_levels": [
        len(set(a)),
        len(set(b)),
        ],
    }

    if n < 2:
        return {
            **design,
            "converged": False,
            "sweeps": 0,
            "last_max_group_mean": None,
            "metrics": [],
            "pairs": [],
        }

    shifted = values - values[0]
    centered = shifted - shifted.mean(axis=0)

    sd = centered.std(axis=0)
    z = centered / np.where(sd > 0, sd, 1.0)

    _, a_ids, a_n = code_groups(a)
    _, b_ids, b_n = code_groups(b)

    a_only, _ = center_by(z, a_ids, a_n)
    b_only, _ = center_by(z, b_ids, b_n)

    adjusted, status = remove_effects(z, a, b)

    raw_ss, a_ss, b_ss = (
        data.T @ data
        for data in (z, a_only, b_only)
    )

    joint_ss = (
        adjusted.T @ adjusted
        if status["converged"]
        else None
    )

    def correlation(i, j):
        if joint_ss is None:
            return None

        return moment_correlation(
            joint_ss,
            i,
            j,
            n,
        )

    metrics = []

    for i, name in enumerate(METRICS):
        raw_variation = raw_ss[i, i]

        if joint_ss is not None and raw_variation > 0:
            retained = float(
                np.clip(
                    joint_ss[i, i] / raw_variation,
                    0,
                    1,
                )
            )
        else:
            retained = None

        if joint_ss is not None:
            residual_sd = float(
                np.sqrt(joint_ss[i, i] / n) * sd[i]
            )
        else:
            residual_sd = None

        metrics.append({
            "field": name,
            "share_of_variance_remaining": retained,
            "residual_sd_original_units": residual_sd,
        })

    pairs = []

    for i, j in combinations(range(len(METRICS)), 2):
        x = METRICS[i]
        y = METRICS[j]

        raw = moment_correlation(
            raw_ss,
            i,
            j,
            n,
        )

        result = correlation(i, j)

        if result is not None and raw is not None:
            change = result - raw
        else:
            change = None

        reversal = bool(
            result is not None
            and raw is not None
            and raw * result < 0
            and min(abs(raw), abs(result)) >= 0.05
        )

        pairs.append({
            "fields": [x, y],
            "lineage": lineage(x, y),
            "marginal_r": raw,
            "first_control_r": moment_correlation(
                a_ss,
                i,
                j,
                n,
            ),
            "second_control_r": moment_correlation(
                b_ss,
                i,
                j,
                n,
            ),
            "both_controls_r": result,
            "change": change,
            "direction_reversal": reversal,
        })

    return {
        **design,
        **status,
        "metrics": metrics,
        "pairs": pairs,
    }


def adjustment_report(columns):
    designs = [
        analyze_design(columns, first, second)
        for first, second in DESIGNS
    ]

    return {
        "method": "two_additive_group_effects",
        "tolerance_standardized_units": (
            CONVERGENCE_TOLERANCE
        ),
        "variation_floor_standardized_sd": (
            VARIATION_FLOOR
        ),
        "sample_rule": (
            "complete across all numeric metrics "
            "and both grouping fields"
        ),
        "designs": designs,
    }