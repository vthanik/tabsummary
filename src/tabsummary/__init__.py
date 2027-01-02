"""Tables and figures for journal articles and clinical trials.

``import tabsummary as ts``. Start with `ts.table` for one table, or with
`ts.subject_data` for a whole study.

Words of the package start with ``ts.``, such as ``ts.STATS`` and ``ts.FREQUENCY``.
"""

from . import plot, stat
from ._concat import concat
from ._correlations import correlations
from ._describe import describe
from ._errors import InputError, SummaryError, SummaryWarning
from ._package_words import (
    ALPHABET,
    EVENTS,
    FREQUENCY,
    NON_MISSING,
    ROW,
    START,
    STATS,
    VARIABLES,
    WITH_RECORD,
    N,
)
from ._subject_data import SubjectData, subject_data
from ._table import Table, table

__version__ = "0.1.0.dev0"

__all__ = [
    "ALPHABET",
    "EVENTS",
    "FREQUENCY",
    "NON_MISSING",
    "ROW",
    "START",
    "STATS",
    "VARIABLES",
    "WITH_RECORD",
    "InputError",
    "N",
    "SubjectData",
    "SummaryError",
    "SummaryWarning",
    "Table",
    "concat",
    "correlations",
    "describe",
    "plot",
    "stat",
    "subject_data",
    "table",
]
