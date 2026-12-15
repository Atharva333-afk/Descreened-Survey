"""Compare geographic groups across shared templates."""

from itertools import combinations

import numpy as np

from .numerics import code_groups, valid_categories
from .schema import CORE


MIN_CELL = 2


def overlap_contrast(
    left_counts,
    right_counts,
    left_means,
    right_means,
    *,
    minimum=MIN_CELL,
):
    """Break down the difference between two groups."""

    eligible = (
        (left_counts >= minimum)
        & (right_counts >= minimum)
    )

    left_total = int(left_counts.sum())
    right_total = int(right_counts.sum())

    left_shared = int(
        left_counts[eligible].sum()
    )

    right_shared = int(
        right_counts[eligible].sum()
    )

    raw = (
        np.average(
            left_means,
            weights=left_counts,
            axis=0,
        )
        - np.average(
            right_means,
            weights=right_counts,
            axis=0,
        )
    )

    coverage = {
        "left_n": left_total,
        "right_n": right_total,
        "left_shared_n": left_shared,
        "right_shared_n": right_shared,
        "left_shared_fraction": (
            left_shared / left_total
        ),
        "right_shared_fraction": (
            right_shared / right_total
        ),
        "supported_templates": int(
            eligible.sum()
        ),
    }

    if not eligible.any():
        return coverage, raw, None

    a = left_counts[eligible]
    b = right_counts[eligible]

    mean_a = left_means[eligible]
    mean_b = right_means[eligible]

    common_weights = np.minimum(a, b)

    same_support = (
        np.average(mean_a, weights=a, axis=0)
        - np.average(mean_b, weights=b, axis=0)
    )

    balanced = np.average(
        mean_a - mean_b,
        weights=common_weights,
        axis=0,
    )

    updated_coverage = {
        **coverage,
        "common_weight_total": int(
            common_weights.sum()
        ),
    }

    components = {
        "gap_on_supported_templates": same_support,
        "coverage_component": raw - same_support,
        "composition_component": same_support - balanced,
        "within_template_component": balanced,
    }

    return updated_coverage, raw, components


def geography_report(columns):
    matrix = np.column_stack([
        columns[field]
        for field in CORE
    ])

    continents = columns["Continent"]
    templates = columns["Usage_Template_ID"]

    eligible = (
        np.isfinite(matrix).all(axis=1)
        & valid_categories(continents)
        & valid_categories(templates)
    )

    geography, places, _ = code_groups(
        continents[eligible]
    )

    template_list, codes, _ = code_groups(
        templates[eligible]
    )

    shape = (
        len(geography),
        len(template_list),
    )

    counts = np.zeros(
        shape,
        dtype=int,
    )

    sums = np.zeros(
        (*shape, len(CORE))
    )

    np.add.at(
        counts,
        (places, codes),
        1,
    )

    np.add.at(
        sums,
        (places, codes),
        matrix[eligible],
    )

    totals = counts[:, :, None]

    means = np.divide(
        sums,
        totals,
        where=totals > 0,
        out=np.zeros_like(sums),
    )

    results = []

    for i, j in combinations(
        range(len(geography)),
        2,
    ):
        support, raw, components = overlap_contrast(
            counts[i],
            counts[j],
            means[i],
            means[j],
        )

        metrics = []

        for index, name in enumerate(CORE):
            metric = {
                "field": name,
                "raw_gap_left_minus_right": float(
                    raw[index]
                ),
            }

            if components is not None:
                metric.update({
                    key: float(values[index])
                    for key, values in components.items()
                })

            metrics.append(metric)

        results.append({
            "continents": [
                geography[i],
                geography[j],
            ],
            **support,
            "metrics": metrics,
        })

    return {
        "complete_profiles": int(
            eligible.sum()
        ),
        "excluded_profiles": int(
            (~eligible).sum()
        ),
        "minimum_profiles_per_template_per_continent": (
            MIN_CELL
        ),
        "weights": (
            "minimum_of_two_observed_cell_counts"
        ),
        "comparisons": results,
    }
