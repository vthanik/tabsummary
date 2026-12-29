"""Own words for any text that prints: ``.texts({...})`` and ``texts=`` of a figure."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import Any

from ._board import COUNT, Board
from ._errors import InputError, nearest
from ._steps import Look

_COUNT = re.compile(r"N = (\d+)")
_ALIKE = str.maketrans("\N{MINUS SIGN}\N{NO-BREAK SPACE}", "- ")
"""Signs that look like those of the keyboard."""

Said = Mapping[str, str]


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
    return {old: new or "" for old, new in texts.items()}


class Texts:
    """Changes texts.

    A text that is there as a whole changes only as a whole, so ``{"n": "Subjects"}``
    leaves "Sex, n (%)" alone. Any other is changed inside.
    """

    def __init__(self, said: Said, seen: Iterable[str]) -> None:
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
        words = "|".join(map(_pattern, inside))
        self._inside = re.compile(rf"(?<!\w)(?:{words})(?!\w)") if inside else None

    def __call__(self, text: str) -> str:
        """The text that prints."""
        if (plain := text.translate(_ALIKE)) in self.whole:
            return self.said[plain]
        if "\n" in text:
            return "\n".join(map(self, text.split("\n")))
        if COUNT in self.whole and (found := _COUNT.fullmatch(text)):
            return self.said[COUNT].replace("{n}", found[1])
        if self._inside is None:
            return text
        return self._inside.sub(
            lambda found: self.said[found[0].translate(_ALIKE)], text
        )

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
        return [one for one in self.seen if old in one]


def _pattern(old: str) -> str:
    """Finds this text, also with the signs that only look like it."""
    alike = {"-": "[-\N{MINUS SIGN}]", " ": "[ \N{NO-BREAK SPACE}]"}
    return "".join(alike.get(one) or re.escape(one) for one in old)


def change(board: Board, said: Said, word: str | None) -> None:
    """Change the texts of a table. ``word``: the step, if each text must be there."""
    if board.look.no_value in said:
        raise InputError(
            f".texts(): for the sign {board.look.no_value!r} write "
            f".stats(no_value={said[board.look.no_value]!r}). It also stands inside "
            "cells and in a note."
        )
    seen: list[str] = []

    def look(text: str) -> str:
        seen.append(text)
        return text

    _each(board, look, look)
    texts = Texts(said, seen)
    if word:
        texts.check(word)
    # A cell changes only as a whole: a word is never changed between numbers.
    _each(board, texts, lambda cell: said.get(cell, cell))
    board.notes = [note for note in board.notes if note]


def apply(board: Board, look: Look, own: int) -> None:
    """Do every ``.texts()``.

    The steps before ``own`` are from ``subject_data``, and may be about another table.
    """
    for i, step in enumerate(look.steps):
        if step.kind == "texts":
            change(board, dict(step.what), step.word if i >= own else None)


def _each(board: Board, text: Callable[[str], str], cell: Callable[[str], str]) -> None:
    """Give every text of a table to a function, and take what it gives back."""
    if any(c.count is not None for c in board.columns):
        board.count_text = text(board.count_text)
    board.stub = text(board.stub)
    board.heads = [*map(text, board.heads)]
    for column in board.columns:
        column.label = text(column.label)
        column.spanners = tuple(map(text, column.spanners))
    for row in board.rows:
        row.label = text(row.label)
        row.cells = {key: cell(one) for key, one in row.cells.items()}
    board.notes = [*map(text, board.notes)]
