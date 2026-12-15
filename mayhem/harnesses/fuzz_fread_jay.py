"""dt.fread(file=<x>.jay) -- the Jay binary frame format (src/core/jay/open_jay.cc)."""
import os
import tempfile

from _dtfuzz import EXPECTED, touch, dt

_fd, _PATH = tempfile.mkstemp(suffix=".jay")   # scratch file in $TMPDIR, reused per input
os.close(_fd)


def fuzz(data):
    with open(_PATH, "wb") as f:
        f.write(data)
    try:
        frame = dt.fread(file=_PATH)
        touch(frame)
        frame.to_jay()
    except EXPECTED:
        pass
