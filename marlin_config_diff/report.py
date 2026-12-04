"""Render diff results as text, Markdown, CSV, or JSON."""
import csv
import io
import json
from dataclasses import dataclass, field

from .differ import STATUSES


@dataclass
class Result:
    old: str
    new: str
    labels: dict  # slot -> file label, in report order
    rows: list  # differ.Row, already filtered by --show
    summary: dict  # status -> count
    findings: list = field(default_factory=list)  # rules.Finding, sorted


def _path(p):
    return p.replace("\\", "/")


def _loc(rec):
    return f"{rec.file}:{rec.line}"


def _describe(rec):
    if rec is None:
        return ""
    return f"{rec.state} {rec.value}".strip()


def _detail(row):
    st = row.status
    if st == "ADDED":
        return "-> " + _describe(row.new)
    if st == "REMOVED":
        return _describe(row.old) + " ->"
    if st == "UNCHANGED":
        return _describe(row.new)
    if st == "CHANGED":
        return f"{row.old.value} -> {row.new.value}"
    if st == "MOVED":
        extra = ""
        if row.also:
            extra = f"  ({row.also.lower()}: {_describe(row.old)} -> {_describe(row.new)})"
        return f"from {_loc(row.old)}{extra}"
    return f"{_describe(row.old)} -> {_describe(row.new)}"  # ENABLED, DISABLED


def _name(row):
    name, guard = row.key
    return f"{name}  [if {guard}]" if guard else name


def _file_counts(res):
    out = {}
    for slot in res.labels:
        c = {s: 0 for s in STATUSES}
        for r in res.rows:
            if r.slot == slot:
                c[r.status] += 1
        out[slot] = c
    return out


def _summary_line(label, c):
    return (
        f"{label}  changed {c['CHANGED']}  enabled {c['ENABLED']}  "
        f"disabled {c['DISABLED']}  added {c['ADDED']}  removed {c['REMOVED']}  "
        f"moved {c['MOVED']}"
    )


def _risk_lines(findings):
    lines = [f"RISKS ({len(findings)})"]
    for f in findings:
        lines.append(
            f"{f.severity.upper():<8}  {f.id:<8}  {f.message}  ({f.file}:{f.line})"
        )
    return lines


def _change_lines(rows):
    locs = [_loc(r.new or r.old) for r in rows]
    names = [_name(r) for r in rows]
    w1 = max(map(len, locs), default=0)
    w2 = max(map(len, names), default=0)
    return [
        f"{r.status:<9} {loc:<{w1}}  {name:<{w2}}  {_detail(r)}".rstrip()
        for r, loc, name in zip(rows, locs, names)
    ]


def _header(res):
    return f"marlin-config-diff: {_path(res.old)} -> {_path(res.new)}"


def text_diff(res):
    lines = [_header(res), ""]
    for slot, c in _file_counts(res).items():
        lines.append(_summary_line(res.labels[slot], c))
    lines.append("")
    lines += _change_lines(res.rows) or ["(no changes)"]
    lines.append("")
    lines += _risk_lines(res.findings)
    return "\n".join(lines) + "\n"


def text_risks(res):
    return "\n".join([_header(res), ""] + _risk_lines(res.findings)) + "\n"


def _cell(v):
    return str(v).replace("|", "\\|")


def md_diff(res, with_changes=True):
    out = [f"# {_header(res)}", ""]
    if with_changes:
        out += ["## Summary", "", "| File | Changed | Enabled | Disabled | Added | Removed | Moved |",
                "|---|---|---|---|---|---|---|"]
        for slot, c in _file_counts(res).items():
            out.append(
                f"| {_cell(res.labels[slot])} | {c['CHANGED']} | {c['ENABLED']} | {c['DISABLED']} "
                f"| {c['ADDED']} | {c['REMOVED']} | {c['MOVED']} |"
            )
        out += ["", "## Changes", "", "| Status | Location | Name | Change |", "|---|---|---|---|"]
        for r in res.rows:
            out.append(
                f"| {r.status} | {_cell(_loc(r.new or r.old))} | {_cell(_name(r))} | {_cell(_detail(r))} |"
            )
        out.append("")
    out += [f"## Risks ({len(res.findings)})", "",
            "| Severity | ID | Name | Message | Location |", "|---|---|---|---|---|"]
    for f in res.findings:
        out.append(
            f"| {f.severity.upper()} | {f.id} | {_cell(f.name)} | {_cell(f.message)} "
            f"| {_cell(f.file)}:{f.line} |"
        )
    return "\n".join(out) + "\n"


def _csv(header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return buf.getvalue()


def csv_diff(res):
    rows = []
    for r in res.rows:
        rec = r.new or r.old
        o, n = r.old, r.new
        rows.append([
            r.status, rec.file, rec.line, r.key[0], r.key[1],
            o.state if o else "", o.value if o else "",
            n.state if n else "", n.value if n else "",
        ])
    return _csv(["status", "file", "line", "name", "guard", "old_state", "old_value",
                 "new_state", "new_value"], rows)


def csv_risks(res):
    return _csv(["id", "severity", "name", "message", "file", "line"],
                [[f.id, f.severity, f.name, f.message, f.file, f.line] for f in res.findings])


def _rec(d):
    if d is None:
        return None
    return {"file": d.file, "line": d.line, "name": d.name, "state": d.state,
            "value": d.value, "kind": d.kind, "guard": d.guard}


def json_diff(res, with_changes=True):
    doc = {"old": _path(res.old), "new": _path(res.new), "summary": res.summary}
    if with_changes:
        doc["changes"] = [
            {"status": r.status, "file": r.file, "line": r.line, "name": r.key[0],
             "guard": r.key[1], "also": r.also, "old": _rec(r.old), "new": _rec(r.new)}
            for r in res.rows
        ]
    doc["risks"] = [f.to_dict() for f in res.findings]
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def render_diff(res, fmt):
    return {"text": text_diff, "md": md_diff, "csv": csv_diff, "json": json_diff}[fmt](res)


def render_risks(res, fmt):
    if fmt == "text":
        return text_risks(res)
    if fmt == "md":
        return md_diff(res, with_changes=False)
    if fmt == "csv":
        return csv_risks(res)
    return json_diff(res, with_changes=False)


def _show_rows(defs):
    return [[d.file, d.line, d.name, d.state, d.value, d.kind, d.guard] for d in defs]


def render_show(defs, fmt):
    if fmt == "csv":
        return _csv(["file", "line", "name", "state", "value", "kind", "guard"], _show_rows(defs))
    if fmt == "json":
        return json.dumps([_rec(d) for d in defs], indent=2, ensure_ascii=False) + "\n"
    locs = [f"{d.file}:{d.line}" for d in defs]
    w1 = max(map(len, locs), default=0)
    w2 = max((len(d.name) for d in defs), default=0)
    lines = []
    for d, loc in zip(defs, locs):
        guard = f"  [if {d.guard}]" if d.guard else ""
        lines.append(f"{loc:<{w1}}  {d.name:<{w2}}  {d.state:<3}  {d.value}{guard}".rstrip())
    return "\n".join(lines) + ("\n" if lines else "")
