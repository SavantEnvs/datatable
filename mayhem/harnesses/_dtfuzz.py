"""Shared setup for the datatable fuzz drivers (imported once per process).

Process-global datatable options are fixed here, once, and never changed by an input,
so every input's result depends only on that input.
"""
import warnings

import datatable as dt

warnings.simplefilter("ignore")      # DtWarning/IOWarning are not crashes
dt.options.nthreads = 1              # deterministic: no thread-pool scheduling noise
dt.options.progress.enabled = False

# Errors datatable documents for bad input. Anything else escaping a driver is a crash.
EXPECTED = (
    dt.exceptions.DtException,       # datatable's own ValueError/TypeError/IOError/... bases
    ValueError, TypeError, KeyError, IndexError, OverflowError,
    UnicodeError, IOError, MemoryError, NotImplementedError,
)


def touch(frame):
    """Force every column to be materialized and rendered."""
    frame.materialize()
    frame.to_list()
    str(frame)
    frame.to_csv()
