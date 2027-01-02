"""The words of the package that stand where the name of a variable can stand.

``columns=["arm", ts.STATS]``: everything in quotes is yours, and a word of the package
starts with ``ts.``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from enum import Enum
from typing import Any, Final, Literal

from ._errors import InputError, bare


class Word(Enum):
    """A word of the package. It is no text, so it never means one of your variables.

    - ``columns=ts.STATS``: each statistic has its own column.
    - ``columns=ts.VARIABLES``: each numeric variable has its own column.
    - ``sort=ts.FREQUENCY``: the most frequent first.
    - ``sort=ts.EVENTS``: the most events first.
    - ``sort=ts.ALPHABET``: from A to Z.
    - ``sort=ts.START``: in a timeline, the earliest first.
    - ``id=ts.ROW``: each row of the data is one subject.
    - ``percent_of=ts.N``: 100 % is N, the subjects of the column.
    - ``percent_of=ts.NON_MISSING``: 100 % is the subjects with a value.
    - ``percent_of=ts.WITH_RECORD``: 100 % is the subjects with a record.
    - ``percent_of=ts.ROW``: 100 % is the total of the printed row.

    There are two ways to write it::

        import tabsummary as ts                     # ts.STATS, ts.FREQUENCY

        from tabsummary import FREQUENCY, STATS     # STATS, FREQUENCY
    """

    STATS = ("statistics",)
    VARIABLES = ("variables",)
    FREQUENCY = ("frequency", "subjects")
    EVENTS = ("events",)
    ALPHABET = ("alphabet", "alphabetical")
    START = ("start",)
    ROW = ("row",)
    N = ("N",)
    NON_MISSING = ("non-missing",)
    WITH_RECORD = ("with a record",)
    # The value: the texts of former versions, only for the error that shows the word.

    def __str__(self) -> str:
        return f"ts.{self.name}"

    __repr__ = __str__


STATS: Final = Word.STATS
"""``columns=["arm", ts.STATS]``: each statistic has its own column, such as n and %."""

VARIABLES: Final = Word.VARIABLES
"""``columns=ts.VARIABLES``: each variable of ``.add_summary()`` has its own column."""

FREQUENCY: Final = Word.FREQUENCY
"""``sort=ts.FREQUENCY``: the most frequent first, over all treatments.

It counts subjects, and ``ts.EVENTS`` counts all events. Only in a table whose cells
show nothing but events, ``ts.FREQUENCY`` counts these events.
"""

EVENTS: Final = Word.EVENTS
"""``sort=ts.EVENTS``: the most events first, over all treatments.

It counts all events, also several of one subject. ``ts.FREQUENCY`` counts subjects.
"""

ALPHABET: Final = Word.ALPHABET
"""``sort=ts.ALPHABET``: from A to Z, or in a figure by the id of the subjects."""

START: Final = Word.START
"""``sort=ts.START``: in ``timeline``, the earliest first. This is the default."""

ROW: Final = Word.ROW
"""A row, of the data or of the table.

``id=ts.ROW``: the data have no id, each row of the data is one subject.
``percent_of=ts.ROW``: 100 % is the total of this row of the table, over all treatments.
"""

N: Final = Word.N
"""``percent_of=ts.N``: 100 % is N, the subjects of the column. This is the default."""

NON_MISSING: Final = Word.NON_MISSING
"""``percent_of=ts.NON_MISSING``: 100 % is the subjects whose value is not missing."""

WITH_RECORD: Final = Word.WITH_RECORD
"""``percent_of=ts.WITH_RECORD``: 100 % is the subjects with a record in this column and
section, such as a visit."""

COLUMN_WORDS = (STATS, VARIABLES)
SORT_WORDS = (FREQUENCY, EVENTS, ALPHABET)
TIMELINE_WORDS = (START, ALPHABET)
PERCENT_WORDS = (N, NON_MISSING, WITH_RECORD, ROW)

ColumnWord = Literal[Word.STATS, Word.VARIABLES]
SortWord = Literal[Word.FREQUENCY, Word.EVENTS, Word.ALPHABET]
IdWord = Literal[Word.ROW]
PercentWord = Literal[Word.N, Word.NON_MISSING, Word.WITH_RECORD, Word.ROW]
FigurePercentWord = Literal[Word.N, Word.WITH_RECORD]
_Counted = str | Literal[Word.FREQUENCY, Word.EVENTS, Word.ALPHABET]
SortRule = _Counted | Sequence[_Counted]
"""``sort=`` of a figure that counts, beside the names of variables."""
_Subject = str | Literal[Word.ALPHABET]
SubjectRule = _Subject | Sequence[_Subject]
"""``sort=`` of a figure with one bar for each subject."""
_Period = str | Literal[Word.START, Word.ALPHABET]
PeriodRule = _Period | Sequence[_Period]
"""``sort=`` of ``timeline``."""


def read_word(
    said: Any, allowed: tuple[Word, ...], known: Callable[[str], bool], where: str
) -> Any:
    """A word as the package writes it inside, ``"ts.ROW"``, or ``said`` itself.

    ``known``: is this text a variable of the data, or a label of the table?
    """
    if isinstance(said, Word):
        if said in allowed:
            return str(said)
        raise InputError(
            f"{where} {said} has no meaning here. Write "
            f"{', '.join(map(str, allowed))} or a text of your data."
        )
    if isinstance(said, str) and not known(said):
        for word in allowed:
            if bare(said) in map(bare, (*word.value, word.name, str(word))):
                raise InputError(
                    f"{where} {said!r} is not in your data. Did you mean {word}? "
                    "Write it without quotes."
                )
    return said
