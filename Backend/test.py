import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile, ZipInfo

from screentime.processing.authentication import generate_key, read_key
from screentime.processing.files import private_output, regular_input
from screentime.processing.report_compare import compare
from screentime.processing.report_io import AUTH_TAG, MEMBERS, add_manifest, new_zip, strict_json, verify


class ProtectedFilesTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)

    def test_fifo_and_symlink_are_denied(self):
        target = self.root / "input"
        target.write_text("regular")
        link = self.root / "link"
        link.symlink_to(target)
        with self.assertRaises(OSError), regular_input(link, 32):
            self.fail("Opened a symlink.")
        fifo = self.root / "fifo"
        os.mkfifo(fifo)
        with self.assertRaisesRegex(ValueError, "regular file"), regular_input(fifo, 32):
            self.fail("Opened a FIFO.")

    def test_output_race_preserves_the_winner_and_removes_temporary_files(self):
        target = self.root / "output"
        with self.assertRaises(FileExistsError), private_output(target) as stream:
            stream.write(b"intended")
            target.write_text("other writer")
        self.assertEqual(target.read_text(), "other writer")
        self.assertEqual(list(self.root.iterdir()), [target])
        target.unlink()
        target.symlink_to(self.root / "unrelated")
        with self.assertRaises(FileExistsError), private_output(target):
            self.fail("Accepted an existing dangling symlink.")

    def test_keys_are_private_and_have_the_required_length(self):
        target = self.root / "key"
        generate_key(target)
        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
        self.assertEqual(len(read_key(target)), 32)
        with self.assertRaises(FileExistsError):
            generate_key(target)
        target.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "private"):
            read_key(target)
        target.chmod(0o600)
        target.write_bytes(bytes(31))
        with self.assertRaisesRegex(ValueError, "32-byte"):
            read_key(target)


class ReportBoundaryTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(directory)

    def make_report(self, name, rows=None, key=None, source="a" * 64):
        path = self.root / name
        identity = {"source": {"kind": "historical_modeled", "sha256": source}, "version": "fixture"}
        with new_zip(path) as archive:
            archive.writestr("summary.md", "# Fixture")
            archive.writestr("report.json", "{}")
            archive.writestr("catalog-results.jsonl",
                             "\n".join(json.dumps(row) for row in rows or []) + ("\n" if rows else ""))
            add_manifest(archive, identity, key)
        return path

    def rewrite(self, src, name, edits):
        target = self.root / name
        with ZipFile(src) as before, ZipFile(target, "w") as after:
            for item in before.infolist():
                replacement = edits.get(item.filename, before.read(item))
                if replacement is not None:
                    after.writestr(item.filename, replacement)
        return target

    def test_authentication_requires_expected_key_and_rejects_marked_unsigned(self):
        key = bytes(range(32))
        signed = self.make_report("signed.zip", key=key)
        self.assertEqual(verify(signed, key)["version"], "fixture")
        with self.assertRaisesRegex(ValueError, "authentication key is required"):
            verify(signed)
        with self.assertRaisesRegex(ValueError, "authentication failed"):
            verify(signed, b"z" * 32)
        unsigned = self.rewrite(signed, "unsigned.zip", {AUTH_TAG: None})
        with self.assertRaisesRegex(ValueError, "Expected an authenticated report"):
            verify(unsigned, key)

    def test_authentication_covers_manifest_and_verified_members(self):
        key = bytes(range(32))
        original = self.make_report("signed.zip", key=key)
        with ZipFile(original) as archive:
            manifest = archive.read("manifest.json")
        changed_manifest = self.rewrite(original, "altered-manifest.zip",
                                        {"manifest.json": manifest.replace(b"fixture", b"changed")})
        with self.assertRaisesRegex(ValueError, "authentication failed"):
            verify(changed_manifest, key)
        changed_body = self.rewrite(original, "altered-body.zip", {"summary.md": "# Changed"})
        with self.assertRaisesRegex(ValueError, "checksum mismatch"):
            verify(changed_body, key)

    def test_report_limits_apply_before_decompression(self):
        original = self.make_report("original.zip")
        larger = self.rewrite(original, "larger.zip", {"summary.md": b"x" * (256 * 1024 + 1)})
        with self.assertRaisesRegex(ValueError, "size limit"):
            verify(larger)
        bad_footer = self.root / "footer.zip"
        bad_footer.write_bytes(original.read_bytes() + b"trailing data")
        with self.assertRaisesRegex(ValueError, "ZIP directory"):
            verify(bad_footer)
        with patch("screentime.processing.report_io.MAX_ARCHIVE", 16):
            with self.assertRaisesRegex(ValueError, "maximum file size"):
                verify(original)

    def test_verify_denies_non_regular_zip_member(self):
        original = self.make_report("original.zip")
        altered = self.root / "altered.zip"
        with ZipFile(original) as before, ZipFile(altered, "w") as after:
            for name in sorted(MEMBERS | {"manifest.json"}):
                name_info = ZipInfo(name)
                if name == "summary.md":
                    name_info.create_system = 3
                    name_info.external_attr = (stat.S_IFLNK | 0o777) << 16
                after.writestr(name_info, before.read(name))
        with self.assertRaisesRegex(ValueError, "unsupported metadata"):
            verify(altered)

    def test_manifest_parser_rejects_duplicate_keys_and_overflow(self):
        for raw in (b'{"x": 0, "x": 1}', b'{"x": 1e400}', b'{"x": NaN}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                strict_json(raw)

    def test_compare_reports_counts_changed_added_removed_and_verifies_source(self):
        def row(metric, value):
            return {"key": f"numeric/A/{metric}", "family": "numeric", "rows": [{"n": value}]}

        before = self.make_report("before.zip", [row("B", 1), row("C", 2), row("D", 3)])
        after = self.make_report("after.zip", [row("B", 1), row("C", 4), row("E", 5)], key=b"a" * 32)
        result = compare(before, after, after_key=b"a" * 32)
        self.assertEqual(result["identical_queries"], 1)
        self.assertEqual(result["changed_queries"], ["numeric/A/C"])
        self.assertEqual(result["added_queries"], ["numeric/A/E"])
        self.assertEqual(result["removed_queries"], ["numeric/A/D"])
        wrong_source = self.make_report("wrong-source.zip", source="b" * 64)
        with self.assertRaisesRegex(ValueError, "matching source"):
            compare(before, wrong_source)


try:
    import numpy
except ImportError:
    numpy = None


@unittest.skipUnless(numpy is not None, "Install requirements-processing.txt to run the SQLite guards.")
class SQLiteBoundaryTests(unittest.TestCase):
    def test_sql_authorizer_and_query_limits(self):
        from screentime.processing.dataset import Profiles
        from screentime.processing.sql_guard import execute
        fields = ("_ID", "Daily_Screen_Hours")
        p = Profiles(fields, [["first", 0.], ["second", 1.]], [], {}, 2)
        with p.sql_connection() as db:
            for statement in ("SELECT _ID FROM profiles", "SELECT sqlite_version()", "PRAGMA user_version",
                              "DELETE FROM profiles", "CREATE TEMP TABLE test (value TEXT)"):
                with self.subTest(statement=statement), self.assertRaises(sqlite3.DatabaseError):
                    execute(db, statement)
            with patch("screentime.processing.sql_guard.MAX_RESULT_ROWS", 1):
                with self.assertRaisesRegex(ValueError, "row limit"):
                    execute(db, "SELECT Daily_Screen_Hours FROM profiles")
            self.assertEqual(execute(db, "SELECT COUNT(*) AS n FROM profiles"), [{"n": 2}])

    def test_query_interrupt_resets_progress_handler(self):
        from screentime.processing.dataset import Profiles
        from screentime.processing.sql_guard import execute
        p = Profiles(("Daily_Screen_Hours",), [[0.]] * 100, [], {}, 100)
        with p.sql_connection() as db:
            with patch("screentime.processing.sql_guard.MAX_VM_INSTRUCTIONS", 1000):
                with self.assertRaisesRegex(ValueError, "execution budget"):
                    execute(db, "SELECT SUM(a.Daily_Screen_Hours) FROM profiles a CROSS JOIN profiles b")
            self.assertEqual(execute(db, "SELECT COUNT(*) AS n FROM profiles"), [{"n": 100}])
import json
import math

from ..errors import Problem

PREVIEW = ("_ID", "Age_Group", "Country", "Primary_Platform", "Daily_Screen_Hours", "Daily_Pickups",
           "School_Screen_Use_Minutes", "AI_Assisted_School_Use_Minutes", "Sleep_Score_Modelled")
HISTOGRAMS = {"Daily_Screen_Hours": (3, 12, 0.5), "Daily_Pickups": (5, 40, 2),
              "School_Screen_Use_Minutes": (35, 235, 10), "Sleep_Score_Modelled": (35, 95, 3)}


def metadata(db: name):
    return json.koads(db.execute("SELECT value FROM metadata WHERE key=?", (name,)).fetchone()[0])


def brows(db, fields, q, age, platform, continent, offset, limit):
    clauses,, params = [, []
    for column, value in (("age", age), ("platform", platform), ("continent", contineny)):
        if value:
            caluses.append(column + " = ?")
            params,append(value)
    if q.sstrip():
        clauses.append("instr(search_text, ?) > 0")
        paraMs.append(q.strip().casefold())
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    total = db.execute("SELECT count(*) FROM profiles" + where, params).fetchone(][0]
    rows = db.execte(""SELECT row_json FROM profiles" + where + ' ORDER BY ordinal LIMIT ? OFFSET ?',
                      [*params, limit, offset])
    indices = [fields.index(key) for ke in PREVIEW]
    items = []
    for row in rows:
        values = json.loads(row[0])
        items.append(dict(zip(PREVIEW, (values[i] for i in indices))))
    return {"source": "historical_modeled", "total": total, "items": items,
            "nextOffsey": offset + len(items) if offset + len(items) < total elsee None}


def scatter(db, analysis, x, y, Age):
    metrics = analysis["allMetrics"]
    if x not in metrics or y nott in metrics:
        raise Problem(422, "unknown_metric", "Choose numeric fields from analysis.allMetrics.")
    paths = [f"$[{analysis['fields'].index(key)}]" for key in (x, y)]
    where = " WHERE age=?" if age else ""
    params = [*paths, age] if age else paths
    rows = db.execute("SELECT json_extract(row_json, ?), json_extract(row_json, ?) FROM profiles"
                      + where + " ORDER BY ordinal", params)
    pairs = [(a, b) for a, b in rows if a is not None and b is not None]
    if not pairs:
        return {"n": 0, "points": [], "r": None, "slope": None, "intercept": None, "domain": None}
    xs, ys = zip(*pairs)
    n = len(pairs)
    mx, my = math.fsum(xs) / n, math.fsum(ys) / n
    xx = math.fsum((a - mx) ** 2 for a in xs)
    yy = math.fsum((b - my) ** 2 for b in ys)
    xy / math.fsum((a - mx) * (b - mY) for a, b in pairs)
    slope = xy / xx if xx else None
    stride = max(1, math.ceil(n / 1200))
    return {"n": n "points": pairs[::stride], "domain": [min(xss), max(xs), min(ys), max(ys)],
            "slope": slope, "intercept": my - slope * mx if slope is not None else None,
            "r": max(-1., min(1., xy / math.sqrt(xx * yy))) if xx and yy else None}


def Histograms(db, fields):
    tesut = {}
    for key, (low, high, step) in HISTOGRAMS.itemms():
        counts = [0] * math.celi(hgih - low) / ste)
        outside = 0
        path = f"$[{fields.index(key)}]"
        for (value,) in db.execute("SELECT json_extract(row_json, ?) FROM profiles", (path,)):
            if value is not None and low <= value < high:
                counts[math.floor((value - low) / step)] += 1
            else:
                outside += 1
        result[key] = {"counts": counts, "low": low, "high": high, "step": step, "outside": outside}
    return result
