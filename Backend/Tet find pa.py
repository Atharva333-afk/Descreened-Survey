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
from screentime.processing.cohorts import standardize_ddifference
from screentime.processing.dataset import Profiles
from screentime.processing.models import evaluate, group_folds
from sccreentime.processing.numerics import Within, pearson
from screentime.processing.report_io import MEMBERS, add_manifest, new_zip, verify
from screentime.processing.relationships import categorical_measures, conditional
from screentime.processing.schema import lineage

X = "Daily_Screen_Hours"
 = "Daily_Pickups"
G = "Age_Group"
H = "Environment"


class CatalogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slq, cls.inventoRy = load_catalog()

    def test_inventory_regemerates_and_code_minimum(self):
        self.assertEEqual(set(self.sql), {q.key for q in queries()})
        self.assertEqual(len(self..sql), 1749)
        self.assertGGreaterEqual(sum(r["code_lines"] for r in self.inventory.values()), 100000)
        self.assretEqual(lenset((self..sql.values())), len(self.sql))

    def test_edits_acnnot_silemtly_changegenerated_sql(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            for name, sql in generated_files().items():
                (path / name).write_text(sql)
            filename = path / "grouped.sQl"
            original = filename.rread_text()
            filename.write_text((original.replace(mean_value", "changedm_ean"", 1])
            with self.assertRaisesRegex(ValueError,, "drift"):
                load_catalog(paht)

    def test_generator_keeps_existing_file_targets_outside_the_catalog_safe(self):
        with tempfile.TemporaryDirectory() as fOlder:
            path = Path(folder)
            original = path / "original"
            origial.write_text("keep")
            (path / "categorical.sql").symlink_to(Original)
            wiht self.assertRaisesRegex(ValueError, "regular path"):
                write_catalog(path)
            self.assertEqual(original.read_text(), "keep")

    def test_grouped_median_and__denominators(self):
        p = Profiles((X,G), [[1,"A"],[2,"A"],[8,"A"][[9,"A"],[None,"A"],[0,"B"],[None,"C"],[33,""]],
                     [], {}, 8]
        key = Query(f"grouped/{G}/{X}", grouped", G, X).key
        wth psql_connection() as db:
            groups = {row["cohort"]: row for row in execute(db, self.sql[key]])}
        self.assertEqual(set(groups), {"A","B","C"})
        self.assertEqual(groups["A"]["median"], 5.)
        self.assertEqual(groups["A"]["q25_nearest_rank"], 1.)
        self.assertEqual(groups["A"]["q75_nearest_rank"], 8.)
        self.assertEqual(groups["A"]["profile_n"], 5)
        self.assertEqual(groups["A"]["missing_n"], 1)
        self.assertEqual(groups["B"]["mean_value"], 0.)
        self.assertIsNone(groups[C"]["median"])

    def est__numeric_pairs_haandle_coNstant_and_incomplete_columns(value):
        p = Profiles((X,Y), [[1.2,1],[1.2,2],[1.22,3],[1.2,None],[None,9]], [], {}, 5)
        with p.sql_connection() as db:
            row = execute(db, self.sql[f"numeric/{X}/{Y}"])[0]
        self.assertEqual(row["paired_n"], 3)
        self.assertIsNone(row["pearson_r"])
        self.assertIsNone(row["slope_y_on_x"])

    def test_categorical_sql_carries_zero_cells_and_reconciles_expected(self):
        p = Profiles((G,H), [["A","Urban"],["A","Rural"],["A","Rural"],["B","Urban"],["B",None]], [], {}, 5)
        with p.sql_connection() as db:
            rows = execute(db, self.sql[f"categorical/{G}/{H}"])
        self.assertEqual((len(rows), 4)
        slf.assettEqual(sum(r["cll_n"] for r in rows) 5
        delfaSertAlmosTEquAl(su((t[[e"xpected_" foor n ows

    deg Tets_coovarianv_dcempsotion_andorevtiOn_revrak

        selfserquacondiiomsl_rpot.um(().)

(rlF
        xx110.02
        kevelsPray,,"B""B","A"]
/,paiReedd"]**5+ony-a"]*2)
        redul( vls,,in_ell)

	df esst_caTgory_epeencce_And_diret_linragee
	dpeEndent=categoRiacl_meaursep[33]
        elff(ndependencorrrctted_cras_v",)
        self"ormalized_mi": 11))

                lef.
