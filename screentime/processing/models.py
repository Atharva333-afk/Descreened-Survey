"""Run holdout and resampling checks on the real survey answers."""

from collections import defaultdict

import numpy as np

from .numerics import code_groups, pearson, valid_categories


PREDICTORS = (
    "Daily_Screen_Hours",
    "Daily_Pickups",
    "Avg_Session_Duration_Minutes",
    "Night_Use_Pct",
    "Digital_Wellbeing_Index",
    "School_Screen_Use_Minutes",
    "AI_Assisted_School_Use_Minutes",
    "Offline_STEM_Interest_Score",
)

TASKS = {
    "model_sleep_from_documented_inputs": (
        "Sleep_Score",
        (
            "Daily_Screen_Hours",
            "Night_Use_Pct",
            "Digital_Wellbeing_Index",
        ),
    ),
    "model_sleep_without_documented_numeric_inputs": (
        "Sleep_Score",
        (
            "Daily_Pickups",
            "Avg_Session_Duration_Minutes",
            "Offline_STEM_Interest_Score",
        ),
    ),
    "model_ai_school_minutes": (
        "AI_Assisted_School_Use_Minutes",
        (
            "Daily_Screen_Hours",
            "School_Screen_Use_Minutes",
            "Night_Use_Pct",
        ),
    ),
    "model_screen_time_from_usage": (
        "Daily_Screen_Hours",
        (
            "Daily_Pickups",
            "Avg_Session_Duration_Minutes",
            "School_Screen_Use_Minutes",
            "Night_Use_Pct",
        ),
    ),
}


def profile_folds(n, seed, splits):
    rng = np.random.default_rng(seed)
    folds = np.empty(n, dtype=int)

    folds[rng.permutation(n)] = np.arange(n) % splits

    return folds


def group_folds(groups, seed, splits):
    labels, inverse, counts = code_groups(groups)

    if len(labels) < splits:
        return None

    rng = np.random.default_rng(seed)
    order = rng.permutation(len(counts))

    ranked = order[
        np.argsort(-counts[order], kind="stable")
    ]

    mapping = np.empty(len(labels), dtype=int)
    load = np.zeros(splits, dtype=int)

    for index in ranked:
        chosen = np.argmin(load)
        mapping[index] = chosen
        load[chosen] += counts[index]

    return mapping[inverse]


def fit_ridge(train_x, train_y, holdout_x, penalty):
    center = train_x.mean(axis=0)
    spread = train_x.std(axis=0)

    scales = np.where(spread > 0, spread, 1.0)

    a = (train_x - center) / scales
    b = train_y - train_y.mean()

    beta = np.linalg.solve(
        a.T @ a + penalty * np.eye(a.shape[1]),
        a.T @ b,
    )

    return (
        (holdout_x - center) / scales @ beta
        + train_y.mean()
    )


def score(actual, centroid, estimate):
    error = actual - estimate
    baseline_error = actual - centroid

    baseline_sse = np.dot(
        baseline_error,
        baseline_error,
    )

    return {
        "rmse": float(
            np.sqrt(np.mean(error * error))
        ),
        "mae": float(
            np.mean(np.abs(error))
        ),
        "baseline_rmse": float(
            np.sqrt(
                np.mean(baseline_error * baseline_error)
            )
        ),
        "skill_vs_training_mean": (
            float(
                1 - np.dot(error, error) / baseline_sse
            )
            if baseline_sse > 0
            else None
        ),
    }


def evaluate(
    x,
    y,
    folds,
    groups=None,
    penalty=1.0,
):
    predictions = np.empty(len(y))
    baseline = np.empty(len(y))
    fold_info = []

    for fold in np.unique(folds):
        holdout = folds == fold
        train = ~holdout

        if groups is not None:
            overlap = set(groups[train]).intersection(
                groups[holdout]
            )

            if overlap:
                raise ValueError(
                    "Group leaked across a holdout split."
                )

        predictions[holdout] = fit_ridge(
            x[train],
            y[train],
            x[holdout],
            penalty,
        )

        baseline[holdout] = y[train].mean()

        fold_info.append({
            "holdout_n": int(holdout.sum()),
            "train_n": int(train.sum()),
            "holdout_groups": (
                len(set(groups[holdout]))
                if groups is not None
                else None
            ),
            **score(
                y[holdout],
                baseline[holdout],
                predictions[holdout],
            ),
        })

    return {
        "n": len(y),
        "ridge_penalty": penalty,
        **score(y, baseline, predictions),
        "folds": fold_info,
    }


