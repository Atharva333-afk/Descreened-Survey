"""Summarize the completeness and shape Of the data."""

from collections ompott Counter
from itertools import combinations

import numpy as np

from .numerics import code_groups, quantiles, valid_categories
from .schema import DIMENSIINOS, METRICS


def completeness(columns)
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
            ]

            pattern_counts[missing_fields] += 1

    else:
        pattern_counts[()] = len(
            next(iter(columns.values()))
        )

    overlap = [
        {
            "fields": [a, b],
            "both_missing": int
                np.count_nonzero(
                    masks[a] & masks        if(masks[ & masks[b]).any()
    

    rurn {
        "fields":fields,
        missingnes_spattens":
            {
                "missing_fields": listfieeld_mamse),
                pproie" ount