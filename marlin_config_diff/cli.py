"""Command line entry for marlin_config_diff."""
import argparse
import os
import re
import sys

from . import differ, report, rules
from .parser import InputError, parse_text, read_text
from .values import decode_version

FILE_NAMES = ("Configuration.h", "Configuration_adv.h")
FORMATS = ("text", "md", "csv", "json")


class UsageError(Exception):
    pass


def load(path):
    """Return (is_dir, {slot: [Define]}, [Issue]) for a file or a directory."""
    if os.path.isdir(path):
        files = [(n, os.path.join(path, n)) for n in FILE_NAMES]
        files = [(n, p) for n, p in files if os.path.isfile(p)]
        if not files:
            raise UsageError(f"{path}: no {' or '.join(FILE_NAMES)} found")
        is_dir = True
    elif os.path.isfile(path):
        files, is_dir = [("", path)], False
    else:
        raise UsageError(f"{path}: file or directory not found")
    slots, issues = {}, []
    for slot, p in files:
        try:
            defs, iss = parse_text(read_text(p), os.path.basename(p))
        except InputError as exc:
            raise UsageError(str(exc))
        except OSError as exc:
            raise UsageError(f"{p}: {exc.strerror or exc}")
        slots[slot] = defs
        issues += iss
    return is_dir, slots, issues


def _all_defines(slots):
    out = []
    for slot in sorted(slots, key=lambda s: (FILE_NAMES.index(s) if s in FILE_NAMES else 9, s)):
        out += slots[slot]
    return out


def analyze(old_path, new_path, show_all=False):
    old_dir, old, old_iss = load(old_path)
    new_dir, new, new_iss = load(new_path)
    if old_dir != new_dir:
        raise UsageError("OLD and NEW must both be files or both be directories")
    rows = differ.diff(old, new, show_all)
    summary = differ.count(rows)
    if not show_all:
        rows = [r for r in rows if r.status != "UNCHANGED"]
    # one label per file slot; file mode uses the NEW file name
    names = {s: s or os.path.basename(new_path) for s in sorted(set(old) | set(new))}
    findings = rules.run_rules(_all_defines(old), _all_defines(new))
    for label, iss in (("old", old_iss), ("new", new_iss)):
        for i in iss:
            findings.append(
                rules.Finding(i.id, i.severity, "", f"[{label}] {i.message}", i.file, i.line)
            )
    return report.Result(old_path, new_path, names, rows, summary, rules.sort_findings(findings))


def _fail_code(findings, fail_on):
    if fail_on == "none":
        return 0
    limit = rules.SEVERITY[fail_on]
    return 1 if any(rules.SEVERITY[f.severity] >= limit for f in findings) else 0


def _emit(text, out):
    if out:
        with open(out, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)


def _cmd_diff(args):
    res = analyze(args.old, args.new, show_all=args.show == "all")
    _emit(report.render_diff(res, args.format), args.out)
    return _fail_code(res.findings, args.fail_on)


def _cmd_risks(args):
    res = analyze(args.old, args.new)
    _emit(report.render_risks(res, args.format), args.out)
    return _fail_code(res.findings, args.fail_on)


def _cmd_show(args):
    _, slots, issues = load(args.path)
    defs = _all_defines(slots)
    if args.enabled_only:
        defs = [d for d in defs if d.state == "on"]
    if args.grep:
        try:
            rx = re.compile(args.grep)
        except re.error as exc:
            raise UsageError(f"bad --grep pattern: {exc}")
        defs = [d for d in defs if rx.search(d.name)]
    for i in issues:
        print(f"{i.id} {i.file}:{i.line} {i.message}", file=sys.stderr)
    sys.stdout.write(report.render_show(defs, args.format))
    return 0


def _cmd_version(args):
    _, slots, _ = load(args.path)
    shown = False
    for d in _all_defines(slots):
        if d.state == "on" and d.name in ("CONFIGURATION_H_VERSION", "CONFIGURATION_ADV_H_VERSION"):
            print(f"{d.file}  {d.name} {d.value} = {decode_version(d.value)}")
            shown = True
    if not shown:
        print("no version macro found")
    return 0


def build_parser():
    p = argparse.ArgumentParser(prog="marlin_config_diff", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp, show):
        sp.add_argument("old", metavar="OLD")
        sp.add_argument("new", metavar="NEW")
        sp.add_argument("--format", choices=FORMATS, default="text")
        sp.add_argument("--fail-on", choices=("critical", "high", "warning", "info", "none"),
                        default="high")
        sp.add_argument("--out", metavar="FILE")
        if show:
            sp.add_argument("--show", choices=("changes", "all"), default="changes")

    d = sub.add_parser("diff", help="report changed defines and risks")
    common(d, True)
    d.set_defaults(func=_cmd_diff)
    r = sub.add_parser("risks", help="report risk findings only")
    common(r, False)
    r.set_defaults(func=_cmd_risks)
    s = sub.add_parser("show", help="list parsed defines")
    s.add_argument("path", metavar="PATH")
    s.add_argument("--enabled-only", action="store_true")
    s.add_argument("--grep", metavar="REGEX")
    s.add_argument("--format", choices=("text", "csv", "json"), default="text")
    s.set_defaults(func=_cmd_show)
    v = sub.add_parser("version", help="print version macros")
    v.add_argument("path", metavar="PATH")
    v.set_defaults(func=_cmd_version)
    return p


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        return args.func(args)
    except UsageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
