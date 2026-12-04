from dataclasses import dataclass

import numpy as np


def is_text(value):
    return isinstance(value, str) and bool(value.strip())


def valid_categories(column):
    return np.fromiter(
        map(is_text, column),
        dtype=bool,
        count=len(column),
    )


def code_groups(column):
    labels, inverse = np.unique(column, return_inverse=True)
    counts = np.bincount(inverse, minlength=len(labels))
    return labels, inverse, counts


def group_mean(values, inverse, counts):
    _, mean = group_center(values, inverse, counts)
    return mean


def group_center(values, inverse, counts):
    # Starting from each group's first value helps with rounding.
    first = np.full(len(counts), len(values), dtype=int)
    np.minimum.at(first, inverse, np.arange(len(values)))

    origin = values[first]
    shifted = values - origin[inverse]

    delta = np.bincount(
        inverse,
        weights=shifted,
        minlength=len(counts),
    ) / counts

    centered = shifted - delta[inverse]
    means = origin + delta

    return centered, means


def coefficient(xx, yy, xy):
    if xx <= 0 or yy <= 0:
        return None

    return float(np.clip(xy / np.sqrt(xx * yy), -1, 1))


def pearson(x, y):
    if len(x) < 2 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return None

    a = x - x.mean()
    b = y - y.mean()

    return coefficient(
        np.dot(a, a),
        np.dot(b, b),
        np.dot(a, b),
    )


def quantiles(values, probabilities):
    return [
        float(value)
        for value in np.quantile(values, probabilities, method="linear")
    ]


@dataclass
class Within:
    n: int
    labels: np.ndarray
    counts: np.ndarray
    x_means: np.ndarray
    y_means: np.ndarray
    xx: np.ndarray
    yy: np.ndarray
    xy: np.ndarray

    @classmethod
    def compute(cls, x, y, groups):
        labels, index, counts = code_groups(groups)

        dx, mean_x = group_center(x, index, counts)
        dy, mean_y = group_center(y, index, counts)

        return cls(
            len(x),
            labels,
            counts,
            mean_x,
            mean_y,
            np.bincount(index, weights=dx * dx),
            np.bincount(index, weights=dy * dy),
            np.bincount(index, weights=dx * dy),
        )

    def pooled(self):
        return coefficient(
            self.xx.sum(),
            self.yy.sum(),
            self.xy.sum(),
        )

    def decomposition(self):
        within_cross = float(self.xy.sum())

        mean_x = np.average(self.x_means, weights=self.counts)
        mean_y = np.average(self.y_means, weights=self.counts)

        between_cross = float(
            np.dot(
                self.counts * (self.x_means - mean_x),
                self.y_means - mean_y,
            )
        )

        return {
            "within_covariance_population": within_cross / self.n,
            "between_covariance_population": between_cross / self.n,
            "total_covariance_population": (
                within_cross + between_cross
            ) / self.n,
        }

    def equal_group(self):
        return coefficient(
            np.mean(self.xx / self.counts),
            np.mean(self.yy / self.counts),
            np.mean(self.xy / self.counts),
        )

    def between(self):
        return pearson(self.x_means, self.y_means)

    def leave_one_out(self):
        total = np.array([
            self.xx.sum(),
            self.yy.sum(),
            self.xy.sum(),
        ])

        values = [
            coefficient(
                *np.maximum(
                    total - [a, b, c],
                    [0, 0, -np.inf],
                )
            )
            for a, b, c in zip(
                self.xx,
                self.yy,
                self.xy,
                strict=True,
            )
        ]

        finite = [value for value in values if value is not None]

        return {
            "defined": len(finite),
            "min": min(finite, default=None),
            "max": max(finite, efault=None),
        }