"""Check the structure and internal consistency of the dataset."""

from collections import Counter

import numpy as np

from .numerics import (
    code_groups,
    group_mean,
    quantiles,
    valid_categories,
)
from .schema import CONTEXT_FIELDS, CORE


def residual_check(observed, calculated, tolerance):
    mask = (
        np.isfinite(observed)
        & np.isfinite(calculated)
    )

    errors = observed[mask] - calculated[mask]

    if not len(errors):
        return {
            "n": 0,
            "tolerance": tolerance,
        }

    return {
        "n": len(errors),
        "tolerance": tolerance,
        "within_tolerance": int(
            np.count_nonzero(
                np.abs(errors) <= tolerance + 1e-10
            )
        ),
        "mean_signed_error": float(errors.mean()),
        "median_absolute_error": float(
            np.median(np.abs(errors))
        ),
        "max_absolute_error": float(
            np.abs(errors).max()
        ),
    }


def division(x, y):
    return np.divide(
        x,
        y,
        out=np.full_like(x, np.nan),
        where=y != 0,
    )


def formula_audit(columns):
    measures = [
        (
            "daily_minutes_vs_hours_times_60",
            "Daily_Screen_Minutes",
            columns["Daily_Screen_Hours"] * 60.0,
            0.35,
        ),
        (
            "pickup_minutes_vs_product",
            "Pickup_Implied_Minutes",
            (
                columns["Daily_Pickups"]
                * columns["Avg_Session_Duration_Minutes"]
            ),
            0.05,
        ),
        (
            "minutes_difference_vs_subtraction",
            "Minutes_Difference",
            (
                columns["Daily_Screen_Minutes"]
                - columns["Pickup_Implied_Minutes"]
            ),
            0.15,
        ),
        (
            "sessions_per_hour_vs_ratio",
            "Sessions_Per_Hour",
            division(
                columns["Daily_Pickups"],
                columns["Daily_Screen_Hours"],
            ),
            0.015,
        ),
        (
            "survey_sleep_hours_vs_documented_translation",
            "Sleep_Duration_Hours",
            4.5 + 0.04 * columns["Sleep_Score"],
            0.01,
        ),
    ]

    audits = {
        label: residual_check(
            columns[key],
            values,
            tolerance,
        )
        for label, key, values, tolerance in measures
    }

    totals = columns["Daily_Screen_Minutes"]
    implied = columns["Pickup_Implied_Minutes"]

    negative_reported = (
        columns["Minutes_Difference"] < 0
    )

    negative_recomputed = implied > totals

    audits["pickup_minutes_above_daily"] = {
        "n": int(
            np.count_nonzero(negative_recomputed)
        ),
        "n_above_60_minutes": int(
            np.count_nonzero(implied - totals > 60)
        ),
        "n_reported_negative_difference": int(
            np.count_nonzero(negative_reported)
        ),
        "negative_sign_disagreements": int(
            np.count_nonzero(
                negative_reported != negative_recomputed
            )
        ),
        "egative_recomputed_and_reported_zero": int(
            np.count_nonzero(
                negative_recomputed
                & (columns["Minutes_Difference"] == 0)
            )
        ),
    }

    audits["domain_order"] = {
        "ai_minutes_gt_school_minutes": int(
            np.count_nonzero(
                columns["AI_Assisted_School_Use_Minutes"]
                > columns["School_Screen_Use_Minutes"]
            )
        ),
        "school_minutes_gt_daily_minutes": int(
            np.count_nonzero(
                columns["School_Screen_Use_Minutes"]
                > totals
            )
        ),
        "night_share_outside_0_to_100": int(
            np.count_nonzero(
                (columns["Night_Use_Pct"] < 0)
                | (columns["Night_Use_Pct"] > 100)
            )
        ),
    }

    return audits


def duplicates(columns, fields):
    vectors = zip(
        *(columns[field] for field in fields),
        strict=True,
    )

    counts = np.array(
        list(Counter(vectors).values())
    )

    return {
        "fields": list(fields),
        "distinct_vectors": len(counts),
        "profiles_in_repeated_vectors": int(
            counts[counts > 1].sum()
        ),
        "extra_copies_beyond_one_per_vector": int(
            np.maximum(counts - 1, 0).sum()
        ),
        "largest_multiplicity": int(
            counts.max(initial=0)
        ),
    }


def assignment_checks(columns):
    checks = []

    for key, fields in CONTEXT_FIELDS.items():
        labels = columns[key]

        for field in fields:
            values = columns[field]

            if values.dtype != object:
                mask = np.isfinite(values)
            else:
                mask = valid_categories(values)

            cell_distinct = {}

            for label, value in zip(
                labels[mask],
                values[mask],
                strict=True,
            ):
                cell_distinct.setdefault(
                    label,
                    set(),
                ).add(value)

            counts = Counter(labels[mask])

            variable = {
                label
                for label, distinct in cell_distinct.items()
                if len(distinct) > 1
            }

            checks.append({
                "assignment_key": key,
                "field": field,
                "groups": len(cell_distinct),
                "groups_with_multiple_values": len(variable),
                "profiles_in_variable_groups": sum(
                    counts[label]
                    for label in variable
                ),
            })

    return checks
