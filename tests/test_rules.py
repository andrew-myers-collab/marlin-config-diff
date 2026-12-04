import unittest

from marlin_config_diff.parser import parse_text
from marlin_config_diff.rules import RULES, run_rules


def risks(old, new):
    return run_rules(parse_text(old, "C.h")[0], parse_text(new, "C.h")[0])


def ids(old, new):
    return [f.id for f in risks(old, new)]


class RuleTests(unittest.TestCase):
    def test_risk001(self):
        found = risks("#define THERMAL_PROTECTION_HOTENDS\n", "//#define THERMAL_PROTECTION_HOTENDS\n")
        self.assertEqual([(f.id, f.severity) for f in found], [("RISK001", "critical")])

    def test_risk002_fires_with_bed_sensor(self):
        old = "#define THERMAL_PROTECTION_BED\n#define TEMP_SENSOR_BED 1\n"
        new = "//#define THERMAL_PROTECTION_BED\n#define TEMP_SENSOR_BED 1\n"
        f = risks(old, new)
        self.assertEqual(f[0].id, "RISK002")
        self.assertIn("TEMP_SENSOR_BED = 1", f[0].message)

    def test_risk002_silent_without_bed(self):
        old = "#define THERMAL_PROTECTION_BED\n#define TEMP_SENSOR_BED 1\n"
        new = "//#define THERMAL_PROTECTION_BED\n#define TEMP_SENSOR_BED 0\n"
        self.assertNotIn("RISK002", [f.id for f in risks(old, new)])

    def test_risk003_chamber(self):
        old = "#define THERMAL_PROTECTION_CHAMBER\n"
        new = "#define TEMP_SENSOR_CHAMBER 5\n"
        self.assertEqual(ids(old, new), ["RISK003"])

    def test_risk004(self):
        self.assertEqual(ids("#define PREVENT_COLD_EXTRUSION\n", ""), ["RISK004"])

    def test_risk005_decrease_only(self):
        self.assertEqual(ids("#define EXTRUDE_MINTEMP 170\n", "#define EXTRUDE_MINTEMP 140\n"), ["RISK005"])
        self.assertEqual(ids("#define EXTRUDE_MINTEMP 170\n", "#define EXTRUDE_MINTEMP 180\n"), [])

    def test_risk006_heater3(self):
        f = risks("#define HEATER_3_MAXTEMP 275\n", "#define HEATER_3_MAXTEMP 300\n")
        self.assertEqual([(x.id, x.name) for x in f], [("RISK006", "HEATER_3_MAXTEMP")])
        self.assertEqual(ids("#define HEATER_8_MAXTEMP 275\n", "#define HEATER_8_MAXTEMP 300\n"), [])

    def test_risk007_increase_only(self):
        self.assertEqual(ids("#define WATCH_TEMP_PERIOD 40\n", "#define WATCH_TEMP_PERIOD 60\n"), ["RISK007"])
        self.assertEqual(ids("#define WATCH_TEMP_PERIOD 40\n", "#define WATCH_TEMP_PERIOD 20\n"), [])

    def test_risk008(self):
        self.assertEqual(ids("#define WATCH_BED_TEMP_INCREASE 2\n", "#define WATCH_BED_TEMP_INCREASE 1\n"), ["RISK008"])

    def test_risk009_boundary(self):
        self.assertEqual(ids("#define BED_MINTEMP 5\n", "#define BED_MINTEMP 0\n"), ["RISK009"])
        self.assertEqual(ids("#define BED_MINTEMP 5\n", "#define BED_MINTEMP 1\n"), [])

    def test_risk010(self):
        self.assertEqual(ids("#define MIN_SOFTWARE_ENDSTOPS\n", "//#define MIN_SOFTWARE_ENDSTOPS\n"), ["RISK010"])

    def test_risk011_sensor_change(self):
        self.assertEqual(ids("#define TEMP_SENSOR_0 1\n", "#define TEMP_SENSOR_0 5\n"), ["RISK011"])

    def test_risk012_overshoot(self):
        self.assertEqual(ids("#define HOTEND_OVERSHOOT 15\n", "#define HOTEND_OVERSHOOT 30\n"), ["RISK012"])

    def test_risk013(self):
        self.assertEqual(ids("#define PREVENT_LENGTHY_EXTRUDE\n", "//#define PREVENT_LENGTHY_EXTRUDE\n"), ["RISK013"])

    def test_risk014_element_list(self):
        f = risks("#define DEFAULT_AXIS_STEPS_PER_UNIT { 80, 80, 400, 500 }\n",
                  "#define DEFAULT_AXIS_STEPS_PER_UNIT { 80, 90, 400, 93 }\n")
        self.assertEqual(f[0].id, "RISK014")
        self.assertIn("[1] 80 -> 90, [3] 500 -> 93", f[0].message)

    def test_risk015(self):
        self.assertEqual(ids("#define BAUDRATE 250000\n", "#define BAUDRATE 115200\n"), ["RISK015"])

    def test_risk099_expression(self):
        f = risks("#define HEATER_0_MAXTEMP 275\n", "#define HEATER_0_MAXTEMP (BASE + 5)\n")
        self.assertEqual([x.id for x in f], ["RISK099"])
        self.assertIn("RISK006", f[0].message)

    def test_risk099_silent_when_expression_unchanged(self):
        text = "#define HEATER_0_MAXTEMP (BASE + 5)\n"
        self.assertEqual(ids(text, text), [])

    def test_ver001_and_ver002(self):
        old = "#define CONFIGURATION_H_VERSION 02010300\n#define CONFIGURATION_ADV_H_VERSION 02010300\n"
        new = "#define CONFIGURATION_H_VERSION 02010300\n#define CONFIGURATION_ADV_H_VERSION 02010208\n"
        found = risks(old, new)
        self.assertEqual(sorted(f.id for f in found), ["VER001", "VER002"])
        self.assertIn("2.1.2.8", [f for f in found if f.id == "VER001"][0].message)

    def test_unchanged_files_have_no_findings(self):
        text = "#define THERMAL_PROTECTION_BED\n#define BAUDRATE 1\n"
        self.assertEqual(risks(text, text), [])

    def test_rule_table_ids_unique(self):
        table = [r.id for r in RULES]
        self.assertEqual(len(table), len(set(table)))


if __name__ == "__main__":
    unittest.main()
