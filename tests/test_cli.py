import contextlib
import csv
import io
import json
import os
import tempfile
import unittest

from marlin_config_diff.cli import main

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(argv))
    return code, out.getvalue(), err.getvalue()


class CliTests(unittest.TestCase):
    def setUp(self):
        self._cwd = os.getcwd()
        os.chdir(ROOT)

    def tearDown(self):
        os.chdir(self._cwd)

    def test_printer_a_exit_0_info_only(self):
        code, out, _ = run("diff", "samples/stock", "samples/printer-a")
        self.assertEqual(code, 0)
        self.assertIn("RISKS (2)", out)
        self.assertIn("changed 4  enabled 1", out)
        code, out, _ = run("risks", "samples/stock", "samples/printer-a", "--format", "json")
        self.assertEqual({r["severity"] for r in json.loads(out)["risks"]}, {"info"})

    def test_printer_b_exit_1_lists_planted_ids(self):
        code, out, _ = run("risks", "samples/stock", "samples/printer-b")
        self.assertEqual(code, 1)
        for rid in ("RISK002", "RISK004", "RISK005", "RISK006", "RISK007", "RISK008",
                    "RISK010", "VER001", "VER002"):
            self.assertIn(rid, out)

    def test_demo_first_risk_is_risk002(self):
        code, out, _ = run("diff", "samples/stock", "samples/printer-b", "--fail-on", "none")
        self.assertEqual(code, 0)
        first = out.split("RISKS (")[1].splitlines()[1]
        self.assertTrue(first.startswith("CRITICAL  RISK002"))
        self.assertIn("moved 1", out)

    def test_fail_on_levels(self):
        self.assertEqual(run("risks", "samples/stock", "samples/printer-b", "--fail-on", "critical")[0], 1)
        self.assertEqual(run("risks", "samples/stock", "samples/printer-a", "--fail-on", "info")[0], 1)
        self.assertEqual(run("risks", "samples/stock", "samples/printer-b", "--fail-on", "none")[0], 0)

    def test_missing_file_exit_2(self):
        code, _, err = run("diff", "samples/stock", "samples/nope")
        self.assertEqual(code, 2)
        self.assertIn("not found", err)

    def test_usage_error_exit_2(self):
        self.assertEqual(run("diff", "only-one")[0], 2)
        self.assertEqual(run("diff", "samples/stock/Configuration.h", "samples/stock")[0], 2)

    def test_binary_file_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "Configuration.h")
            with open(path, "wb") as fh:
                fh.write(b"\x00\x01\x02")
            self.assertEqual(run("show", path)[0], 2)

    def test_json_matches_expected_sample(self):
        _, out, _ = run("diff", "samples/stock", "samples/printer-b", "--format", "json")
        with open("samples/expected/printer-b.json", encoding="utf-8") as fh:
            self.assertEqual(out, fh.read())

    def test_broken_lists_parse_findings(self):
        _, out, _ = run("risks", "samples/stock/Configuration.h", "samples/broken/Configuration.h")
        self.assertIn("PARSE001", out)
        self.assertIn("PARSE002", out)

    def test_fake_define_never_in_output(self):
        for args in (("diff", "samples/stock", "samples/printer-b", "--show", "all"),
                     ("show", "samples/stock"), ("show", "samples/stock", "--format", "json")):
            self.assertNotIn("FAKE_IN_COMMENT", run(*args)[1])

    def test_show_all_adds_unchanged(self):
        _, out, _ = run("diff", "samples/stock", "samples/printer-a", "--show", "all")
        self.assertIn("UNCHANGED", out)
        _, out, _ = run("diff", "samples/stock", "samples/printer-a")
        self.assertNotIn("UNCHANGED  ", out)

    def test_show_options(self):
        _, out, _ = run("show", "samples/stock", "--grep", "^LCD_")
        self.assertEqual(len(out.splitlines()), 2)
        _, out, _ = run("show", "samples/stock", "--enabled-only", "--format", "csv")
        rows = list(csv.reader(io.StringIO(out)))
        self.assertEqual(rows[0][:4], ["file", "line", "name", "state"])
        self.assertTrue(all(r[3] == "on" for r in rows[1:]))
        self.assertEqual(run("show", "samples/stock", "--grep", "(")[0], 2)

    def test_version_command(self):
        code, out, _ = run("version", "samples/stock")
        self.assertEqual(code, 0)
        self.assertIn("CONFIGURATION_H_VERSION 02010300 = 2.1.3.0", out)

    def test_csv_and_md_and_out_file(self):
        _, out, _ = run("diff", "samples/stock", "samples/printer-a", "--format", "csv")
        self.assertEqual(out.splitlines()[0],
                         "status,file,line,name,guard,old_state,old_value,new_state,new_value")
        _, out, _ = run("diff", "samples/stock", "samples/printer-a", "--format", "md")
        self.assertIn("| Status | Location |", out)
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "r.json")
            code, out, _ = run("risks", "samples/stock", "samples/printer-b", "--format", "json", "--out", path)
            self.assertEqual((code, out), (1, ""))
            with open(path, encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["risks"][0]["id"], "RISK002")

    def test_input_files_not_changed(self):
        paths = [os.path.join("samples/stock", n) for n in ("Configuration.h", "Configuration_adv.h")]
        def read_all():
            out = []
            for p in paths:
                with open(p, "rb") as fh:
                    out.append(fh.read())
            return out

        before = read_all()
        run("diff", "samples/stock", "samples/printer-b")
        self.assertEqual(before, read_all())

    def test_samples_have_no_gpl_header(self):
        for dirpath, _, names in os.walk("samples"):
            for n in names:
                with open(os.path.join(dirpath, n), encoding="utf-8") as fh:
                    text = fh.read().lower()
                self.assertNotIn("gnu general public license", text)
                self.assertNotIn("marlin 3d printer firmware", text)

    def test_printer_b_adv_has_crlf(self):
        with open("samples/printer-b/Configuration_adv.h", "rb") as fh:
            self.assertIn(b"\r\n", fh.read())


if __name__ == "__main__":
    unittest.main()
