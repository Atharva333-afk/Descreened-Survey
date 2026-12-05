"""Analyze relationships between survey measures."""

from itertools import combinations

import numpy as np
from scipy.stats import kendalltau, rankdata

from .numerics import Within, pearson, valid_categories
from .schema import CONDITIONS, METRICS, lineage


def mutual_information(x, y):
    """Compare values after placing them into quantile bins."""

    if not len(x):
        return None

    x_cuts = np.unique(
        np.quantile(x, np.linspace(0, 1, 9))
    )[1:-1]

    y_cuts = np.unique(
        np.quantile(y, np.linspace(0, 1, 9))
    )[1:-1]

    counts = np.zeros((
        len(x_cuts) + 1,
        len(y_cuts) + 1,
    ))

    np.add.at(
        counts,
        (
            np.searchsorted(x_cuts, x, side="right"),
            np.searchsorted(y_cuts, y, side="right"),
        ),
        1,
    )

    return categorical_measures(counts)["normalized_mi"]


def categorical_measures(counts):
    n = counts.sum()

    rows = counts.sum(axis=1)
    cols = counts.sum(axis=0)

    counts = counts[rows > 0][:, cols > 0]
    r, c = counts.shape

    if not n or min(r, c) < 2:
        return {
            "n": int(n),
            "corrected_cramers_v": None,
            "normalized_mi": None,
            "expected_below_5_fraction": None,
        }

    observed = counts / n

    px = observed.sum(axis=1)
    py = observed.sum(axis=0)

    independent = px[:, None] * py[None, :]
    mask = observed > 0

    information = np.sum(
        observed[mask]
        * np.log(
            observed[mask] / independent[mask]
        )
    )

    hx = -np.sum(px * np.log(px))
    hy = -np.sum(py * np.log(py))

    phi2 = np.sum(
        (observed - independent) ** 2
        / independent
    )

    corrected = max(
        0,
        phi2 - (r - 1) * (c - 1) / (n - 1),
    )

    extent = min(
        r - 1 - (r - 1) ** 2 / (n - 1),
        c - 1 - (c - 1) ** 2 / (n - 1),
    )

    return {
        "n": int(n),
        "corrected_cramers_v": (
            float(np.sqrt(corrected / extent))
            if extent > 0
            else None
        ),
        "normalized_mi": float(
            np.clip(
                information / np.sqrt(hx * hy),
                0,
                1,
            )
        ),
        "expected_below_5_fraction": float(
            np.mean(independent * n < 5)
        ),
    }


def conditional(x, y, group, pooled_all):
    valid = valid_categories(group)

    if valid.sum() < 2:
        return {
            "n": int(valid.sum()),
            "groups": len(set(group[valid])),
            "within_r": None,
        }

    a = x[valid]
    b = y[valid]
    labels = group[valid]

    parts = Within.compute(a, b, labels)

    marginal = pearson(a, b)
    within = parts.pooled()

    eligible = (
        (parts.counts >= 25)
        & (parts.xx > 0)
        & (parts.yy > 0)
    )

    supported = int(
        parts.counts[eligible].sum()
    )

    if marginal is not None:
        opposite = int(
            parts.counts[
                eligible & (parts.xy * marginal < 0)
            ].sum()
        )
    else:
        opposite = 0

    if within is not None and pooled_all is not None:
        change = within - pooled_all
    else:
        change = None

    reversal = bool(
        marginal is not None
        and within is not None
        and abs(marginal) >= 0.05
        and abs(within) >= 0.05
        and marginal * within < 0
    )

    return {
        "n": len(a),
        "groups": len(parts.labels),
        "marginal_r_same_rows": marginal,
        "within_r": within,
        "equal_group_within_r": parts.equal_group(),
        "equal_group_mean_r": parts.between(),
        "change_from_all_rows": change,
        "direction_reversal": reversal,
        "groups_with_defined_r_and_n_ge_25": int(
            eligible.sum()
        ),
        "profiles_in_those_groups": supported,
        "opposite_direction_share_supported": (
            opposite / supported
            if supported
            else None
        ),
        "leave_one_group_out_within_r": (
            parts.leave_one_out()
        ),
        **parts.decomposition(),
    }


def numeric_pairs(columns, conditions=CONDITIONS):
    condition_values = {
        field: columns[field]
        for field in conditions
    }

    records = []

    for left, right in combinations(METRICS, 2):
        a = columns[left]
        b = columns[right]

        mask = np.isfinite(a) & np.isfinite(b)

        x = a[mask]
        y = b[mask]

        r = pearson(x, y)

        if r is not None:
            tau = kendalltau(x, y).statistic
            spearman = pearson(
                rankdata(x),
                rankdata(y),
            )
        else:
            tau = np.nan
            spearman = None

        conditional_results = {
            name: conditional(
                x,
                y,
                group[mask],
                r,
            )
            for name, group in condition_values.items()
        }

        records.append({
            "fields": [left, right],
            "n": len(x),
            "lineage": lineage(left, right),
            "pearson": r,
            "spearman": spearman,
            "kendall_tau_b": (
                float(tau)
                if np.isfinite(tau)
                else None
            ),
            "quantile_bin_normalized_mi": (
                mutual_information(x, y)
            ),
            "conditional": conditional_results,
        })

    return records
