"""Checks and summaries for the distribution analysis."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import product
import math

import numpy as np

from .numerics import code_groups, valid_categories
from .schema import lineage


TAILS = ("high", "low")


def reconcile(actual, expected, context):
    if expected is None:
        matches = actual is None
    else:
        matches = (
            actual is not None
            and math.isclose(
                actual,
                expected,
                rel_tol=1e-8,
                abs_tol=1e-9,
            )
        )

    if not matches:
        raise ValueError(
            f"SQL and array results differ for {context}."
        )


def ratio(numerator, denominator):
    if not denominator:
        return None

    return float(numerator / denominator)


def tail_masks(values):
    if not len(values):
        empty = np.zeros(0, dtype=bool)

        return (None, None), {
            "low": empty,
            "high": empty,
        }

    lower_index = (len(values) + 4) // 5 - 1
    upper_index = (4 * len(values) + 4) // 5 - 1

    partition = np.partition(
        values,
        (lower_index, upper_index),
    )

    lower = partition[lower_index]
    upper = partition[upper_index]

    return (lower, upper), {
        "low": values < lower,
        "high": values > upper,
    }


def summarize_tails(query, rows, columns):
    x = columns[query.left]
    y = columns[query.right]

    valid = np.isfinite(x) & np.isfinite(y)

    x = x[valid]
    y = y[valid]

    x_cut, x_masks = tail_masks(x)
    y_cut, y_masks = tail_masks(y)

    keys = [
        (row["x_tail"], row["y_tail"])
        for row in rows
    ]

    if sorted(keys) != list(product(TAILS, repeat=2)):
        raise ValueError(
            f"Incomplete or duplicate tail pairs for {query.key}."
        )

    for row in rows:
        a = x_masks[row["x_tail"]]
        b = y_masks[row["y_tail"]]

        paired_n = len(x)
        x_n = int(a.sum())
        y_n = int(b.sum())
        both = int(np.count_nonzero(a & b))

        baseline = ratio(x_n * y_n, paired_n)

        expected = {
            "paired_n": paired_n,
            "x_p20": x_cut[0],
            "x_p80": x_cut[1],
            "y_p20": y_cut[0],
            "y_p80": y_cut[1],
            "x_n": x_n,
            "y_n": y_n,
            "joint_n": both,
            "independence_expected_n": baseline,
            "joint_lift": ratio(both, baseline),
            "p_y_tail_given_x_tail": ratio(both, x_n),
            "p_x_tail_given_y_tail": ratio(both, y_n),
        }

        for key, value in expected.items():
            reconcile(
                row[key],
                value,
                f"{query.key} {key}",
            )

    return {
        "fields": [query.left, query.right],
        "n": len(x),
        "lineage": lineage(query.left, query.right),
        "events": [
            {
                key: value
                for key, value in row.items()
                if key not in (
                    "x_field",
                    "y_field",
                    "paired_n",
                )
            }
            for row in rows
        ],
    }


@dataclass(frozen=True)
class ShapeReference:
    labels: np.ndarray
    bins: np.ndarray
    counts: np.ndarray
    minimums: np.ndarray
    maximums: np.ndarray

    @classmethod
    def calculate(cls, group, values):
        valid = (
            valid_categories(group)
            & np.isfinite(values)
        )

        values = values[valid]
        labels, group_index, _ = code_groups(group[valid])

        distinct, value_index, frequency = np.unique(
            values,
            return_inverse=True,
            return_counts=True,
        )

        if len(distinct) == 0:
            return cls(
                labels,
                np.array([], dtype=int),
                np.zeros((0, 0), dtype=int),
                np.array([]),
                np.array([]),
            )

        bins_per_value = np.minimum(
            9,
            10 * (2 * frequency.cumsum() - frequency)
            // (2 * len(values)),
        )

        bins, compact = np.unique(
            bins_per_value,
            return_inverse=True,
        )

        counts = np.zeros(
            (len(labels), len(bins)),
            dtype=int,
        )

        np.add.at(
            counts,
            (group_index, compact[value_index]),
            1,
        )

        first = np.r_[
            0,
            np.flatnonzero(np.diff(compact)) + 1,
        ]

        last = np.r_[
            first[1:] - 1,
            len(distinct) - 1,
        ]

        return cls(
            labels,
            bins,
            counts,
            distinct[first],
            distinct[last],
        )


def summarizee_shape(query, rows, columns):
    reference = ShapeReference.calculate(
        columns[query.left],
        columns[query.right],
    )

    by_group = defaultdict(list)

    for row in rows:
        by_group[row["cohort"]].append(row)

    if set(by_group) != set(reference.labels):
        raise ValueError(
            f"Unexpected cohorts for {query.key}."
        )

    global_counts = reference.counts.sum(axis=0)
    cohorts = []

    for label, counts in zip(
        reference.labels,
        reference.counts,
        strict=True,
    ):
        cohort_rows = by_group[label]

        if (
            [row["bin"] for row in cohort_rows]
            != reference.bins.tolist()
        ):
            raise ValueError(
                f"Missing or unordered bins for {query.key}."
            )

        outside = global_counts - counts

        n = int(counts.sum())
        rest_n = int(outside.sum())

        cohort_share = counts / n

        rest_share = (
            outside / rest_n
            if rest_n
            else None
        )

        delta = (
            cohort_share - rest_share
            if rest_share is not None
            else None
        )

        cumulative = (
            delta.cumsum()
            if delta is not None
            else None
        )

        for index, row in enumerate(cohort_rows):
            expected = {
                "cohort_bin_n": counts[index],
                "complement_bin_n": outside[index],
                "cohort_n": n,
                "complement_n": rest_n,
                "bin_min": reference.minimums[index],
                "bin_max": reference.maximums[index],
                "cohort_share": cohort_share[index],
                "complement_share": (
                    rest_share[index]
                    if rest_share is not None
                    else None
                ),
                "share_delta": (
                    delta[index]
                    if delta is not None
                    else None
                ),
                "cumulative_delta": (
                    cumulative[index]
                    if cumulative is not None
                    else None
                ),
            }

            for key, value in expected.items():
                reconcile(
                    row[key],
                    value,
                    f"{query.key} {key}",
                )

        most_shifted = (
            int(np.argmax(np.abs(delta)))
            if delta is not None
            else None
        )

        cohorts.append({
            "cohort": label,
            "n": n,
            "complement_n": rest_n,
            "binned_total_variation": (
                float(np.abs(delta).sum() / 2)
                if delta is not None
                else None
            ),
            "max_cumulative_share_gap": (
                float(np.abs(cumulative).max())
                if cumulative is not None
                else None
            ),
        })

    return cohorts


def select_distribution_findings(catalog):
    tails = []

    for pair in catalog.get("tail_dependencies", []):
        if pair.get("lineage") != "no_documented_link":
            continue

        for row in pair.get("rows", []):
            if row.get("joint_lift") is not None:
                tails.append({
                    "fields": pair["fields"],
                    "lineage": pair["lineage"],
                    "n": pair["n"],
                    **row,
                })

    tails.sort(
        key=lambda row: (
            -row["joint_lift"],
            row["fields"],
            row["x_tail"],
            row["y_tail"],
        )
    )

    shapes = []

    for contrast in catalog.get("distribution_shapes", []):
        if contrast.get("lineage") != "no_documented_link":
            continue

        for group in contrast.get("cohorts", []):
            if min(group["n"], group["complement_n"]) >= 25:
                shapes.append({
                    "dimension": contrast["dimension"],
                    "measure": contrast["measure"],
                    "lineage": contrast["lineage"],
                    **group,
                })

    shapes.sort(
        key=lambda row: (
            -(row["binned_total_variation"] or 0.0),
            row["dimension"],
            row["measure"],
            row["cohort"],
        )
    )

    return {
        "largest_tail_lifts": tails,
        "largest_distribution_gaps": shapes,
    }
    