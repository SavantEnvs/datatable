"""String column casts and string functions
(src/core/column/cast_*, read/parsers reused by casts, str/split_into_nhot.cc, expr/str)."""
from _dtfuzz import EXPECTED, dt
from datatable import f

TYPES = [dt.Type.int8, dt.Type.int32, dt.Type.int64, dt.Type.float32, dt.Type.float64,
         dt.Type.bool8, dt.Type.date32, dt.Type.time64]


def fuzz(data):
    if len(data) < 3:
        return
    a, b, sepb = data[0], data[1], data[2]
    strs = [s.decode("utf-8", "replace") for s in data[3:].split(b"\n")]
    try:
        DT = dt.Frame(A=strs)
        DT[:, dt.as_type(f.A, TYPES[a & 7])].to_list()
        DT[:, dt.str.len(f.A)].to_list()
        i, j = (b & 15) - 8, (b >> 4) - 8
        DT[:, f.A[i:j]].to_list()
        DT[:, dt.str.slice(f.A, i, j)].to_list() if hasattr(dt.str, "slice") else None
        sep = chr(sepb) if 0 < sepb < 128 else ","
        dt.str.split_into_nhot(DT, sep=sep).to_list()
    except EXPECTED:
        pass
