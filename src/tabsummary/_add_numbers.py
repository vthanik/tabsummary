"""The rows of ``.add_numbers()``: numbers that somebody else calculated.

Nothing is calculated here. A row of the frame is one cell, and it must find its place:
the page, the row group, the row and the column. If it finds none, the table stops.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, NoReturn

import numpy as np

from . import _print
from ._arrange import Arranged, Body, Leaf, Line, Pairs, RowStep
from ._board import P_NAME, Have
from ._cells import MISSING, Records
from ._data import Codes, Data, Mask, plain, text_of
from ._errors import InputError, nearest
from ._explain import Behind
from ._groups import People, many
from ._patterns import spread
from ._precision import Look
from ._print import is_precision
from ._words import NAMES, Pattern, Slot

_BRACES = re.compile(r"\{([^{}]*)\}")
_NAMED = 5
"""So many rows are named in the note."""


@dataclass(frozen=True)
class Numbers(RowStep):
    """``.add_numbers()``."""

    data: Data
    rows: tuple[str, ...]
    columns: tuple[str, ...]
    stats: tuple[Pattern, ...]
    given = True

    @property
    def blocks(self) -> int:
        return 0

    def lines(self, body: Body, scope: Pairs) -> list[Line]:
        return _Given(body, self, scope).lines()

    def finish(self, table: Arranged) -> None:
        placed = _placed(table, self)
        if not placed.all():
            first = int(np.flatnonzero(~placed)[0])
            raise InputError(
                f"add_numbers(): {many(int((~placed).sum()), 'row')} of your numbers "
                f"{'has' if (~placed).sum() == 1 else 'have'} no place in this table, "
                f"for example {self.words_of(first, table)}. The table has no such "
                "page or row group."
            )
        if all(step.given for step in table.steps):
            table.note("All numbers were calculated outside this table.")
            return
        names = [
            name for step in table.steps if isinstance(step, Numbers)
            for name in step.labels
        ]  # fmt: skip
        names = [*dict.fromkeys(names)]
        rest = len(names) - _NAMED
        more = f", and {many(rest, 'more row')}" if rest > 0 else ""
        table.note(
            f"Calculated outside this table: {', '.join(names[:_NAMED])}{more}."
        )

    @property
    def labels(self) -> list[str]:
        return [text_of(v) for v in self.data.codes(self.rows[0])[1]]

    def words_of(self, row: int, table: Arranged) -> str:
        """``label 'AUC', arm 'Drug'``."""
        names = [*table.asked.pages, *table.parts[0].row_groups]
        names += [*self.rows, *self.columns]
        said = {n: self.data.values(n)[row] for n in names if n in self.data.names}
        return ", ".join(f"{n} {v!r}" for n, v in said.items())


class Places(Records):
    """The row groups that only the finished numbers know. Nobody stands behind one."""

    def __init__(self, people: People, data: Data, **words: Any) -> None:
        said = {**(words.get("usual") or {}), **(words.get("levels") or {})}
        said = spread(said, data.names, "levels=")
        mine = {n: data.codes(n)[1] for n in data.names if n not in said}
        words["levels"] = {**mine, **(words.get("levels") or {})}
        super().__init__(people, data, **words)

    def _find(self) -> Codes:
        return np.zeros(self.data.count, np.int64)

    def of_subject(self, name: str) -> bool:
        return name not in self.data.names and super().of_subject(name)

    def _from_subjects(self, name: str) -> bool:
        return name not in self.data.names and super()._from_subjects(name)


def read_places(data: Data, row_groups: Sequence[str], records: Records | None) -> Any:
    """The variables of ``row_groups=`` that the table does not know, as their own data.

    ``records``: those of the table, or None for a table of finished numbers.
    """
    own = [n for n in row_groups if records is None or not records.has(n)]
    for name in own:
        data.need(name, "add_numbers(): row_groups=")
    if not own:
        return None
    places = Data(data.frame.select(own).to_native())
    places.finished = True
    return places


# ---- what the user writes


def read_columns(data: Data, said: Any, dims: Sequence[str]) -> tuple[str, ...]:
    """The variables that say in which column of the table a number stands."""
    names = [] if said is None else [said] if isinstance(said, str) else [*said]
    if said is None and all(name in data.names for name in dims):
        return tuple(dims)
    for name in names:
        data.need(name, "add_numbers(): columns=")
    if len(names) == len(dims):
        return tuple(names)
    if not dims:
        raise InputError(
            f"add_numbers(): columns={said!r}, but this table has one column for all "
            "subjects. Leave columns= out, or name the columns in table()."
        )
    named = repr(dims[0] if len(dims) == 1 else [*dims])
    raise InputError(
        f"add_numbers(): the table has columns={named}, so columns= needs "
        f"{many(len(dims), 'column')} of your numbers, which say where a number "
        f"stands. Your numbers have: {', '.join(map(repr, data.names))}."
    )


def check_places(data: Data, places: Mapping[str, Sequence[str]]) -> None:
    """The frame must say on which page, and in which row group, a number stands."""
    for word, names in places.items():
        for name in names:
            if name not in data.names:
                raise InputError(
                    f"add_numbers(): the table has {word}={name!r}, and your numbers "
                    f"have no variable {name}, so nobody knows where they stand. Add "
                    "it to your numbers."
                )


def read_stats(stats: Any, data: Data) -> tuple[Pattern, ...]:
    """``"{mean:.1f} ({sd:.2f})"``: a text, a list, or a dictionary with your labels."""
    if stats is None:
        raise InputError(
            "add_numbers(): write what stands in a cell, with your variables in "
            f'braces: stats="{{{_example(data)}}}".'
        )
    if isinstance(stats, Mapping):
        out = [_read(text, data, str(label)) for label, text in stats.items()]
    else:
        texts = stats if isinstance(stats, list | tuple) else [stats]
        out = [_read(text, data) for text in texts]
    if not out:
        raise InputError("add_numbers(): stats= is empty.")
    listed = len(out) == 1 and not isinstance(stats, str)
    return tuple(replace(p, listed=listed) for p in out)


def _example(data: Data) -> str:
    return next((n for n in data.names if data.is_number(n)), data.names[-1])


def _read(text: Any, data: Data, label: str | None = None) -> Pattern:
    word = "add_numbers(): stats="
    if callable(text):
        raise InputError(f"{word}: a function calculates, and these numbers are done.")
    if not isinstance(text, str) or not text.strip():
        raise InputError(f'{word}: write a text, "{{{_example(data)}}}", not {text!r}.')
    body = f"{{{text}}}" if text in data.names else text
    pieces = _BRACES.split(body)
    if any(sign in piece for piece in pieces[::2] for sign in "{}"):
        raise InputError(f"{word}: a brace has no partner in {text!r}.")
    if len(pieces) == 1:
        raise InputError(
            f"{word}: {text!r} names no variable. Write the names of your variables in "
            f'braces, "{{{_example(data)}}}". '
            + nearest(text, data.names, "They are")
        )
    parts: list[str | Slot] = []
    for i, piece in enumerate(pieces):
        if i % 2 == 0:
            parts += [piece] if piece else []
            continue
        name, _, digits = map(str.strip, piece.partition(":"))
        data.need(name, word.rstrip(":"))
        if digits and not is_precision(digits):
            raise InputError(
                f"{word}: {digits!r} in {text!r} is not a number of decimals. Write "
                f'"{{{name}:.1f}}".'
            )
        parts.append(Slot(name, digits or None))
    if label is None:
        label = "".join(p if isinstance(p, str) else _title(p, data) for p in parts)
        label = label if re.match(r"[nNp]\b", label) else label[:1].upper() + label[1:]
    return Pattern(text, tuple(parts), label, given=True)


def _title(slot: Slot, data: Data) -> str:
    """``SD`` for a variable ``sd``, if the frame has no label for it."""
    own = data.label(slot.name)
    return NAMES[own][0] if own in NAMES else own


# ---- the rows


class _Given:
    """The rows of one ``add_numbers()`` in one section."""

    def __init__(self, body: Body, step: Numbers, scope: Pairs) -> None:
        self.body, self.step, self.scope = body, step, scope
        self.table, self.data = body.table, step.data

    def lines(self) -> list[Line]:
        here = np.ones(self.data.count, bool)
        for name, label in self.scope:
            here &= self._at(name, name, label)
        inside = {name for name, _ in self.scope}
        for name in self.table.asked.subgroups:
            if name not in inside:  # the rows of all subjects name no subgroup
                here &= self.data.codes(name)[0] < 0
        return self._lines(here)

    def _lines(self, here: Mask, above: Pairs = ()) -> list[Line]:
        """The rows of a variable of ``rows=``, with those of the next one below."""
        depth = len(above)
        name, last = self.step.rows[depth], depth == len(self.step.rows) - 1
        codes, values = self.data.codes(name)
        texts: dict[str, Mask] = {}
        for i, value in enumerate(values):
            mask = here & (codes == i)
            if mask.any():
                text = text_of(value)
                texts[text] = texts.get(text, False) | mask
        if depth == 0 and (here & (codes < 0)).any():
            raise InputError(
                f"add_numbers(): rows={name!r} is empty in "
                f"{many(int((codes < 0).sum()), 'row')} of your numbers."
            )
        out = []
        for text, mask in texts.items():
            own = mask
            if not last:  # without a name in the next column it is this row itself
                own = mask & (self.data.codes(self.step.rows[depth + 1])[0] < 0)
            line, path = Line(text, said=text, kind="heading"), (*above, (name, text))
            if own.any():
                line.kind = "value"
                line = self._filled(line, own, path)
            if not last:
                line.below += self._lines(mask & ~own, path)
            out.append(line)
        return out

    def _filled(self, line: Line, rows: Mask, path: Pairs) -> Line:
        name, (column, _) = line.label, path[-1]
        look = self.body.look_of(
            self.step, {name}, self.scope, self.step.stats[0], path
        )  # fmt: skip
        self.body.board.look = look

        def place(leaf: Leaf) -> Any:
            at = rows.copy()
            for own, (dim, label) in zip(self.step.columns, leaf.splits, strict=False):
                at &= self._at(own, dim, label)
            return np.flatnonzero(at)

        def cell(p: Pattern, leaf: Leaf) -> str:
            found = place(leaf)
            if leaf.is_whole or not len(found):
                return ""
            if len(found) > 1:
                self._two_rows(found, [name, *leaf.path])
            _placed(self.table, self.step)[found] = True
            values = {n: self.data.values(n)[found[0]] for n in p.names}
            parts = tuple(self._exact(x, look) if isinstance(x, Slot) else x
                          for x in p.parts)  # fmt: skip
            return self.body.board.write(
                replace(p, parts=parts), Have(values),
                kind="number", column=column, level=name,
                within=self.body.section, group=leaf.key,
            )  # fmt: skip

        text = "Calculated outside this table. .records is this row of your numbers."
        out = self.body.with_statistics(
            line, self.step.stats, cell, lambda p: p.text,
            lambda leaf: Behind((text,), None, place(leaf), self.data),
        )  # fmt: skip
        if not out.cells:
            out.kind = "heading"
        return out

    def _exact(self, slot: Slot, look: Look) -> Slot:
        """The decimals: those in braces, those of ``.precision()``, or as the data."""
        word = f"add_numbers(): stats={{{slot.name}}}"
        if slot.precision is not None:
            self.data.no_text(slot.name, word)
            return slot
        values = [v for v in self.data.values(slot.name) if isinstance(v, int | float)]
        own, said = _print.places(values).same, None
        name = slot.name.replace("_", " ")
        best = (False, False, False)  # the more exact step wins, as in Look.precision()
        for i, step in enumerate(look.steps):
            named = not isinstance(step.what, str)
            text = step.what.get(name) if isinstance(step.what, Mapping) else step.what
            if text is None or (not named and not own):
                continue
            look.used.add(i)
            if (key := (not step.of_theme, step.of_rows, named)) >= best:
                best, said = key, text
        if said is not None:
            self.data.no_text(slot.name, word)
        is_p = P_NAME.fullmatch(slot.name)
        return Slot(slot.name, said or (None if is_p else f".{own}f"))

    # ---- where a row of the frame stands

    def _at(self, own: str, name: str, label: str) -> Mask:
        """The rows of the frame with this value of a column of the table."""
        key = ("numbers", id(self.step), own, name)
        kept = self.table.kept
        if key not in kept:
            kept[key] = self._places_of(own, name)
        codes, texts = kept[key]
        hits = np.array([text == label for text in texts])
        out: Mask = hits[codes]
        return out

    def _places_of(self, own: str, name: str) -> tuple[Any, list[str]]:
        """What the table calls each value of the frame. The last one is "no value"."""
        table, (codes, values) = self.table, self.data.codes(own)
        every = (self.body.records, *(p.records for p in table.parts))
        records = next(one for one in every if one.has(name))
        known = [*records.cuts(name, "columns=")]
        if name == table.asked.whose_total and table.asked.total is not None:
            known.append(table.asked.total)
        spelled = _spelled(records.levels.get(name))
        texts = []
        for value in values:
            text = text_of(value)
            text = text if text in known else spelled.get(text, text)
            if text not in known:
                raise InputError(
                    f"add_numbers(): {own} of your numbers holds {text!r}, and the "
                    f"table has no such value of {name}. "
                    + nearest(text, known, "It has")
                )
            texts.append(text)
        if (codes < 0).any() and name not in table.asked.subgroups:
            if MISSING not in known:
                raise InputError(
                    f"add_numbers(): {own} is empty in "
                    f"{many(int((codes < 0).sum()), 'row')} of your numbers, so nobody "
                    "knows where they stand."
                )
            texts.append(MISSING)
        else:
            texts.append("")
        return codes, texts

    def _two_rows(self, rows: Any, where: Sequence[str]) -> NoReturn:
        said = {
            *self.step.rows, *self.step.columns, *(name for name, _ in self.scope),
            *(name for p in self.step.stats for name in p.names),
        }  # fmt: skip
        apart = [
            n for n in sorted(self.data.names, key=self.data.is_number)  # text first
            if n not in said and len({self.data.values(n)[i] for i in rows}) > 1
        ]
        hint = "Keep one of them."
        if apart:
            hint = (
                f"{apart[0]} tells them apart: name it in rows=, or make it a column, "
                "a row group or a page of the table."
            )
        raise InputError(
            f"add_numbers(): {len(rows)} rows of your numbers belong to one cell, "
            f"{', '.join(map(repr, where))}. {hint}"
        )


def _spelled(levels: Any) -> dict[str, str]:
    """The names that ``levels=`` gives to single values of the data."""
    out = {}
    for label, meant in levels.items() if isinstance(levels, Mapping) else ():
        own = meant if isinstance(meant, list | tuple | set | frozenset) else [meant]
        if len(own) == 1:
            out[text_of(plain(next(iter(own))))] = str(label)
    return out


def _placed(table: Arranged, step: Numbers) -> Mask:
    """Which rows of the frame stand in the table?"""
    out: Mask = table.kept.setdefault(
        ("placed", id(step)), np.zeros(step.data.count, bool)
    )
    return out