def pca(columns):
    x = np.column_stack([
        columns[name]
        for name in PREDICTORS
    ])

    x = x[np.isfinite(x).all(axis=1)]

    if len(x) < 2:
        return {
            "n": len(x),
            "components": [],
        }

    spread = x.std(axis=0)
    active = spread > 0

    z = (
        x[:, active] - x[:, active].mean(axis=0)
    ) / spread[active]

    if not z.shape[1]:
        return {
            "n": len(x),
            "components": [],
        }

    _, singular, vectors = np.linalg.svd(
        z,
        full_matrices=False,
    )

    share = singular**2 / np.sum(singular**2)
    records = []

    for order, (weight, vector) in enumerate(
        zip(share, vectors, strict=True),
        1,
    ):
        if vector[np.argmax(np.abs(vector))] < 0:
            vector = -vector

        loadings = dict(
            zip(
                np.array(PREDICTORS)[active],
                vector.tolist(),
                strict=True,
            )
        )

        records.append({
            "component": order,
            "variance_share": float(weight),
            "standardized_loadings": loadings,
        })

    return {
        "n": len(x),
        "fields": list(PREDICTORS),
        "components": records,
    }


def model_report(columns, seed):
    records = {}

    for key, (target, variables) in TASKS.items():
        x = np.column_stack([
            columns[name]
            for name in variables
        ])

        y = columns[target]

        group_inputs = {
            "region_holdout": columns["Region_ID"],
            "template_holdout": columns["Usage_Template_ID"],
        }

        valid = (
            np.isfinite(y)
            & np.isfinite(x).all(axis=1)
        )

        for groups in group_inputs.values():
            valid &= valid_categories(groups)

        x = x[valid]
        y = y[valid]
        runs = {}

        if len(y) >= 5:
            runs["profile_holdout"] = evaluate(
                x,
                y,
                profile_folds(len(y), seed, 5),
            )

            for mode, groups in group_inputs.items():
                groups = groups[valid]
                folds = group_folds(groups, seed, 5)

                if folds is not None:
                    runs[mode] = evaluate(
                        x,
                        y,
                        folds,
                    )

        records[key] = runs

    return records


def resample_checks(columns, seed, replicates=100):
    rng = np.random.default_rng(seed)

    pairs = (
        ("Daily_Screen_Hours", "Sleep_Score"),
        ("Daily_Screen_Hours", "Daily_Pickups"),
        ("Night_Use_Pct", "Digital_Wellbeing_Index"),
        ("School_Screen_Use_Minutes", "AI_Assisted_School_Use_Minutes"),
    )

    results = []

    for left, right in pairs:
        x = columns[left]
        y = columns[right]
        valid = np.isfinite(x) & np.isfinite(y)
        x = x[valid]
        y = y[valid]

        samples = {"profile": []}
        labels, indexes, _ = code_groups(columns["Usage_Template_ID"][valid])

        for _ in range(replicates):
            idx = rng.integers(0, len(x), size=len(x))
            samples["profile"].append(pearson(x[idx], y[idx]))

        scenarios = {}
        for kind, vals in samples.items():
            clean = [v for v in vals if v is not None]
            if clean:
                p05, p50, p95 = np.quantile(clean, [0.05, 0.5, 0.95])
                scenarios[kind] = {
                    "replicates": len(clean),
                    "p05_p50_p95": [float(p05), float(p50), float(p95)],
                }

        results.append({
            "fields": [left, right],
            "scenarios": scenarios,
        })

    return results