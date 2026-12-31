"""Own words for any text that prints: ``.texts({...})`` and ``texts=`` of a figure."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

import numpy as np

from ._abbreviations import HEADS
from ._board import COUNT, Board, Row, paths, rows_named
from ._errors import InputError, nearest
from ._steps import Look

_COUNT = re.compile(r"N = (\d+)")
_BRACES = re.compile(r"\{[^}]*\}?")
_ALIKE = str.maketrans("\N{MINUS SIGN}\N{NO-BREAK SPACE}", "- ")
"""Signs that look like those of the keyboard."""

Said = Mapping[str, str]

KINDS = ("texts", "show n")
"""The steps that change texts."""


def check(texts: Any, word: str) -> dict[str, str]:
    """The dictionary of the user, with ``None`` as an empty text."""
    if not isinstance(texts, Mapping) or not texts:
        raise InputError(
            f"{word}: write the text that you see, and then your text: "
            '{"reference": "Ref."}.'
        )
    for old, new in texts.items():
        if not isinstance(old, str) or not old.strip():
            raise InputError(f"{word}: {old!r} must be a text that you see.")
        if new is not None and not isinstance(new, str):
            raise InputError(f"{word}: the new text for {old!r} must be a text.")
        if old == COUNT and new and (wrong := _BRACES.findall(new.replace("{n}", ""))):
            raise InputError(
                f"{word}: {wrong[0]} is not known in the text for {COUNT!r}. Only "
                "{n} is replaced, with the number of subjects."
            )
    return {old: new or "" for old, new in texts.items()}


def counted(show: Any) -> tuple[tuple[str, str], ...]:
    """What ``.show_n()`` says, as a change of texts."""
    if isinstance(show, bool):
        return ((COUNT, COUNT if show else ""),)
    if not isinstance(show, str) or "{n}" not in show:
        raise InputError(
            f".show_n(): {show!r} is not True, False or a text with {{n}}, such as "
            '"(N={n})". The numbers come from the data.'
        )
    return tuple(check({COUNT: show}, ".show_n()").items())


class Texts:
    """Changes texts.

    A text that is there as a whole changes only as a whole, so ``{"n": "Subjects"}``
    leaves "Sex, n (%)" alone. Any other is changed inside. The name of a group also
    changes where a heading or a note repeats it: "minus Placebo", "Placebo: 3".
    """

    def __init__(
        self, said: Said, seen: Iterable[str], groups: Iterable[str] = ()
    ) -> None:
        self.said = {old.translate(_ALIKE): new for old, new in said.items()}
        self.seen = dict.fromkeys(
            one.translate(_ALIKE)
            for text in seen
            for one in (text, *text.split("\n"))
            if one.strip()
        )
        counted = any(_COUNT.fullmatch(one) for one in self.seen)
        self.whole = {
            t for t in self.said if t in self.seen or (t == COUNT and counted)
        }
        inside = sorted({*self.said} - self.whole, key=len, reverse=True)
        self._inside = re.compile("|".join(map(_pattern, inside))) if inside else None
        named = sorted({*groups} & self.whole, key=len, reverse=True)
        names = "|".join(map(_pattern, named))
        self._group = re.compile(
            rf"((?:^|\s)(?:minus|/|from) )({names})|([(, ])({names})(?=: \d)"
        ) if named else None  # fmt: skip

    def __call__(self, text: str) -> str:
        """The text that prints."""
        if (plain := text.translate(_ALIKE)) in self.whole:
            return self.said[plain]
        if "\n" in text:
            lines = [(line, self(line)) for line in text.split("\n")]
            return "\n".join(new for old, new in lines if new or not old)
        if COUNT in self.whole and (found := _COUNT.fullmatch(text)):
            return self.said[COUNT].replace("{n}", found[1])
        if self._group is not None:
            text = self._group.sub(self._name, text)
        if self._inside is None:
            return text
        return self._inside.sub(self._new, text)

    def _name(self, found: re.Match[str]) -> str:
        before, name = (one for one in found.groups() if one is not None)
        new = (self.said[name.translate(_ALIKE)] or name).split("\n")[0]
        return before + re.sub(r"[ ,;]*\(?(?:[Nn] ?= ?)?\{n\}\)?$", "", new)

    def _new(self, found: re.Match[str]) -> str:
        old = found[0].translate(_ALIKE)
        if old in self.said:
            return self.said[old]
        size = re.search(r"\d+", old)  # "N = 86", also as "(N = 86)"
        assert size is not None
        new = self.said[COUNT].replace("{n}", size[0])
        if "(" not in old:
            return new
        if not new:
            return ""  # "Placebo (N = 86)" becomes "Placebo"
        return " " * (old[0] == " ") + (new if new[:1] == "(" else f"({new})")

    def check(self, word: str) -> None:
        """Every text of the user must be there."""
        for old in self.said:
            if old in self.whole or any(self(one) != one for one in self._with(old)):
                continue
            raise InputError(
                f"{word}: there is no text {old!r}. "
                + nearest(old, self.seen, "The texts are")
            )

    def _with(self, old: str) -> list[str]:
        if old == COUNT:
            return [one for one in self.seen if _COUNT.search(one)]
        return [one for one in self.seen if old in one]


def _pattern(old: str) -> str:
    """Finds this text as a word, also with the signs that only look like it."""
    if old == COUNT:
        return r" ?\(N[ \N{NO-BREAK SPACE}]=[ \N{NO-BREAK SPACE}]\d+\)|" + (
            r"(?<!\w)N[ \N{NO-BREAK SPACE}]=[ \N{NO-BREAK SPACE}]\d+"
        )
    alike = {"-": "[-\N{MINUS SIGN}]", " ": "[ \N{NO-BREAK SPACE}]"}
    text = "".join(alike.get(one) or re.escape(one) for one in old)
    before = r"(?<!\w)" if re.match(r"\w", old) else ""
    return before + text + (r"(?!\w)" if re.search(r"\w$", old) else "")


def _group_sizes(board: Board) -> list[tuple[str | None, ...]]:
    """For each column: the N of its headings, from the top down, then of its label.

    ``None`` if a heading is not the name of a group.
    """
    out = []
    for c in board.columns:
        names = c.group.names if c.group is not None else ()
        found: list[str | None] = []
        for text in (*c.spanners, c.label):
            name = text.split("\n")[0]
            if name not in names:
                found.append(None)
                continue
            above = names[: names.index(name) + 1]
            # A subject in two subgroups counts once
            who = [
                x.group.members
                for x in board.columns
                if x.group is not None
                and x.group.names[: len(above)] == above
                and len(x.group.members) == len(c.group.members)  # type: ignore[union-attr]
            ]
            found.append(str(int(np.any(who, axis=0).sum())))
        out.append(tuple(found))
    return out


def _fill(board: Board, sizes: list[tuple[str | None, ...]], said: Said) -> None:
    """Put the N of a group where the user wrote ``{n}`` behind its name."""
    for c, own in zip(board.columns, sizes, strict=True):
        new = [
            text.replace("{n}", n) if n is not None else text
            for text, n in zip((*c.spanners, c.label), own, strict=True)
        ]
        c.spanners, c.label = tuple(new[:-1]), new[-1]
    left: list[str] = []

    def look(text: str) -> str:
        left.append(text)
        return text

    count, board.count_text = board.count_text, ""
    _each(board, look, look)
    board.count_text = count
    for old, new_text in said.items():
        if old != COUNT and "{n}" in new_text and any("{n}" in one for one in left):
            raise InputError(
                f".texts(): the text for {old!r} has {{n}}, and {{n}} is known only in "
                "the name of a group above a column: the number of its subjects."
            )


_NUMBERS = re.compile(r"[^\W\d_]{0}(?:[^\w]|\d)*\d(?:[^\w]|\d)*")
"""A cell with numbers and no letter: ``"1"``, ``"12 (13.9)"``, ``"<0.001"``."""


def _one_place(
    board: Board, said: Said, seen: Sequence[str], word: str | None
) -> dict[str, list[tuple[Row, str]]]:
    """The rows of ``"Smoker > Yes"``, and what the table adds to their name."""
    out = {}
    for old in (x for x in said if " > " in x and not any(x in one for one in seen)):
        found = [row for _, row in rows_named(board.rows, old, among=board.rows)]
        if not found and word:
            known = [path for above, path in paths(board.rows) if len(above) > 1]
            raise InputError(
                f"{word}: there is no row {old!r}. " + nearest(old, known, "Rows are")
            )
        own = old.rpartition(" > ")[2]
        out[old] = [
            (row, "" if row.label == own else row.label.removeprefix(own))
            for row in found
        ]
    return out


def change(board: Board, said: Said, word: str | None) -> None:
    """Change the texts of a table. ``word``: the step, if each text must be there."""
    for old in [one for one in said if one.startswith(HEADS)]:
        if said[old]:
            raise InputError(
                ".texts(): change the meaning of an abbreviation with "
                '.abbreviations({"SD": "spread"}). An empty text removes the line.'
            )
        said = {k: v for k, v in said.items() if k != old}
        board.short, board.explains = {}, False
    if not said:
        return
    if board.look.no_value in said:
        raise InputError(
            f".texts(): for the sign {board.look.no_value!r} write "
            f".stats(no_value={said[board.look.no_value]!r}). It also stands inside "
            "cells and in a note."
        )
    seen: list[str] = []
    new = said

    def look(text: str) -> str:
        seen.append(text)
        return text

    _each(board, look, lambda cell: cell if _NUMBERS.fullmatch(cell) else look(cell))
    one_place = _one_place(board, said, seen, word)
    said = {k: v for k, v in said.items() if k not in one_place}
    groups = {n for c in board.columns if c.group is not None for n in c.group.names}
    texts = Texts(said, seen, groups)
    hidden = board.heads if board.look.headings[0] == "row" else []
    for old in (one for one in said if word and one in hidden):
        if old not in texts.whole and not texts._with(old):
            raise InputError(
                f"{word}: {old!r} is a heading that prints only with "
                '.headings("column"). To name the column of the labels, write '
                f'.headings("row", names=[{said[old] or old!r}]).'
            )
    if word:
        texts.check(word)
    sizes = _group_sizes(board) if any("{n}" in x for x in said.values()) else None
    # A cell changes only as a whole: a word is never changed between numbers.
    _each(
        board,
        texts,
        lambda cell: cell if _NUMBERS.fullmatch(cell) else said.get(cell, cell),
    )
    for row in board.rows:
        row.said = texts(row.said)
    for old, rows in one_place.items():
        for row, rest in rows:
            row.label, row.said = f"{new[old]}{rest}", new[old] if rest else ""
    if sizes is not None:
        _fill(board, sizes, said)
    # "Status: " alone is the name of a block whose note is gone
    board.notes = [n for n in board.notes if n and not n.rstrip().endswith(":")]


def apply(board: Board, look: Look, own: int) -> None:
    """Do every ``.texts()``.

    The steps before ``own`` are from ``subject_data``, and may be about another table.
    """
    board.words_with_comma()
    said = [(i, s, dict(s.what)) for i, s in enumerate(look.steps) if s.kind in KINDS]
    for k, (i, step, texts) in enumerate(said):
        # The same text again, for one table: the last word counts
        later = {old for _, _, more in said[k + 1 :] for old in more}
        texts = {old: new for old, new in texts.items() if old not in later}
        if texts:
            must = i >= own and step.kind == "texts"
            change(board, texts, step.word if must else None)


def _each(board: Board, text: Callable[[str], str], cell: Callable[[str], str]) -> None:
    """Give every text of a table to a function, and take what it gives back."""
    if any(c.count is not None for c in board.columns):
        board.count_text = text(board.count_text)
    if board.cell_text:
        board.cell_text = text(board.cell_text)
    board.stub = text(board.stub)
    if board.look.headings[0] != "row":
        board.heads = [*map(text, board.heads)]
    for column in board.columns:
        column.label = text(column.label)
        column.spanners = tuple(map(text, column.spanners))
    for row in board.rows:
        row.label = text(row.label)
        one_of = text if row.kind == "block" else cell  # an N, as in the headings
        row.cells = {key: one_of(one) for key, one in row.cells.items()}
        row.marks = {key: text(one) for key, one in row.marks.items()}
    board.notes = [*map(text, board.notes)]
