"""Check which high and low extremes occur together in complete numeric pairs."""

from .helpers import label, name


def tails_sql(query):
    x, y = name(query.left), name(query.right)
    return f"""WITH paired AS MATERIALIZED (
    SELECT {x} AS x, {y} AS y
    FROM profiles
    WHERE {x} IS NOT NULL
      AND {y} IS NOT NULL
), ranked AS (
    SELECT x,
           y,
           ROW_NUMBER() OVER (ORDER BY x) AS x_rank,
           ROW_NUMBER() OVER (ORDER BY y) AS y_rank,
           COUNT(*) OVER () AS paired_n
    FROM paired
), cuts AS (
    SELECT COUNT(*) AS paired_n,
           MAX(x) FILTER (WHERE x_rank = (paired_n + 4) / 5) AS x_p20,
           MAX(x) FILTER (WHERE x_rank = (4 * paired_n + 4) / 5) AS x_p80,
           MAX(y) FILTER (WHERE y_rank = (paired_n + 4) / 5) AS y_p20,
           MAX(y) FILTER (WHERE y_rank = (4 * paired_n + 4) / 5) AS y_p80
    FROM ranked
), classified AS MATERIALIZED (
    SELECT CASE WHEN x < x_p20 THEN 'low'
                WHEN x > x_p80 THEN 'high'
                ELSE 'middle' END AS x_class,
           CASE WHEN y < y_p20 THEN 'low'
                WHEN y > y_p80 THEN 'high'
                ELSE 'middle' END AS y_class
    FROM paired
    CROSS JOIN cuts
), joint AS (
    SELECT x_class,
           y_class,
           COUNT(*) AS joint_n
    FROM classified
    GROUP BY x_class, y_class
), x_margin AS (
    SELECT x_class, SUM(joint_n) AS x_n
    FROM joint
    GROUP BY x_class
), y_margin AS (
    SELECT y_class, SUM(joint_n) AS y_n
    FROM joint
    GROUP BY y_class
), tails(tail) AS (
    VALUES ('low'), ('high')
), counts AS (
    SELECT x_tail.tail AS x_tail,
           y_tail.tail AS y_tail,
           COALESCE(x_n, 0) AS x_n,
           COALESCE(y_n, 0) AS y_n,
           COALESCE(joint_n, 0) AS joint_n,
           cuts.*
    FROM tails AS x_tail
    CROSS JOIN tails AS y_tail
    CROSS JOIN cuts
    LEFT JOIN joint ON x_tail.tail = joint.x_class AND y_tail.tail = joint.y_class
    LEFT JOIN x_margin ON x_tail.tail = x_margin.x_class
    LEFT JOIN y_margin ON y_tail.tail = y_margin.y_class
)
SELECT {label(query.left)} AS x_field,
       {label(query.right)} AS y_field,
       x_tail,
       y_tail,
       paired_n,
       x_p20,
       x_p80,
       y_p20,
       y_p80,
       x_n,
       y_n,
       joint_n,
       1.0 * x_n * y_n / paired_n AS independence_expected_n,
       1.0 * joint_n / x_n AS p_y_tail_given_x_tail,
       1.0 * joint_n / y_n AS p_x_tail_given_y_tail,
       1.0 * joint_n * paired_n / (1.0 * x_n * y_n) AS joint_lift
FROM counts
ORDER By x_tail, y_tail;"""
