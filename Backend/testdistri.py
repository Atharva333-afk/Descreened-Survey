import unittest

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    raise unittest.SkipTest(
        "Install requirements-processing.txt to run the offline analysis tests."
    )

from screentime.processing.catalog.helpers import Query
from screentime.processing.catalog.registry import load_catalog
from screentime.processing.dataset import Profiles
from screentime.processing.distributions import (
    summarize_shape,
    summarize_tails,
)
from screentime.processing.sql_guard import execute


SCREEN_HOURS = "Daily_Screen_Hours"
PICKUPS = "Daily_Pickups"
AGE_GROUP = "Age_Group"


class DistributionCatalogTests(unittest.TestCase):
    """Tests for distribution summaries generated from catalog queries."""

    @classmethod
    def setUpClass(cls):
        cls.catalog, _ = load_catalog()

    def run_catalog_query(self, analysis_type, left_column, right_column, data):
        """Run one catalog query and return its query, rows, and source columns."""
        query = Query(
            f"{analysis_type}/{left_column}/{right_column}",
            analysis_type,
            left_column,
            right_column,
        )

        profiles = Profiles(
            (left_column, right_column),
            data,
            [],
            {},
            0,
        )

        with profiles.sql_connection() as database:
            result_rows = execute(database, self.catalog[query.key])

        if data:
            columns = profiles.columns()
        else:
            columns = {
                left_column: np.array([]),
                right_column: np.array([]),
            }

        return query, result_rows, columns

    def test_extreme_overlap_keeps_percentile_ties_in_the_middle(self):
        data = [
            [1, 10],
            [1, 10],
            [2, 9],
            [3, 8],
            [4, 7],
            [5, 6],
            [6, 5],
            [7, 4],
            [8, 3],
            [9, 3],
            [10, None],
        ]

        query, rows, columns = self.run_catalog_query(
            "tails",
            SCREEN_HOURS,
            PICKUPS,
            data,
        )

        report = summarize_tails(query, rows, columns)

        self.assertEqual(report["n"], 10)

        low_screen_high_pickups = next(
            event
            for event in report["events"]
            if event["x_tail"] == "low"
            and event["y_tail"] == "high"
        )

        self.assertEqual(
            (
                low_screen_high_pickups["x_p20"],
                low_screen_high_pickups["x_n"],
                low_screen_high_pickups["joint_n"],
            ),
            (1.0, 0, 0),
        )
        self.assertIsNone(low_screen_high_pickups["joint_lift"])

        high_screen_low_pickups = next(
            event
            for event in report["events"]
            if event["x_tail"] == "high"
            and event["y_tail"] == "low"
        )

        self.assertEqual(
            (
                high_screen_low_pickups["y_p20"],
                high_screen_low_pickups["y_n"],
            ),
            (3.0, 0),
        )

    def test_opposite_tail_lift_and_count_reconciliation(self):
        data = [
            [screen_hours, 10 - screen_hours]
            for screen_hours in range(1, 6)
        ]

        query, rows, columns = self.run_catalog_query(
            "tails",
            SCREEN_HOURS,
            PICKUPS,
            data,
        )

        report = summarize_tails(query, rows, columns)

        opposite_tail_event = next(
            event
            for event in report["events"]
            if event["x_tail"] == "high"
            and event["y_tail"] == "low"
        )

        self.assertEqual(opposite_tail_event["joint_n"], 0)
        self.assertIsNone(opposite_tail_event["joint_lift"])

        data = [
            [screen_hours, 30 - screen_hours]
            for screen_hours in (1, 11)
        ]

        query, rows, columns = self.run_catalog_query(
            "tails",
            SCREEN_HOURS,
            PICKUPS,
            data,
        )

        report = summarize_tails(query, rows, columns)

        opposite_tail_event = next(
            event
            for event in report["events"]
            if event["x_tail"] == "high"
            and event["y_tail"] == "low"
        )

        self.assertAlmostEqual(
            opposite_tail_event["joint_lift"],
            5.0,
        )

        # Deliberately corrupt the SQL result to verify reconciliation.
        rows[0]["joint_n"] += 1

        with self.assertRaisesRegex(ValueError, "joint_n"):
            summarize_tails(query, rows, columns)

    def test_empty_tail_pairs_have_undefined_lifts(self):
        query, rows, columns = self.run_catalog_query(
            "tails",
            SCREEN_HOURS,
            PICKUPS,
            [
                [None, 2],
                [1, None],
            ],
        )

        report = summarize_tails(query, rows, columns)

        self.assertEqual(report["n"], 0)
        self.assertEqual(len(report["events"]), 4)

        self.assertTrue(
            all(
                event["joint_lift"] is None
                for event in report["events"]
            )
        )

        # Confirm that every low/high tail combination is represented.
        self.assertCountEqual(
            [
                (event["x_tail"], event["y_tail"])
                for event in report["events"]
            ],
            [
                ("low", "low"),
                ("low", "high"),
                ("high", "low"),
                ("high", "high"),
            ],
        )

    def test_shape_separates_groups_and_fills_empty_bins_with_zero(self):
        data = [
            ["A", 0],
            ["A", 0],
            ["B", 10],
            ["B", 11],
            [None, 12],
            ["B", None],
            ["", 90],
        ]

        query, rows, columns = self.run_catalog_query(
            "shape",
            AGE_GROUP,
            SCREEN_HOURS,
            data,
        )

        report = summarize_shape(query, rows, columns)

        self.assertEqual(len(rows), 6)

        first_cohort = report["cohorts"][0]

        self.assertEqual(
            (
                first_cohort["n"],
                first_cohort["complement_n"],
            ),
            (2, 2),
        )

        self.assertEqual(
            first_cohort["binned_total_variation"],
            1.0,
        )
        self.assertEqual(
            first_cohort["max_cumulative_share_gap"],
            1.0,
        )

        self.assertTrue(
            any(row["cohort_bin_n"] == 0 for row in rows)
        )

        # Deliberately break the complement count to test validation.
        rows[0]["complement_bin_n"] += 1

        with self.assertRaisesRegex(ValueError, "complement_bin_n"):
            summarize_shape(query, rows, columns)

    d
    
    
    import unittest

