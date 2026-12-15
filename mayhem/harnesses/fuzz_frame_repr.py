"""str(Frame) / repr / to_csv on fuzzed string cells and column names
(src/core/frame/repr, src/core/utils/terminal, src/core/encodings.cc, src/core/write)."""
from _dtfuzz import EXPECTED, dt


def fuzz(data):
    if not data:
        return
    flags = data[0]
    parts = data[1:].split(b"\x00")
    names_raw, cells_raw = parts[0].split(b"\x01"), parts[1:]
    names = [n.decode("utf-8", "replace") for n in names_raw]
    ncols = max(1, len(names))
    cols = [[] for _ in range(ncols)]
    for i, c in enumerate(cells_raw):
        s = c.decode("utf-8", "surrogateescape" if flags & 1 else "replace")
        if flags & 2 and s == "":
            s = None
        cols[i % ncols].append(s)
    n = max(len(c) for c in cols)
    for c in cols:
        c.extend([None] * (n - len(c)))
    try:
        frame = dt.Frame(cols, names=names[:ncols] if len(names) == ncols else None)
        str(frame)
        repr(frame)
        frame.to_csv()
        frame.to_list()
        frame.names
        frame[::-1, :].__str__()
    except EXPECTED:
        pass
