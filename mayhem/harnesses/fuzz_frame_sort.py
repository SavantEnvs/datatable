"""sort / group by / unique / join on columns built from fuzzed text
(src/core/sort.cc, sort/, groupby.cc, frame/join.cc, set_funcs.cc).

Byte 0 picks the column kind and sort direction; the rest is split into one value per
line, so long values with long identical prefixes are reachable."""
from _dtfuzz import EXPECTED, dt
from datatable import by, count, f, join, sort, max as dtmax


def fuzz(data):
    if not data:
        return
    flags = data[0]
    vals = data[1:].split(b"\n")
    strs = [v.decode("utf-8", "replace") for v in vals]
    if flags & 0x10:
        strs = [None if s == "" else s for s in strs]
    try:
        A = dt.Frame(A=strs, B=list(range(len(strs))))
        if flags & 1:
            A[:, "A"] = dt.Frame([float(len(s)) if s is not None else None for s in strs])
        if flags & 2:
            A["A"] = dt.as_type(A["A"], dt.Type.str64) if not flags & 1 else A["A"]
        rev = bool(flags & 4)
        A[:, :, sort(f.A, reverse=rev)].to_list()
        A[:, :, sort(f.A, f.B, reverse=[rev, not rev])].to_list()
        A[:, count(), by(f.A)].to_list()
        A[:, [count(f.B), dtmax(f.B)], by(f.A)].to_list()
        dt.unique(A[:, "A"]).to_list()
        if flags & 8:
            K = dt.unique(A[:, "A"])
            K[:, "C"] = dt.Frame(list(range(K.nrows)))
            K.key = "A"
            A[:, :, join(K)].to_list()
    except EXPECTED:
        pass
