"""Normalize and compare define values."""
import re

_STR = re.compile(r'("(?:[^"\\]|\\.)*")')
_HEX = re.compile(r"^[+-]?0[xX][0-9a-fA-F]+(?:[uU][lL]{0,2}|[lL]{1,2}[uU]?)?$")
_DEC = re.compile(
    r"^([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)(?:[fF]|[uU][lL]{0,2}|[lL]{1,2}[uU]?)?$"
)
_SUFFIX = re.compile(r"(?:[uU][lL]{0,2}|[lL]{1,2}[uU]?)$")


def normalize(value):
    """Collapse white space and drop spaces next to braces, commas, and parens."""
    out = []
    for i, part in enumerate(_STR.split(value)):
        if i % 2 == 1:  # keep string literals as they are
            out.append(part)
        else:
            part = re.sub(r"\s+", " ", part)
            out.append(re.sub(r" ?([{},()]) ?", r"\1", part))
    return "".join(out).strip()


def to_number(value):
    """Return an int or float, or None when the text is not a number."""
    v = value.strip()
    if _HEX.match(v):
        return int(_SUFFIX.sub("", v), 16)
    m = _DEC.match(v)
    if not m:
        return None
    text = m.group(1)
    if any(c in text for c in ".eE"):
        return float(text)
    return int(text)


def _elements(value):
    inner = value[1:-1]
    return inner.split(",") if inner else []


def kind_of(value):
    """Classify a normalized value as flag, number, array, string, or expr."""
    if value == "":
        return "flag"
    if to_number(value) is not None:
        return "number"
    if _STR.fullmatch(value):
        return "string"
    if value.startswith("{") and value.endswith("}"):
        if all(to_number(e) is not None for e in _elements(value)):
            return "array"
    return "expr"


def values_equal(a, b):
    """Compare two normalized values by number, array element, or text."""
    na, nb = to_number(a), to_number(b)
    if na is not None and nb is not None:
        return na == nb
    if kind_of(a) == "array" and kind_of(b) == "array":
        ea, eb = _elements(a), _elements(b)
        return len(ea) == len(eb) and all(
            values_equal(x, y) for x, y in zip(ea, eb)
        )
    return a == b


def array_elements(value):
    """Return the element texts of an array value."""
    return _elements(value)


def decode_version(raw):
    """Decode an 8-digit MMmmppbb version, or return 'unknown'."""
    raw = raw.strip()
    if re.fullmatch(r"\d{8}", raw):
        return ".".join(str(int(raw[i : i + 2])) for i in range(0, 8, 2))
    return "unknown"
