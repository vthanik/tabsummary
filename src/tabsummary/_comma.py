"""The decimal comma in our own words: ``97,5% CI``, ``P2,5; P97,5``, ``At 2,5 years``.

`_board.py` prints the numbers of the cells with a comma. Labels, headings and notes are
made before and keep their names with a point, so that ``rows=`` finds them in a table
with any mark. Here they get the comma when they are printed. A text of the data, such
as ``10.5% cream``, is none of these words and stays.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable

from ._board import Board
from ._print import with_comma

Say = Callable[[str], str]
"""Gives a text as it is printed."""
_NUMBER = r"\d+\.\d+"
_WORDS = (
    rf"{_NUMBER}(?=% (?:CI|confidence)\b)",
    rf"\bP(?:{_NUMBER}, P\d+(?:\.\d+)?|\d+, P{_NUMBER}|{_NUMBER})",
    rf"(?<=ean time to ){_NUMBER}",
    rf"(?<=ean time difference to ){_NUMBER}",
    rf"(?<=ean time ratio to ){_NUMBER}",
)
"""In labels, headings and notes: the level of an interval, percentiles, and the time
up to which a mean is taken."""
_NOTES = (
    rf"(?<=\bp = ){_NUMBER}",
    rf"(?<=\bp [<>]){_NUMBER}",
    rf"(?<=^1 month = ){_NUMBER}",
    rf"(?<=^1 year = ){_NUMBER}",
    rf"(?<=^Rows with at least ){_NUMBER}(?=%)",
)
"""In the notes of a table, which are sentences of our own."""


def in_words(boards: Iterable[Board]) -> Say:
    """A function that gives our words in these tables a comma."""
    times = {
        str(one["level"])
        for board in boards for one in board.numbers
        if re.fullmatch(_NUMBER, str(one["level"]))
    }  # fmt: skip
    at = [rf"(?<=\b[Aa]t ){re.escape(one)}(?![\d.]*\d)" for one in times]
    found = re.compile("|".join((*_WORDS, *_NOTES, *at)))

    def one(hit: re.Match[str]) -> str:
        return with_comma(hit[0]).replace(", P", "; P")

    return lambda text: found.sub(one, text)


def as_it_is(text: str) -> str:
    return text
