"""Build queries for pairs of numeric fields."""

from .helpers import label, name


def numeric_sql(query):
    x = name(query.left)
    y = name(query.right)

    return f"""
WITH paired AS MATERIALIZED (
    SELECT
        {x} AS x,
        {y} AS y
    FROM profiles
    WHERE {x} IS NOT NULL
      AND {y} IS NOT NULL
),

location AS (
    SELECT
        COUNT(*) AS paired_n,
        AVG(x) AS x_mean,
        AVG(y) AS y_mean,
        MIN(x) AS x_min,
        MAX(x) AS x_max,
        MIN(y) AS y_min,
        MAX(y) AS y_max
    FROM paired
),

moments AS (
    SELECT
        SUM((x - x_mean) * (x - x_mean)) AS xx,
        SUM((y - y_mean) * (y - y_mean)) AS yy,
        SUM((x - x_mean) * (y - y_mean)) AS xy,

        COUNT(*) FILTER (
            WHERE x >= x_mean AND y >= y_mean
        ) AS upper_both,

        COUNT(*) FILTER (
            WHERE x >= x_mean AND y < y_mean
        ) AS upper_x,

        COUNT(*) FILTER (
            WHERE x < x_mean AND y >= y_mean
        ) AS upper_y,

        COUNT(*) FILTER (
            WHERE x < x_mean AND y < y_mean
        ) AS lower_both

    FROM paired
    CROSS JOIN location
)

SELECT
    {label(query.left)} AS x_field,
    {label(query.right)} AS y_field,
    paired_n,
    x_mean,
    y_mean,
    x_min,
    x_max,
    y_min,
    y_max,

    CASE WHEN paired_n > 1
        THEN xx / (paired_n - 1)
    END AS x_variance,

    CASE WHEN paired_n > 1
        THEN yy / (paired_n - 1)
    END AS y_variance,

    CASE WHEN paired_n > 1
        THEN xy / (paired_n - 1)
    END AS covariance,

    CASE WHEN x_max > x_min
          AND y_max > y_min
          AND xx > 0
          AND yy > 0
        THEN max(
            -1.0,
            min(1.0, xy / sqrt(xx * yy))
        )
    END AS pearson_r,

    CASE WHEN x_max > x_min AND xx > 0
        THEN xy / xx
    END AS slope_y_on_x,

    CASE WHEN x_max > x_min AND xx > 0
        THEN y_mean - (xy / xx) * x_mean
    END AS intercept_y_on_x,

    upper_both,
    upper_x,
    upper_y,
    lower_both
FROM location
CROSS JOIN moments;
"""


def query_name(query):
    return f"{query.left} and {query.right}"