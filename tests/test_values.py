import unittest

from marlin_config_diff.values import (
    decode_version,
    kind_of,
    normalize,
    to_number,
    values_equal,
)


class ValueTests(unittest.TestCase):
    def test_int(self):
        self.assertEqual(to_number("275"), 275)
        self.assertEqual(kind_of("-5"), "number")

    def test_hex(self):
        self.assertEqual(to_number("0x1F"), 31)
        self.assertEqual(to_number("0x10UL"), 16)

    def test_float_suffix(self):
        self.assertEqual(to_number("0.05f"), 0.05)
        self.assertEqual(to_number("10UL"), 10)

    def test_int_equals_float(self):
        self.assertTrue(values_equal("275", "275.0"))
        self.assertFalse(values_equal("275", "276"))

    def test_array_spacing_ignored(self):
        a = normalize("{ 80, 80 ,400 }")
        b = normalize("{80,80,400}")
        self.assertEqual(a, b)
        self.assertEqual(kind_of(a), "array")
        self.assertTrue(values_equal("{80,400.0}", "{80,400}"))
        self.assertFalse(values_equal("{80,400}", "{80,400,1}"))

    def test_expr_stays_text(self):
        v = normalize("(BASE + 5)")
        self.assertEqual(kind_of(v), "expr")
        self.assertTrue(values_equal(v, normalize("( BASE + 5 )")))
        self.assertFalse(values_equal(v, "(BASE+6)"))

    def test_string_spaces_kept(self):
        self.assertEqual(normalize('"A  ( b )"'), '"A  ( b )"')

    def test_decode_version(self):
        self.assertEqual(decode_version("02010300"), "2.1.3.0")
        self.assertEqual(decode_version("02010208"), "2.1.2.8")
        self.assertEqual(decode_version("2.1"), "unknown")


if __name__ == "__main__":
    unittest.main()
