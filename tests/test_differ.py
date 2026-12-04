import unittest

from marlin_config_diff.differ import diff
from marlin_config_diff.parser import parse_text


def one_slot(text, name="C.h"):
    return {"": parse_text(text, name)[0]}


def statuses(old, new, show_all=False):
    return [(r.status, r.key[0]) for r in diff(old, new, show_all)]


class DifferTests(unittest.TestCase):
    def test_added(self):
        self.assertEqual(statuses(one_slot(""), one_slot("#define A 1\n")), [("ADDED", "A")])

    def test_removed(self):
        self.assertEqual(statuses(one_slot("#define A 1\n"), one_slot("")), [("REMOVED", "A")])

    def test_moved_with_value_change(self):
        old = {"Configuration_adv.h": parse_text("#define A 1\n", "Configuration_adv.h")[0],
               "Configuration.h": []}
        new = {"Configuration.h": parse_text("#define A 2\n", "Configuration.h")[0],
               "Configuration_adv.h": []}
        rows = diff(old, new)
        self.assertEqual([(r.status, r.also) for r in rows], [("MOVED", "CHANGED")])

    def test_enabled(self):
        self.assertEqual(statuses(one_slot("//#define A\n"), one_slot("#define A\n")), [("ENABLED", "A")])

    def test_disabled(self):
        self.assertEqual(statuses(one_slot("#define A\n"), one_slot("//#define A\n")), [("DISABLED", "A")])

    def test_changed_and_unchanged(self):
        rows = statuses(one_slot("#define A 1\n#define B 2\n"), one_slot("#define A 5\n#define B 2.0\n"), True)
        self.assertEqual(rows, [("CHANGED", "A"), ("UNCHANGED", "B")])

    def test_off_value_change_hidden_unless_show_all(self):
        old, new = one_slot("//#define A 1\n"), one_slot("//#define A 2\n")
        self.assertEqual(statuses(old, new), [("UNCHANGED", "A")])
        self.assertEqual(statuses(old, new, True), [("CHANGED", "A")])

    def test_guard_is_part_of_key(self):
        old = one_slot("#if X\n#define A 1\n#endif\n")
        new = one_slot("#if Y\n#define A 1\n#endif\n")
        self.assertEqual(sorted(statuses(old, new)), [("ADDED", "A"), ("REMOVED", "A")])

    def test_row_order_file_then_new_line(self):
        old = {"Configuration.h": parse_text("#define B 1\n#define A 1\n", "Configuration.h")[0],
               "Configuration_adv.h": parse_text("#define C 1\n", "Configuration_adv.h")[0]}
        new = {"Configuration.h": parse_text("#define B 2\n#define A 2\n", "Configuration.h")[0],
               "Configuration_adv.h": parse_text("#define C 2\n", "Configuration_adv.h")[0]}
        self.assertEqual([(r.file, r.key[0]) for r in diff(old, new)],
                         [("Configuration.h", "B"), ("Configuration.h", "A"), ("Configuration_adv.h", "C")])


if __name__ == "__main__":
    unittest.main()
