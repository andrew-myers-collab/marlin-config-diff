"""Risk rules. All rules live in the RULES table at the end of this file."""
import re
from dataclasses import dataclass

from .values import array_elements, decode_version, kind_of, to_number, values_equal

SEVERITY = {"critical": 3, "high": 2, "warning": 1, "info": 0}


@dataclass(frozen=True)
class Finding:
    id: str
    severity: str
    name: str
    message: str
    file: str
    line: int

    def to_dict(self):
        return {
            "id": self.id,
            "severity": self.severity,
            "name": self.name,
            "message": self.message,
            "file": self.file,
            "line": self.line,
        }


@dataclass(frozen=True)
class Eff:
    """Effective state of one name on one side."""

    on: bool
    value: str
    kind: str
    rec: object  # the last "on" record, else the last record


class Unsupported(Exception):
    """A numeric rule cannot run because a value is an expression."""


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    names: object  # regex text, or None when the test runs once
    test: object  # function(ctx, name) -> None | str | [(message, record)]


class Ctx:
    def __init__(self, old, new):
        self.old, self.new = old, new


def effective(defines):
    """Build {name: Eff} from defines. Macros are skipped."""
    eff = {}
    for d in defines:
        if d.kind == "macro":
            continue
        cur = eff.get(d.name)
        if d.state == "on":
            eff[d.name] = Eff(True, d.value, d.kind, d)
        elif cur is None:
            eff[d.name] = Eff(False, d.value, d.kind, d)
        elif not cur.on:
            eff[d.name] = Eff(False, d.value, d.kind, d)
    return eff


def _on(e):
    return e is not None and e.on


# --- test helpers -----------------------------------------------------------

def _turned_off(ctx, name):
    if _on(ctx.old.get(name)) and not _on(ctx.new.get(name)):
        return f"{name} disabled"


def _off_with_sensor(sensor):
    def test(ctx, name):
        if _on(ctx.old.get(name)) and not _on(ctx.new.get(name)):
            s = ctx.new.get(sensor)
            sv = s.value if _on(s) else None
            if sv is not None and to_number(sv) == 0:
                return None
            return f"{name} disabled while {sensor} = {sv if sv is not None else '(unset)'}"

    return test


def _numeric(ctx, name, rid):
    """Return (old number, new number, old text, new text) or None."""
    o, n = ctx.old.get(name), ctx.new.get(name)
    if not (_on(o) and _on(n)):
        return None
    if o.kind == "expr" or n.kind == "expr":
        if values_equal(o.value, n.value):
            return None
        raise Unsupported(
            f"{rid} not checked for {name}: value is an expression ({o.value} -> {n.value})"
        )
    a, b = to_number(o.value), to_number(n.value)
    if a is None or b is None:
        return None
    return a, b, o.value, n.value


def _numeric_rule(rid, word, pred):
    def test(ctx, name):
        pair = _numeric(ctx, name, rid)
        if pair and pred(pair[0], pair[1]):
            return f"{name} {word} {pair[2]} -> {pair[3]}"

    return test


def _changed_both_on(ctx, name):
    o, n = ctx.old.get(name), ctx.new.get(name)
    if _on(o) and _on(n) and not values_equal(o.value, n.value):
        return o, n


def _sensor_changed(ctx, name):
    c = _changed_both_on(ctx, name)
    if c:
        return f"{name} changed {c[0].value} -> {c[1].value}; re-check PID and protection values"


def _list_changed(ctx, name):
    c = _changed_both_on(ctx, name)
    if not c:
        return None
    o, n = c
    if o.kind == "array" and n.kind == "array":
        a, b = array_elements(o.value), array_elements(n.value)
        parts = []
        for i in range(max(len(a), len(b))):
            x = a[i] if i < len(a) else "(none)"
            y = b[i] if i < len(b) else "(none)"
            if x != y and not values_equal(x, y):
                parts.append(f"[{i}] {x} -> {y}")
        return f"{name} changed: " + ", ".join(parts)
    return f"{name} changed: {o.value} -> {n.value}"


def _value_changed(ctx, name):
    c = _changed_both_on(ctx, name)
    if c:
        return f"{name} changed: {c[0].value} -> {c[1].value}"


def _ver_differs(ctx, name):
    o, n = ctx.old.get(name), ctx.new.get(name)
    if _on(o) and _on(n) and o.value != n.value:
        return (
            f"{name} differs: {o.value} ({decode_version(o.value)}) -> "
            f"{n.value} ({decode_version(n.value)})",
            n.rec,
        )


def _ver_pair(ctx, name):
    out = []
    for label, side in (("old", ctx.old), ("new", ctx.new)):
        h = side.get("CONFIGURATION_H_VERSION")
        a = side.get("CONFIGURATION_ADV_H_VERSION")
        if _on(h) and _on(a) and h.value != a.value:
            out.append(
                (
                    f"{label} side: CONFIGURATION_H_VERSION {h.value} differs from "
                    f"CONFIGURATION_ADV_H_VERSION {a.value}",
                    a.rec,
                )
            )
    return out


