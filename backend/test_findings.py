from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

try:
    import numpy as np
    import scipy  # The processing module also requires SciPy.
except ImportError:
    raise unittest.SkipTest("Install requirements-processing.txt to run the offline analysis tests.")

from screentime.config import BUNDLED_REPORT
from screentime.processing.catalog.helpers import Query
from screentime.processing.catalog.registry import generated_files, load_catalog, queries, write_catalog
from screentime.processing.sql_guard import execute
from screentime.processing.cohorts import standardized_difference
from screentime.processing.dataset import Profiles
from screentime.processing.models import evaluate, group_folds
from screentime.processing.numerics import Within, pearson
from screentime.processing.report_io import MEMBERS, add_manifest, new_zip, verify
from screentime.processing.relationships import categorical_measures, conditional
from screentime.processing.schema import lineage

X = "Daily_Screen_Hours"
Y = "Daily_Pickups"
G = "Age_Group"
H = "Environment"


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql, cls.inventory = load_catalog()

    def test_inventory_regenerates_and_code_minimum(self):
        self.assertEqual(set(self.sql), {q.key for q in queries()})
        self.assertEqual(len(self.sql), 1749)
        self.assertGreaterEqual(sum(r["code_lines"] for r in self.inventory.values()), 100000)
        self.assertEqual(len(set(self.sql.values())), len(self.sql))

    def test_edits_cannot_silently_change_generated_sql(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            for name, sql in generated_files().items():
                (path / name).write_text(sql)
            filename = path / "grouped.sql"
            original = filename.read_text()
            filename.write_text(original.replace("mean_value", "changed_mean", 1))
            with self.assertRaisesRegex(ValueError, "drift"):
                load_catalog(path)

    def test_generator_keeps_existing_file_targets_outside_the_catalog_safe(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            original = path / "original"
            original.write_text("keep")
            (path / "categorical.sql").symlink_to(original)
            with self.assertRaisesRegex(ValueError, "regular path"):
                write_catalog(path)
            self.assertEqual(original.read_text(), "keep")

    def test_grouped_median_and_denominators(self):
        p = Profiles((X, G), [[1, "A"], [2, "A"], [8, "A"], [9, "A"],
                     [None, "A"], [0, "B"], [None, "C"], [33, ""]], [], {}, 8)
        key = Query(f"grouped/{G}/{X}", "grouped", G, X).key
        with p.sql_connection() as db:
            groups = {row["cohort"]: row for row in execute(db, self.sql[key])}
        self.assertEqual(set(groups), {"A", "B", "C"})
        self.assertEqual(groups["A"]["median"], 5.)
        self.assertEqual(groups["A"]["q25_nearest_rank"], 1.)
        self.assertEqual(groups["A"]["q75_nearest_rank"], 8.)
        self.assertEqual(groups["A"]["profile_n"], 5)
        self.assertEqual(groups["A"]["missing_n"], 1)
        self.assertEqual(groups["B"]["mean_value"], 0.)
        self.assertIsNone(groups["C"]["median"])

    def test_numeric_pairs_handle_constant_and_incomplete_columns(self):
        p = Profiles((X, Y), [[1.2, 1], [1.2, 2], [1.2, 3],
                     [1.2, None], [None, 9]], [], {}, 5)
        with p.sql_connection() as db:
            row = execute(db, self.sql[f"numeric/{X}/{Y}"])[0]
        self.assertEqual(row["paired_n"], 3)
        self.assertIsNone(row["pearson_r"])
        self.assertIsNone(row["slope_y_on_x"])

    def test_categorical_sql_carries_zero_cells_and_reconciles_expected(self):
        p = Profiles((G, H), [["A", "Urban"], ["A", "Rural"],
                     ["A", "Rural"], ["B", "Urban"], ["B", None]], [], {}, 5)
        with p.sql_connection() as db:
            rows = execute(db, self.sql[f"categorical/{G}/{H}"])
        self.assertEqual(len(rows), 4)
        self.assertEqual(sum(r["cell_n"] for r in rows), 4)
        self.assertAlmostEqual(sum(r["expected_n"] for r in rows), 4.)
        self.assertEqual(sum(r["cell_n"] == 0 for r in rows), 1)

    def test_covariance_decomposition_and_correlation_reversal(self):
        x = np.array([1, 2, 3, 4, 5, 6], dtype=float)
        y = np.array([4, 5, 6, 1, 2, 3], dtype=float)
        groups = np.array(["A", "A", "A", "B", "B", "B"])
        total = np.mean((x - x.mean()) * (y - y.mean()))
        within, between = 0., 0.
        for group in set(groups):
            mask = groups == group
            a, b = x[mask], y[mask]
            weight = mask.mean()
            within += weight * np.mean((a - a.mean()) * (b - b.mean()))
            between += weight * (a.mean() - x.mean()) * (b.mean() - y.mean())
            self.assertGreater(np.corrcoef(a, b)[0, 1], 0.)
        self.assertLess(np.corrcoef(x, y)[0, 1], 0.)
        self.assertAlmostEqual(total, within + between)

    def test_extreme_overlap_keeps_percentile_ties_in_the_middle(self):
        data = [
            [1, 10], [1, 10], [2, 9], [3, 8], [4, 7],
            [5, 6], [6, 5], [7, 4], [8, 3], [9, 3], [10, 1],
        ]
        for values in np.asarray(data).T:
            low, high = np.percentile(values, [10, 90])
            middle = (values >= low) & (values <= high)
            self.assertTrue(middle[values == low].all())
            self.assertTrue(middle[values == high].all())
            self.assertEqual(sum(values < low) + sum(middle) + sum(values > high), len(data))

    def test_category_dependence(self):
        independent = np.array([[10, 10], [10, 10]])
        dependent = np.array([[20, 0], [0, 20]])
        chi2 = scipy.stats.chi2_contingency(independent, correction=False)[0]
        self.assertAlmostEqual(chi2, 0.)
        chi2 = scipy.stats.chi2_contingency(dependent, correction=False)[0]
        corrected_v = np.sqrt(chi2 / dependent.sum())
        self.assertAlmostEqual(corrected_v, 1.)