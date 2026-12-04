import unittest

from marlin_config_diff.parser import parse_text


def parse(text):
    return parse_text(text, "T.h")


def one(text):
    defs, _ = parse(text)
    assert len(defs) == 1, defs
    return defs[0]


class ParserTests(unittest.TestCase):
    def test_on_define(self):
        d = one("#define TEMP_SENSOR_BED 1\n")
        self.assertEqual((d.name, d.state, d.value, d.kind, d.line), ("TEMP_SENSOR_BED", "on", "1", "number", 1))

    def test_commented_define_is_off(self):
        d = one('//#define CUSTOM_MACHINE_NAME "DEMO Printer"\n')
        self.assertEqual((d.state, d.value, d.kind), ("off", '"DEMO Printer"', "string"))

    def test_commented_define_with_space_is_off(self):
        d = one("// #define FLAG_X\n")
        self.assertEqual((d.name, d.state, d.kind), ("FLAG_X", "off", "flag"))

    def test_trailing_comment_dropped(self):
        d = one("#define THERMAL_PROTECTION_PERIOD 40        // (seconds)\n")
        self.assertEqual(d.value, "40")

    def test_block_comment_hides_define(self):
        defs, _ = parse("/* #define HIDDEN 1 */\n#define SHOWN 2\n")
        self.assertEqual([d.name for d in defs], ["SHOWN"])

    def test_multiline_block_comment(self):
        defs, issues = parse("/* start\n#define HIDDEN 1\nend */ #define SHOWN 2\n")
        self.assertEqual([d.name for d in defs], ["SHOWN"])
        self.assertEqual(issues, [])

    def test_continuation_keeps_first_line(self):
        d = one("#define ARR \\\n  { 1, \\\n    2 }\n")
        self.assertEqual((d.line, d.value, d.kind), (1, "{1,2}", "array"))

    def test_function_macro(self):
        d = one("#define CLAMP(v) ((v) < 0 ? 0 : (v))\n")
        self.assertEqual(d.kind, "macro")

    def test_undef_turns_define_off(self):
        d = one("#define X 1\n#undef X\n")
        self.assertEqual((d.state, d.value), ("off", "1"))

    def test_guard_ifdef_else(self):
        defs, _ = parse("#ifdef A\n#define L en\n#else\n#define L de\n#endif\n")
        self.assertEqual([d.guard for d in defs], ["defined(A)", "!(defined(A))"])

    def test_guard_elif_and_elifdef(self):
        text = "#if A\n#define V 1\n#elif B\n#define V 2\n#elifdef C\n#define V 3\n#endif\n"
        defs, _ = parse(text)
        self.assertEqual(
            [d.guard for d in defs], ["A", "!(A) && B", "!(!(A) && B) && defined(C)"]
        )

    def test_nested_guard_joined(self):
        defs, _ = parse("#if A\n#ifndef B\n#define V 1\n#endif\n#endif\n")
        self.assertEqual(defs[0].guard, "A && !defined(B)")

    def test_crlf_equals_lf(self):
        text = "#define A 1\n#if X\n#define B { 1, 2 }\n#endif\n"
        self.assertEqual(parse(text), parse(text.replace("\n", "\r\n")))

    def test_unbalanced_endif_and_missing_endif(self):
        _, issues = parse("#endif\n#if A\n")
        self.assertEqual([i.id for i in issues], ["PARSE001", "PARSE001"])
        self.assertEqual([i.line for i in issues], [1, 2])

    def test_unclosed_block_comment(self):
        _, issues = parse("#define A 1\n/* never closed\n")
        self.assertEqual([(i.id, i.line) for i in issues], [("PARSE001", 2)])

    def test_duplicate_key_last_wins(self):
        defs, issues = parse("#define A 1\n#define A 2\n")
        self.assertEqual([(d.line, d.value) for d in defs], [(2, "2")])
        self.assertEqual([i.id for i in issues], ["PARSE002"])

    def test_slashes_inside_string_kept(self):
        d = one('#define U "http://x.invalid"\n')
        self.assertEqual(d.value, '"http://x.invalid"')


if __name__ == "__main__":
    unittest.main()