def _lt(a, b):
    return b < a


def _gt(a, b):
    return b > a


def _to_zero(a, b):
    return b < a and b <= 0


RULES = [
    Rule("RISK001", "critical", r"THERMAL_PROTECTION_HOTENDS", _turned_off),
    Rule("RISK002", "critical", r"THERMAL_PROTECTION_BED", _off_with_sensor("TEMP_SENSOR_BED")),
    Rule("RISK003", "high", r"THERMAL_PROTECTION_CHAMBER", _off_with_sensor("TEMP_SENSOR_CHAMBER")),
    Rule("RISK004", "high", r"PREVENT_COLD_EXTRUSION", _turned_off),
    Rule("RISK005", "warning", r"EXTRUDE_MINTEMP", _numeric_rule("RISK005", "lowered", _lt)),
    Rule("RISK006", "high", r"HEATER_[0-7]_MAXTEMP|BED_MAXTEMP|CHAMBER_MAXTEMP",
         _numeric_rule("RISK006", "raised", _gt)),
    Rule("RISK007", "warning",
         r"THERMAL_PROTECTION_PERIOD|THERMAL_PROTECTION_HYSTERESIS|WATCH_TEMP_PERIOD|"
         r"THERMAL_PROTECTION_BED_PERIOD|THERMAL_PROTECTION_BED_HYSTERESIS|WATCH_BED_TEMP_PERIOD",
         _numeric_rule("RISK007", "raised", _gt)),
    Rule("RISK008", "warning", r"WATCH_TEMP_INCREASE|WATCH_BED_TEMP_INCREASE",
         _numeric_rule("RISK008", "lowered", _lt)),
    Rule("RISK009", "high", r"HEATER_[0-7]_MINTEMP|BED_MINTEMP",
         _numeric_rule("RISK009", "lowered", _to_zero)),
    Rule("RISK010", "high", r"MIN_SOFTWARE_ENDSTOPS|MAX_SOFTWARE_ENDSTOPS", _turned_off),
    Rule("RISK011", "warning", r"TEMP_SENSOR_(?:\d+|BED)", _sensor_changed),
    Rule("RISK012", "warning", r"HOTEND_OVERSHOOT|BED_OVERSHOOT",
         _numeric_rule("RISK012", "raised", _gt)),
    Rule("RISK013", "warning", r"PREVENT_LENGTHY_EXTRUDE", _turned_off),
    Rule("RISK014", "info",
         r"DEFAULT_AXIS_STEPS_PER_UNIT|DEFAULT_MAX_FEEDRATE|DEFAULT_MAX_ACCELERATION",
         _list_changed),
    Rule("RISK015", "info", r"MOTHERBOARD|SERIAL_PORT|BAUDRATE", _value_changed),
    Rule("RISK099", "info", None, None),  # raised by the numeric rules above
    Rule("VER001", "warning", r"CONFIGURATION_H_VERSION|CONFIGURATION_ADV_H_VERSION", _ver_differs),
    Rule("VER002", "warning", None, _ver_pair),
    Rule("PARSE001", "warning", None, None),  # raised by the parser
    Rule("PARSE002", "info", None, None),  # raised by the parser
]


def _location(ctx, name):
    e = ctx.new.get(name) or ctx.old.get(name)
    return (e.rec.file, e.rec.line) if e else ("", 0)


def run_rules(old_defines, new_defines):
    """Run every rule and return a list of Finding, sorted by severity then ID."""
    ctx = Ctx(effective(old_defines), effective(new_defines))
    found = []
    for rule in RULES:
        if rule.test is None:
            continue
        if rule.names is None:
            names = [None]
        else:
            rx = re.compile(rule.names)
            names = sorted(n for n in set(ctx.old) | set(ctx.new) if rx.fullmatch(n))
        for name in names:
            try:
                res = rule.test(ctx, name)
            except Unsupported as exc:
                file, line = _location(ctx, name)
                found.append(Finding("RISK099", "info", name, str(exc), file, line))
                continue
            if res is None:
                continue
            if isinstance(res, str):
                res = [(res, None)]
            elif isinstance(res, tuple):
                res = [res]
            for msg, rec in res:
                if rec is None:
                    file, line = _location(ctx, name)
                    fname = name
                else:
                    file, line, fname = rec.file, rec.line, rec.name
                found.append(Finding(rule.id, rule.severity, fname, msg, file, line))
    return found


def sort_findings(findings):
    return sorted(findings, key=lambda f: (-SEVERITY[f.severity], f.id, f.file, f.line, f.name))
