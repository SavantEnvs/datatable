"""dt.fread(text=...) -- the CSV/text reader (src/core/csv, src/core/read).

Byte 0 and 1 pick the reader options, the rest is the text. Always text=, never a
positional argument (that would resolve file names, globs, URLs and shell commands).
"""
from _dtfuzz import EXPECTED, touch, dt

SEPS = [None, ",", ";", "\t", "|", " ", "\n", ":"]
QUOTES = [None, '"', "'", ""]
HEADERS = [None, True, False]


def fuzz(data):
    if len(data) < 2:
        return
    a, b = data[0], data[1]
    opts = {
        "sep": SEPS[a & 7],
        "header": HEADERS[(a >> 3) % 3],
        "fill": bool(a & 0x40),
        "skip_blank_lines": bool(a & 0x80),
        "strip_whitespace": bool(b & 1),
        "dec": "," if b & 2 else ".",
        "na_strings": ["NA", "", "-"] if b & 4 else None,
    }
    if opts["sep"] == "," and opts["dec"] == ",":
        opts["dec"] = "."
    q = QUOTES[(b >> 3) & 3]
    if q is not None:
        opts["quotechar"] = q
    if b & 0x20:
        opts["max_nrows"] = 10
    if b & 0x40:
        opts["skip_to_line"] = 2
    opts = {k: v for k, v in opts.items() if v is not None}
    try:
        frame = dt.fread(text=data[2:], **opts)
        touch(frame)
    except EXPECTED:
        pass
