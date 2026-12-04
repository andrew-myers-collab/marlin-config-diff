"""Compare two sets of parsed defines."""
from dataclasses import dataclass

from .values import values_equal

STATUSES = ("ADDED", "REMOVED", "MOVED", "ENABLED", "DISABLED", "CHANGED", "UNCHANGED")


@dataclass
class Row:
    status: str
    key: tuple  # (name, guard)
    old: object  # Define or None
    new: object  # Define or None
    slot: str = ""  # file slot of the new record (old for REMOVED)
    also: str = ""  # for MOVED: a state or value change on the same row

    @property
    def file(self):
        return (self.new or self.old).file

    @property
    def line(self):
        return (self.new or self.old).line


def _pair_status(old, new, show_all):
    if old.state == "off" and new.state == "on":
        return "ENABLED"
    if old.state == "on" and new.state == "off":
        return "DISABLED"
    if values_equal(old.value, new.value):
        return "UNCHANGED"
    if old.state == "on" or show_all:
        return "CHANGED"
    return "UNCHANGED"  # value change on two disabled lines


def diff(old_slots, new_slots, show_all=False):
    """Diff two {slot: [Define]} maps. Return rows in report order."""
    o = {(s, d.key): d for s, ds in old_slots.items() for d in ds}
    n = {(s, d.key): d for s, ds in new_slots.items() for d in ds}
    rows = [
        Row(_pair_status(o[k], n[k], show_all), k[1], o[k], n[k], k[0])
        for k in o
        if k in n
    ]
    only_o = {k: d for k, d in o.items() if k not in n}
    only_n = {k: d for k, d in n.items() if k not in o}
    by_key = {}
    for k in only_n:
        by_key.setdefault(k[1], []).append(k)
    for k in list(only_o):
        cands = by_key.get(k[1])
        if cands:  # same key in a different file: a move
            nk = cands.pop(0)
            od, nd = only_o.pop(k), only_n.pop(nk)
            also = _pair_status(od, nd, show_all)
            rows.append(
                Row("MOVED", k[1], od, nd, nk[0], "" if also == "UNCHANGED" else also)
            )
    rows += [Row("REMOVED", k[1], d, None, k[0]) for k, d in only_o.items()]
    rows += [Row("ADDED", k[1], None, d, k[0]) for k, d in only_n.items()]
    rows.sort(key=lambda r: (r.file, r.line, r.key))
    return rows


def count(rows):
    """Return {status: count} with every status present."""
    out = {s: 0 for s in STATUSES}
    for r in rows:
        out[r.status] += 1
    return out
