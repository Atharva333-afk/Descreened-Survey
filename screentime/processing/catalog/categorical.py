"""Build a query comparing two categorical fields."""

from .helpers import label, name


def categorical_sql(query):
    x = name(query.left)
    y = name(query.right)

    return f"""WITH observed AS MATERIALIZED (
    SELECT {x} AS x_level,
           {y} AS y_level,
           COUNT(*) AS cell_n
    FROM profiles
    WHERE {x} IS NOT NULL AND TRIM({x}) <> ''
      AND {y} IS NOT NULL AND TRIM({y}) <> ''
    GROUP BY {x}, {y}
), x_margins AS (
    SELECT x_level, SUM(cell_n) AS x_n
    FROM observed
    GROUP BY x_level
), y_margins AS (
    SELECT y_level, SUM(cell_n) AS y_n
    FROM observed
    GROUP BY y_level
), population AS (
    SELECT SUM(cell_n) AS paired_n
    FROM observed
), expected AS (
    SELECT x_level,
           y_level,
           COALESCE(cell_n, 0) AS cell_n,
           x_n,
           y_n,
           paired_n,
           1.0 * x_n * y_n / paired_n AS expected_n
    FROM x_margins
    CROSS JOIN y_margins
    CROSS JOIN population
    LEFT JOIN observed USING (x_level, y_level)
)
SELECT {label(query.left)} AS x_field,
       {label(query.right)} AS y_field,
       x_level,
       y_level,
       cell_n,
       x_n,
       y_n,
       paired_n,
       expected_n,
       1.0 * cell_n / x_n AS share_within_x,
       1.0 * cell_n / y_n AS share_within_y,
       (cell_n - expected_n) / sqrt(expected_n) AS pearson_residual,
       1.0 * cell_n / expected_n AS observed_expected_ratio
FROM expected
ORDER BY x_level, y_level;"""