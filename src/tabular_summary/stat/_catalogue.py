"""The list of all statistics, for ``ts.stat.find()`` and the website."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Entry:
    """One statistic."""

    name: str
    question: str
    """The question that it answers, in plain words."""
    direct: str
    """The call in ``ts.stat``: ``"ts.stat.t_test(a, b)"``."""
    in_table: str = ""
    """What to write in a table, or ``""``."""
    sas: str = ""
    r: str = ""
    words: tuple[str, ...] = ()
    """Other words that people search for."""
