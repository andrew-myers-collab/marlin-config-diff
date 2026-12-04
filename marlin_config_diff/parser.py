"""Parse Marlin configuration header text into Define records."""
import re
from dataclasses import dataclass, replace
from typing import NamedTuple

from .values import kind_of, normalize


class InputError(Exception):
    """Raised when a file cannot be read as text."""


@dataclass(frozen=True)
class Define:
    file: str
    line: int
    name: str
    state: str  # "on" or "off"
    value: str
    kind: str  # flag, number, array, string, expr, macro
    guard: str

    @property
    def key(self):
        return (self.name, self.guard)


class Issue(NamedTuple):
    id: str
    severity: str
    file: str
    line: int
    message: str


_RE_OFF = re.compile(r"^\s*//\s*#\s*define\s+([A-Za-z_]\w*)(.*)$")
_RE_DIR = re.compile(r"^\s*#\s*([A-Za-z]+)\b\s*(.*)$")
_RE_NAME = re.compile(r"([A-Za-z_]\w*)(.*)$")


def read_text(path):
    """Read a file as UTF-8, else Latin-1. Reject binary data."""
    with open(path, "rb") as fh:
        data = fh.read()
    if b"\x00" in data:
        raise InputError(f"{path}: not a text file")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("latin-1")


def _join_continuations(text):
    """Return (line number, text) pairs with backslash continuations joined."""
    out = []
    pending, first = None, 0
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for no, line in enumerate(lines, 1):
        if pending is None:
            first = no
            pending = ""
        if line.endswith("\\"):
            pending += line[:-1]
            continue
        out.append((first, pending + line))
        pending = None
    if pending is not None:
        out.append((first, pending))
    return out


def _find_line_comment(s):
    """Return the index of a // outside a string, or -1."""
    in_str, i = False, 0
    while i < len(s):
        c = s[i]
        if in_str:
            if c == "\\":
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif s.startswith("//", i):
            return i
        i += 1
    return -1


def _strip_line_comment(s):
    i = _find_line_comment(s)
    return s if i < 0 else s[:i]


def _remove_block_comments(logical, file, issues):
    """Blank out /* ... */ comments, also across lines."""
    out, in_block, start = [], False, 0
    for no, text in logical:
        res, i, in_str = [], 0, False
        while i < len(text):
            if in_block:
                j = text.find("*/", i)
                if j < 0:
                    i = len(text)
                else:
                    in_block = False
                    i = j + 2
                    res.append(" ")
                continue
            c = text[i]
            if in_str:
                res.append(c)
                if c == "\\" and i + 1 < len(text):
                    res.append(text[i + 1])
                    i += 2
                    continue
                if c == '"':
                    in_str = False
            elif c == '"':
                in_str = True
                res.append(c)
            elif text.startswith("//", i):
                res.append(text[i:])  # keep line comment: it may hold //#define
                break
            elif text.startswith("/*", i):
                in_block, start = True, no
                i += 2
                continue
            else:
                res.append(c)
            i += 1
        out.append((no, "".join(res)))
    if in_block:
        issues.append(
            Issue("PARSE001", "warning", file, start, "unclosed block comment")
        )
    return out


def _make_define(file, no, name, rest, state, guard):
    is_macro = rest.startswith("(")
    value = normalize(_strip_line_comment(rest))
    kind = "macro" if is_macro else kind_of(value)
    return Define(file, no, name, state, value, kind, guard)


def parse_text(text, file):
    """Return (defines, issues) for one header text. Defines are in line order."""
    issues = []
    logical = _remove_block_comments(_join_continuations(text), file, issues)
    records = {}  # key -> Define
    stack = []  # [condition text, line number]

    def guard():
        return " && ".join(t for t, _ in stack)

    def add(d):
        old = records.pop(d.key, None)
        if old is not None:
            issues.append(
                Issue(
                    "PARSE002",
                    "info",
                    file,
                    d.line,
                    f"duplicate define {d.name} (first at line {old.line}); last one wins",
                )
            )
        records[d.key] = d

    for no, s in logical:
        m = _RE_OFF.match(s)
        if m:
            add(_make_define(file, no, m.group(1), m.group(2), "off", guard()))
            continue
        m = _RE_DIR.match(s)
        if not m:
            continue
        word, rest = m.group(1), m.group(2)
        cond = normalize(_strip_line_comment(rest))
        if word == "define":
            nm = _RE_NAME.match(rest)
            if nm:
                add(_make_define(file, no, nm.group(1), nm.group(2), "on", guard()))
        elif word == "undef":
            nm = _RE_NAME.match(rest)
            if nm:
                key = (nm.group(1), guard())
                cur = records.get(key)
                if cur is not None and cur.state == "on":
                    records[key] = replace(cur, state="off")
        elif word in ("if", "ifdef", "ifndef"):
            if word == "ifdef":
                cond = f"defined({cond})"
            elif word == "ifndef":
                cond = f"!defined({cond})"
            stack.append([cond, no])
        elif word in ("elif", "elifdef", "elifndef", "else", "endif"):
            if not stack:
                issues.append(
                    Issue("PARSE001", "warning", file, no, f"#{word} without #if")
                )
            elif word == "endif":
                stack.pop()
            elif word == "else":
                stack[-1][0] = f"!({stack[-1][0]})"
            else:
                if word == "elifdef":
                    cond = f"defined({cond})"
                elif word == "elifndef":
                    cond = f"!defined({cond})"
                stack[-1][0] = f"!({stack[-1][0]}) && {cond}"
    for cond, no in stack:
        issues.append(
            Issue("PARSE001", "warning", file, no, f"#if has no #endif: {cond}")
        )
    defines = sorted(records.values(), key=lambda d: d.line)
    return defines, issues
