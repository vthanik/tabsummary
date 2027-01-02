"""The notes of a comparison say which rows and treatments they are about.

A note is one text for the whole table as long as it holds everywhere. Only then it
needs no more words. `Notes` remembers where each text came from, and adds these words
at the end, when all rows are known.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator, Mapping, Sequence
from typing import NamedTuple

from ._adjust import listed
from ._board import Board

EVERYBODY = "all subjects"
MOST = 6
"""More notes about excluded subjects than this become one."""
FEW = 5
"""So many names are read at once."""
_COUNT = re.compile(r"\b(\d+) (subject|record)s?\b")


_UNKNOWN = re.compile(
    r"estimable|no finite|no events|excluded from the test|no interval"
)


class Spot(NamedTuple):
    """One cell of a comparison."""

    where: str = ""
    """``"sex: F"``, empty for all subjects."""
    kind: str = EVERYBODY
    """``"subgroups of sex"``."""
    row: tuple[str, str] = ("", "")
    """``("term", "Rash")``."""
    pair: str = ""
    """``"High with Placebo"``."""
    column: str = ""
    """``"90% CI"``."""


class Notes:
    """The notes of one page."""

    def __init__(self, board: Board) -> None:
        self.board = board
        self.spots: dict[Spot, None] = {}
        """All cells, also those without a note."""
        self.said: dict[str, dict[Spot, None]] = {}
        self.recent: list[Spot] = []

    def add(self, spot: Spot, texts: Iterable[str]) -> None:
        self.spots[spot] = None
        self.recent.append(spot)
        for text in texts:
            self.board.note(text)
            if text in self.board.notes:
                self.said.setdefault(text, {})[spot] = None

    def finish(self) -> None:
        """Say where a text holds, if it does not hold everywhere."""
        out: list[str] = []
        excluded = [text for text in self.said if text.startswith("Excluded from the ")]
        for text in self.board.notes:
            if text not in self.said:
                out.append(text)
            elif text in excluded:
                out += self._of_excluded(text)
            elif _UNKNOWN.search(text):
                out.append(self._of_unknown(text))
            else:
                out.append(self._of_method(text))
        self.board.notes[:] = dict.fromkeys(_joined(out))

    # ---- "Difference in means: t interval."

    def _of_method(self, text: str) -> str:
        """The place, if another place has another method."""
        head, colon, rest = text.partition(": ")
        others = [
            spots for other, spots in self.said.items()
            if other != text and other.startswith(f"{head}: ")
        ]  # fmt: skip
        if not colon or not others:
            return text
        own, words = self.said[text], [head]
        for name in ("kind", "column"):
            mine = dict.fromkeys(getattr(one, name) for one in own)
            theirs = {getattr(one, name) for other in others for one in other}
            if len(mine) == 1 and theirs - {*mine}:
                words += mine
        return f"{', '.join(words)}: {rest}"

    # ---- "Hazard ratio not estimable: no events in Placebo."

    def _of_unknown(self, text: str) -> str:
        wheres = dict.fromkeys(one.where or EVERYBODY for one in self.said[text])
        if len(wheres) == len({one.where for one in self.spots}):
            return text
        shown = [*wheres] if len(wheres) < 6 else [*wheres][:4]
        shown += [f"{len(wheres) - 4} more"] * (len(wheres) >= 6)
        return f"{text.removesuffix('.')} ({listed(shown)})."

    # ---- "Excluded from the model: 3 subjects with missing values."

    def _of_excluded(self, text: str) -> Iterator[str]:
        """Once for each place, and there once for all rows with the same treatments."""
        own = self.said[text]
        if {*own} == {*self.spots}:
            yield text
            return
        wheres = dict.fromkeys(one.where for one in self.spots)
        alike: dict[tuple[str, ...], list[str]] = {}
        for where in dict.fromkeys(one.where for one in own):
            words = tuple(self._rows([x for x in own if x.where == where], where))
            alike.setdefault(words, []).append(where)
        for words, places in alike.items():
            place = [listed(one or EVERYBODY for one in places)]
            place = place if len(places) < len(wheres) else []
            for more in words:
                yield _inside(text, ", ".join(filter(None, [*place, more])))

    def _rows(self, own: Sequence[Spot], where: str) -> Iterator[str]:
        there = [one for one in self.spots if one.where == where]
        pairs: dict[tuple[str, ...], list[tuple[str, str]]] = {}
        for row in dict.fromkeys(one.row for one in own):
            mine = dict.fromkeys(one.pair for one in own if one.row == row)
            all_ = {one.pair for one in there if one.row == row}
            words = () if {*mine} == all_ else tuple(mine)
            pairs.setdefault(words, []).append(row)
        rows = dict.fromkeys(one.row for one in there)
        for words, mine_ in pairs.items():
            named = "" if len(mine_) == len(rows) else listed(_short(mine_, [*rows]))
            yield ", ".join(filter(None, [named, listed(words)]))


def _short(
    own: Sequence[tuple[str, str]], rows: Sequence[tuple[str, str]]
) -> list[str]:
    """A variable by its name if all its rows are there, else row by row.

    Almost all rows are named by the others. No row is left out without a word.
    """
    out: dict[str, None] = {}
    for name, level in own:
        count = sum(row[0] == name for row in own)
        whole = not level or count == sum(row[0] == name for row in rows)
        out[name if whole else f"{name}, {level}"] = None
    others = [row for row in rows if row not in own]
    if len(out) > FEW >= len(others) > 0:
        return [f"all rows except {listed(_short(others, rows))}"]
    return [*out]


def of_counts(found: Mapping[Spot, bool], what: str, rest: str) -> str:
    """Which rows got the test of Fisher, for ``tests="chi-square or fisher"``.

    ``found``: has the cell an expected count below 5? ``what``: ``" for RACE"`` if
    other rows have another test. ``rest``: what the rows are.
    """
    fisher, usual = "Fisher exact test", "chi-square test"
    why = "because an expected count is below 5"
    small = [spot for spot, is_small in found.items() if is_small]
    large = [spot for spot, is_small in found.items() if not is_small]
    if not small:
        return f"{usual}{what}, because no expected count is below 5"
    if not large:
        return f"{fisher}{what}, {why}"
    if min(len(small), len(large)) > 2 * FEW:
        where = f"where an expected count is below 5 ({len(small)} of {len(found)})"
        return f"{fisher} {where}; {usual} for {rest}"
    if len(small) <= len(large):
        return f"{fisher} for {_cells(small, found)}, {why}; {usual} for {rest}"
    return f"{usual} for {_cells(large, found)}; {fisher} for {rest}, {why}"


def _cells(own: Sequence[Spot], every: Iterable[Spot]) -> str:
    """``"Rash"``, or ``"Rash (High with Placebo)"`` if not the whole row is meant."""
    others = [spot for spot in every if spot not in own]
    levels = [level for _, level in {spot.row for spot in every}]
    out: dict[str, None] = {}
    for spot in own:
        level = spot.row[1]
        text = level if level and levels.count(level) == 1 else ", ".join(
            filter(None, spot.row))  # fmt: skip
        beside = [one for one in others if one.row == spot.row]
        elsewhere = any(x.where != spot.where for x in beside)
        here = any(x.where == spot.where for x in beside)
        place = [spot.where or EVERYBODY] * elsewhere + [spot.pair] * here
        out[f"{text} ({', '.join(place)})" if place else text] = None
    return listed(out)


def without_p(found: Mapping[Spot, bool]) -> str:
    """Names the rows without any p-value. ``found``: does this cell have one?

    A row with one in another subgroup needs no note: its cell says ``NE``.
    """
    rows = dict.fromkeys(spot.row for spot in found)
    known = {spot.row for spot, has_one in found.items() if has_one}
    lost = _short([row for row in rows if row not in known], [*rows])
    if not lost:
        return ""
    where = "where NE is printed" if len(lost) > FEW else f"for {listed(lost)}"
    return f"p-value: not estimable {where}."


def _inside(text: str, where: str) -> str:
    """``"Excluded from the model (sex: F): 3 subjects ..."``."""
    head, _, rest = text.partition(": ")
    return f"{head} ({where}): {rest}" if where else text


def _joined(notes: Sequence[str]) -> list[str]:
    """One note instead of many that differ only in their numbers and their places."""
    alike: dict[str, list[str]] = {}
    for text in notes:
        if text.startswith("Excluded from the ") and len(_COUNT.findall(text)) == 1:
            plain = re.sub(r" \(.*?\)(?=: )", "", text)
            alike.setdefault(_COUNT.sub(r"\2", plain), []).append(text)
    out = [*notes]
    for own in alike.values():
        if len(own) <= MOST:
            continue
        found = [one for text in own if (one := _COUNT.search(text))]
        counts = [int(one[1]) for one in found]
        head, _, rest = own[0].partition(": ")
        head = head.partition(" (")[0]
        word = f"{min(counts)} to {max(counts)} {found[0][2]}s, depending on the row,"
        out[out.index(own[0])] = f"{head}: {_COUNT.sub(word, rest)}"
        out = [text for text in out if text not in own]
    return out
