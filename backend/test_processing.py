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


class ProcessingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sql = {}
        cls.inventory = {}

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
        p = Profiles((X, G), [[1, "A"], [2, "A"], [8, "A"], [9, "A"], [None, "A"], [0, "B"], [None, "C"], [3, ""]],
                     [], {}, 8)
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
        p = Profiles((X, Y), [[1.2, 1], [1.2, 2], [1.2, 3], [1.2, None], [None, 9]], [], {}, 5)
        with p.sql_connection() as db:
            row = execute(db, self.sql[f"numeric/{X}/{Y}"])[0]
        self.assertEqual(row["paired_n"], 3)
        self.assertIsNone(row["pearson_r"])
        self.assertIsNone(row["slope_y_on_x"])

    def test_categorical_sql_carries_zero_cells_and_reconciles_expected(self):
        p = Profiles((G, H), [["A", "Urban"], ["A", "Rural"], ["A", "Rural"], ["B", "Urban"], ["B", None]], [], {}, 5)
        with p.sql_connection() as db:
            rows = execute(db, self.sql[f"categorical/{G}/{H}"])
        self.assertEqual(len(rows), 4)
        self.assertEqual(sum(r["cell_n"] for r in rows), 4)
        self.assertAlmostEqual(sum(r["expected_n"] for r in rows), 4)
        self.assertEqual(next(r for r in rows if r["x_level"] == "B" and r["y_level"] == "Rural")["cell_n"], 0)

    def test_source_hash_and_profile_shape(self):
        p = Profiles.from_html(BUNDLED_REPORT)
        self.assertEqual((p.count, len(p.fields)), (10892, 53))
        with tempfile.TemporaryDirectory() as folder:
            changed = Path(folder) / "changed.html"
            changed.write_text("window.__P={};")
            with self.assertRaises(ValueError):
                Profiles.from_html(changed)


class DiagnosticTests(unittest.TestCase):
    def test_covariance_decomposition_and_direction_reversal(self):
        x = np.array([0., 1., 2., 10., 11., 12.])
        y = np.array([2., 1., 0., 12., 11., 10.])
        group = np.array(["A"] * 3 + ["B"] * 3)
        c = conditional(x, y, group, pearson(x, y))
        self.assertTrue(c["direction_reversal"])
        self.assertAlmostEqual(c["within_r"], -1.)
        self.assertAlmostEqual(c["total_covariance_population"], np.cov(x, y, ddof=0)[0, 1])
        self.assertAlmostEqual(c["leave_one_group_out_within_r"]["min"], 1.)

    def test_group_constant_is_exactly_undefined(self):
        groups = np.array(["large"] * 100 + ["small"] * 19)
        a = np.array([97.6] * 100 + [71.3] * 19)
        b = np.arange(119, dtype=float)
        conditional_report = Within.compute(a, b, groups)
        self.assertIsNone(conditional_report.pooled())
        self.assertIsNone(conditional_report.equal_group())
        self.assertEqual(conditional_report.xx.sum(), 0.)

    def test_support_weighting_distinguishes_unsupported_strata(self):
        x = np.array([0., 2., 8., 10., 100., 102.])
        levels = np.array(["A", "A", "B", "B", "A", "A"])
        strata = np.array(["paired"] * 4 + ["only-a"] * 2)
        result = standardized_difference(x, levels, strata, "A", "B", min_cell=2)
        self.assertEqual(result["standardized_difference_left_minus_right"], -8.)
        self.assertEqual(result["left_coverage"], .5)
        self.assertEqual(result["right_coverage"], 1.)

    def test_category_dependence_and_direct_lineage(self):
        independent = categorical_measures(np.array([[3, 3], [3, 3]]))
        dependent = categorical_measures(np.array([[5, 0], [0, 5]]))
        self.assertEqual(independent["corrected_cramers_v"], 0.)
        self.assertAlmostEqual(dependent["normalized_mi"], 1.)
        self.assertEqual(
            lineage("Daily_Screen_Hours", "Sleep_Duration_Hours"),
            "indirect_construction_link",
        )

    def test_group_holdout_separates_groups(self):
        group = np.repeat(list("abcdef"), 5)
        folds = group_folds(group, seed=5, splits=3)
        for label in np.unique(group):
            self.assertEqual(len(set(folds[group == label])), 1)
        x = np.arange(30, dtype=float).reshape(-1, 1)
        outcomes = evaluate(x, x[:, 0] * 3 - 1, folds, group)
        self.assertGreater(outcomes["skill_vs_training_mean"], .99)
        np.testing.assert_array_equal(folds, group_folds(group, seed=5, splits=3))


class ArtifactTests(unittest.TestCase):
    def test_verification_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "results.zip"
            with new_zip(target) as archive:
                for name in MEMBERS:
                    archive.writestr(name, "sample")
                add_manifest(archive, {"analysis_version": "test"})
            self.assertEqual(verify(target)["analysis_version"], "test")
            original = target.read_bytes()
            with self.assertRaises(FileExistsError), new_zip(target):
                self.fail("File should never be opened for overwrite.")
            self.assertEqual(target.read_bytes(), original)
            with ZipFile(target) as archive:
                data = {name: archive.read(name) for name in archive.namelist()}
            data["report.json"] = b"changed"
            damaged = Path(folder) / "damaged.zip"
            with ZipFile(damaged, "w") as archive:
                for name, content in data.items():
                    archive.writestr(name, content)
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                verify(damaged)
