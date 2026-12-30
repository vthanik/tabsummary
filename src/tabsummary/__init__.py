"""Tables and figures for journal articles and clinical trials.

``import tabsummary as ts``. Start with `ts.summary` for one table, or with
`ts.subject_data` for a whole study.
"""

from . import plot, stat
from ._adjust import mmrm
from ._combine import combine
from ._correlations import correlations
from ._counts import counts
from ._crosstab import crosstab
from ._describe import describe
from ._errors import InputError, SummaryError, SummaryWarning
from ._from_numbers import from_numbers
from ._listing import listing
from ._model import cox, linear, logistic, model, negative_binomial, ordinal, poisson
from ._over_time import over_time
from ._result import Result
from ._subject_data import SubjectData, subject_data
from ._summary import summary
from ._survival import survival

__all__ = [
    "InputError",
    "Result",
    "SubjectData",
    "SummaryError",
    "SummaryWarning",
    "combine",
    "correlations",
    "counts",
    "cox",
    "crosstab",
    "describe",
    "from_numbers",
    "linear",
    "listing",
    "logistic",
    "mmrm",
    "model",
    "negative_binomial",
    "ordinal",
    "over_time",
    "plot",
    "poisson",
    "stat",
    "subject_data",
    "summary",
    "survival",
]
