"""Compare a category's distribution with all other observed categories."""

from .helpers import label, name


def shape_sql(query):
    group, value = name(query.left), name(query.right)
    return f"""WITH eligible AS MATERIALIZED (
    SELECT {group} AS cohort, {value} AS value
    FROM profiles
    WHERE {group} IS NOT NULL
      AND TRIM({group}) <> ''
      AND {value} IS NOT NULL
), frequency AS (
    SELECT value, COUNT(*) AS tied_n
    FROM eligible
    GROUP BY value
), ordering AS (
    SELECT value,
           tied_n,
           SUM(tied_n) OVER (ORDER BY value ROWS UNBOUNDED PRECEDING) AS cumulative_n,
           SUM(tied_n) OVER () AS observed_n
    FROM frequency
), bins AS MATERIALIZED (
    SELECT value,
           MIN(9, 10 * (2 * cumulative_n - tied_n) / (2 * observed_n)) AS bin
    FROM ordering
), cells AS MATERIALIZED (
    SELECT cohort, bin, COUNT(*) AS n
    FROM eligible
    JOIN bins USING (value)
    GROUP BY cohort, bin
), cohorts AS (
    SELECT cohort, SUM(n) AS cohort_n
    FROM cells
    GROUP BY cohort
), bin_totals AS (
    SELECT bin, MIN(value) AS bin_min, MAX(value) AS bin_max
    FROM bins
    GROUP BY bin
), bin_counts AS (
    SELECT bin, SUM(n) AS total_bin_n
    FROM cells
    GROUP BY bin
), population AS (
    SELECT SUM(cohort_n) AS observed_n
    FROM cohorts
), grid AS (
    SELECT cohorts.cohort,
           bin_totals.bin,
           bin_min,
           bin_max,
           cohort_n,
           observed_n - cohort_n AS complement_n,
           COALESCE(cells.n, 0) AS cohort_bin_n,
           total_bin_n - COALESCE(cells.n, 0) AS complement_bin_n
    FROM cohorts
    CROSS JOIN bin_totals
    JOIN bin_counts USING (bin)
    CROSS JOIN population
    LEFT JOIN cells ON cohorts.cohort = cells.cohort AND bin_totals.bin = cells.bin
), shares AS (
    SELECT *,
           1.0 * cohort_bin_n / cohort_n AS cohort_share,
           1.0 * complement_bin_n / complement_n AS complement_share
    FROM grid
)
SELECT {label(query.left)} AS dimension,
       {label(query.right)} AS measure,
       cohort,
       bin,
       bin_min,
       bin_max,
       cohort_n,
       complement_n,
       cohort_bin_n,
       complement_bin_n,
       cohort_share,
       complement_share,
       cohort_share - complement_share AS share_delta,
       SUM(cohort_share - complement_share) OVER (
           PARTITION BY cohort ORDER BY bin ROWS UNBOUNDED PRECEDING
       ) AS cumulative_delta
FROM shares
ORDER BY cohort, bin;"""