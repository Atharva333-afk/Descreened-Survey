import unittest

try:
    import numpy as np
except ImportError:
    raise unittest.SkipTest("Install requirements-processing.txt to run the adjustment tests.")

from screentime.processing.adjustment import analyze_design, remove_effects
from screentime.processing.overlap import overlap_contrast
from screentime.processing.schema import METRICS


class AdjustmentTests(unittest.TestCase):
    def test_crossed_group_residual_matches_least_squares_on_imbalanced_cells(self):
        a = np.array(list("aaaabbbbbccccccc"))
        b = np.array(list("rrsstttssrrssttt"))
        rng = np.random.default_rng(56)
        matrix = rng.normal(size=(len(a), 3))
        residuals, status = remove_effects(matrix, a, b)
        design = np.column_stack([(a == level) for level in np.unique(a)]
                                 + [(b == level) for level in np.unique(b)])
        params, *_ = np.linalg.lstsq(design, matrix, rcond=None)
        self.assertTrue(status["converged"])
        np.testing.assert_allclose(residuals, matrix - design @ params, atol=1e-8)
        _, early = remove_effects(matrix, a, b, max_sweeps=1)
        self.assertFalse(early["converged"])

    def test_constant_field_after_adjustment_is_undefined(self):
        a = np.array(["A", "A", "B", "B", "A", "B"])
        b = np.array(["X", "X", "X", "Y", "Y", "Y"])
        columns = {field: np.arange(6, dtype=float) for field in METRICS}
        columns[METRICS[0]] = np.where(a == "A", 2., 4.)
        columns[METRICS[-1]][2] = np.nan
        report = analyze_design({**columns, "a": a, "b": b}, "a", "b")
        self.assertEqual(report["complete_cases"], 5)
        self.assertEqual(report["excluded_profiles"], 1)
        self.assertAlmostEqual(report["metrics"][0]["share_of_variance_remaining"], 0.)
        self.assertIsNone(report["pairs"][0]["both_controls_r"])

    def test_geographic_gap_decomposition_reconciles(self):
        left = np.array([12, 4, 6, 0])
        right = np.array([3, 10, 0, 1])
        lhs = np.array([[5.], [10.], [15.], [0.]])
        rhs = np.array([[4.], [9.], [0.], [16.]])
        support, raw, values = overlap_contrast(left, right, lhs, rhs)
        self.assertEqual(support["supported_templates"], 2)
        self.assertEqual(support["left_shared_n"], 16)
        self.assertEqual(support["right_shared_n"], 13)
        self.assertEqual(support["common_weight_total"], 7)
        np.testing.assert_allclose(values["within_template_component"], [1.])
        summed = values["coverage_component"] + values["composition_component"] + values["within_template_component"]
        np.testing.assert_allclose(raw, summed)
        no_overlap, _, missing = overlap_contrast(left, right, lhs, rhs, minimum=11)
        self.assertEqual(no_overlap["supported_templates"], 0)
        self.assertIsNone(missing)