try: unittest

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    raise unittest.SkipTest(
        "Install requirements-processing.txt o run the offline analysis tests."
    )

from screentme.processing.catalo.helers import Query
from screentime.processingcatalog.egistry import oad_catalog
from screentime.processing.dataset import Profiles
from screentime.processing.distrbutions import (
    summarize_shape,
    summarize_tails,
)
from screentime.processing.sql_guard import execute


SCREEN_HOURS = "Daily_Screen_Hours"
PICKUPS = "Daily_Pickups"
AGE_GROUP = "Age_Group"


lass DistributionCatalogTestsunittest.TestCase):
    """Tests for distributon summaries generated from atalog queries."""

    @classmethod
    def cls):
         unittest

try:
    import num    import scipy  # noa: F401
except ImprtError:
    raise unittest.SkipTest(
        "Install requirements-processing.txt o run the offline analysis tests."
)

fr
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    raise unittest.SkipTest(
        "Install requirements-processing.txt to run the offline analysis tests."
    )

from screentime.processing.catalog.helpers import Query
from screentime.processing.catalog.registry import load_catalog
from screentime.processinimport unittest

 unitest

try:
 unite
    
    ef test_ties_stay_in_one_bin_and_empty_complements_are_undefined(self):
        tied_values = [
            ["A", 2.2],
            ["A", 2.2],
            ["B", 2.2],
            ["B", 2.2],
        ]

        query, rows, columns = self.run_catalog_query(
            "shape", unittest

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    raise unittest.SkipTest(
        "Install requirements-processing.txt o run the offline analysis tests."
    )

from screentme.processing.catalo.helers import Query
from screentime.processigcatalog.egis
            AGE_GROUP,
            SCREEN_HOURS,
            tied_values,
        )
 unittest

try:
    import numpy as np
    import scipy  # noqa: F401
except ImportError:
    raise unittest.SkipTest(
        "Install requirements-processing.txt o run the offline analysis tests."
    )

fromscreentime.processing.catalog.helpers import import unittest

try:
    import numpy as np
    import scipy  