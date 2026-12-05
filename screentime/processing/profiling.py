"""Summarize the completeness and shape of the data."""

from collections import Counter
from itertools import combinations

import numpy as np

from .numerics import code_groups, quantiles, valid_categories
from .schema import DIMENSIONS, METRICS


def completeness(columns):
    fields = []
    masks = {}

    for field, values in columns.items():
        if field in METRICS:
            valid = np.isfinite(values)
        else:
            valid = valid_categories(values)

        masks[field] = ~valid

        fields.append({
            "field": field,
            "observed": int(valid.sum()),
            "missing": int((~valid).sum()),
            "distinct": int(
                len(np.unique(values[valid]))
            ),
        })

    pattern_counts = Counter()

    incomplete = [
        field
        for field, missing in masks.items()
        if missing.any()
    ]

    if incomplete:
        patterns = zip(
            *(masks[field] for field in incomplete),
            strict=True,
        )

        for pattern in patterns:
            missing_fields = tuple(
                field
                for field, absent in zip(
                    incomplete,
                    pattern,
                    strict=True,
                )
                if absent
            )

            pattern_counts[missing_fields] += 1

    else:
        pattern_counts[()] = len(
            next(iter(columns.values()))
        )

    overlap = [
        {
            "fields": [a, b],
            "both_missing": int(
                np.count_nonzero(masks[a] & masks[b])
            ),
        }
        for a, b in combinations(incomplete, 2)
        if (masks[a] & masks[b]).any()
    ]

    return {
        "fields": fields,
        "missingness_patterns": [
            {
                "missing_fields": list(field_names),
                "profiles": count,
            }
            for field_names, count in pattern_counts.most_common()
        ],
        "missing_overlap": overlap,
    }


def describe(values):
    valid = values[np.isfinite(values)]
    if not len(valid):
        return {"n": 0}
    p10, p25, p50, p75, p90 = quantiles(
        valid,
        [0.10, 0.25, 0.50, 0.75, 0.90],
    )
    return {
        "n": int(len(valid)),
        "mean": float(valid.mean()),
        "sd": float(valid.std(ddof=1)) if len(valid) > 1 else 0.0,
        "min": float(valid.min()),
        "p10": p10,
        "p25": p25,
        "median": p50,
        "p75": p75,
        "p90": p90,
        "max": float(valid.max()),
    }


def category_profiles(columns):
    result = {}
    for dimension in DIMENSIONS:
        values = columns[dimension]
        valid = valid_categories(values)
        labels, _, counts = code_groups(values[valid])
        total = int(counts.sum())
        result[dimension] = [
            {
                "label": str(label),
                "n": int(count),
                "share": float(count / total) if total else 0.0,
            }
            for label, count in sorted(
                zip(labels, counts, strict=True),
                key=lambda item: (-item[1], item[0]),
            )
        ]
    return result
