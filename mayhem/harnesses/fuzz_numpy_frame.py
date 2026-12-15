"""dt.Frame(numpy.ndarray) through the buffer protocol
(src/core/py_buffers.cc, column_from_python.cc, encodings.cc)."""
import numpy as np

from _dtfuzz import EXPECTED, dt

DTYPES = ["<U1", "<U3", ">U5", "<U8", "S1", "S4", "S7", "V3",
          "<i1", "<i2", ">i4", "<i8", "<u2", "<f4", ">f8", "?"]


def fuzz(data):
    if len(data) < 2:
        return
    a, b = data[0], data[1]
    dtype = np.dtype(DTYPES[a & 15])
    raw = data[2:]
    raw = raw[: len(raw) - len(raw) % dtype.itemsize]
    try:
        arr = np.frombuffer(raw, dtype=dtype)
        step = (b & 3) + 1
        if b & 4:
            step = -step
        arr = arr[::step]
        if b & 8 and arr.size % 2 == 0 and arr.size:
            arr = arr.reshape(2, -1)
            if b & 16:
                arr = arr.T
        frame = dt.Frame(arr)
        frame.to_list()
        str(frame)
    except EXPECTED:
        pass
