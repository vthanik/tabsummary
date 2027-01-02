"""The rows of ``.add_summary()``: statistics of numbers."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import compress
from typing import Any

import numpy as np

from . import _print
from ._arrange import VARIABLES, Body, Leaf, Line, Pairs, RowStep, Side, level_of
from ._board import Have
from ._compare import Source
from ._compared import units_from
from ._data import Data, Mask, text_of
from ._errors import InputError, warn
from ._explain import Behind
from ._groups import many
from ._statistics import METHODS, dates, describe, note_intervals, of_dates
from ._words import Pattern, joined_name, said_elsewhere


@dataclass(frozen=True)
class Summary(RowStep):
    """``.add_summary()``."""

    variables: tuple[str, ...]
    stats: tuple[Pattern, ...]
    where: Mapping[str, Any] | None = None
    heading: str | bool = True
    text: str | None = None
    can_stand_beside = True
    has_missing = True
    kinds = frozenset({"numbers"})

    def goes_on(self, before: RowStep) -> bool:
        return isinstance(before, Summary) and before.where == self.where

    def lines(self, body: Body, scope: Pairs) -> list[Line]:
        return _Described(body, self, scope).lines()


# ---- add_summary


def _unit_column(data: Data, name: str) -> str | None:
    """The text variable with the unit, if its name says so: WEIGHTU, weight_unit."""
    letter = "u" if name.islower() else "U"
    near = [f"{name}{letter}", f"{name}_unit", f"{name}_units"]
    if name[-1:] in ("N", "n"):  # LBSTRESN and LBSTRESU
        near.append(f"{name[:-1]}{letter}")
    found = (n for n in near if n in data.names and not data.is_number(n))
    return next(found, None)


def fits_dates(p: Pattern) -> bool:
    """The middle of dates is a date again, but their SD or their sum is none."""
    return p.call is None and all(of_dates(s.name) for s in p.slots)


class _Described:
    """The rows of one ``add_summary()`` in one section."""

    def __init__(self, body: Body, step: Summary, scope: Pairs) -> None:
        self.body, self.step, self.scope = body, step, scope
        self.table, self.records = body.table, body.records
        self.names = sorted({s.name for p in step.stats for s in p.slots})

    def lines(self) -> list[Line]:
        if VARIABLES in self.table.asked.columns:
            names = {leaf.variable for leaf in self.body.leaves}
            if not {*self.step.variables} <= names:
                raise AssertionError(names)
            line = self._line(None)
            return line.below or [line]
        out: list[Line] = []
        for name in self.step.variables:
            if self.body.is_absent(name, self.scope):
                continue
            line = self._line(name)
            if not self.step.heading:
                out += self._without_heading(line)
                continue
            named = (self.body.headed and line.said) or self.table.levels_beside
            named = named or isinstance(self.step.heading, str)
            keep = named or line.cells or not line.below
            out += [line] if keep else line.below
        return out

    def _without_heading(self, line: Line) -> list[Line]:
        """The statistics alone. The number of empty values stands beside the first."""
        if self.table.levels_beside:  # the column of the names stays, and is empty
            return [replace(line, label="", said="")]
        line.below[0].variable = line.variable
        return line.below

    def _called(self, name: str) -> str:
        return self.step.called(self.records, name)

    def _known(self, name: str) -> Mask:
        out: Mask = self.records.codes(name, "add_summary()")[0] >= 0
        return out

    def _fits(self, p: Pattern, name: str) -> bool:
        """A date has no SD, so the usual "Mean (SD)" stays away."""
        return fits_dates(p) or not self.records.origin(name).is_date(name)

    def _line(self, name: str | None) -> Line:
        stats, table = self.step.stats, self.table
        if name is not None and not table.across:
            stats = tuple(p for p in stats if self._fits(p, name))
        beside = len(stats) == 1 and not stats[0].listed
        label = "" if name is None else self._called(name)
        if name is not None and isinstance(self.step.heading, str):
            label = self.step.heading
        line = Line(label, said=label, variable=name)
        if beside and name is None:
            line.label = stats[0].label(level_of(stats[0]))
        elif beside and not table.across:
            named = joined_name if table.same is None else said_elsewhere
            line.label = named(label, stats[0], level_of(stats[0]))

        def cell(p: Pattern, leaf: Leaf) -> str:
            own = name or str(leaf.variable)
            if leaf.is_whole or own not in self.step.variables:
                return ""
            if name is None and self.body.is_absent(own, self.scope):
                return ""
            if not self._fits(p, own):
                return ""
            have, x = self._have(own, leaf, p)
            self.body.board.look = self.body.look_of(
                self.step, {own, self._called(own)}, self.scope, p
            )
            return self.body.board.write(
                p, have, kind="summary", column=own,
                within=self.body.section, group=leaf.key, rows=lambda: x,
            )  # fmt: skip

        def ways(p: Pattern) -> str:
            return f"{self.section_key}|{name}|{p.text}"

        out = self.body.with_statistics(
            line, stats, cell, ways, lambda leaf: self._behind(name, leaf),
            lambda stats: self._source(name, stats),
        )  # fmt: skip
        if not out.cells:
            out.kind = "heading"
        return out

    def _behind(self, name: str | None, leaf: Leaf) -> Behind:
        """For ``.explain()``."""
        own = name or str(leaf.variable)
        have, _ = self._have(own, leaf, self.step.stats[0])
        scope = self.scope + leaf.splits
        rows = self._rows_of(own, leaf.splits)
        where = self.body.where_in_words(scope, self.step.where)
        text = f"Uses {many(len(rows), 'value')} of {self._called(own)}"
        lines = [f"{text}: {where}." if where else f"{text}."]
        missing, whole = have.values["missing"], have.values["N"]
        absent = whole - missing - have.values["n"]
        gone = [f"{many(missing, 'subject')} without a value."] if missing else []
        gone += [f"{many(absent, 'subject')} without a record."] if absent > 0 else []
        lines.append(" ".join([*gone, f"N is {whole}."]))
        return Behind(tuple(lines), self.records, rows)

    def _rows_of(self, name: str, splits: Pairs) -> Any:
        """The records with a value that counts."""
        found = self.body.chosen(self.scope + splits, self.step.where).rows
        return self._one_each(name, found[self._known(name)[found]], splits)

    def _source(self, name: str | None, stats: Sequence[Pattern]) -> Source | None:
        """The values of each group, for a comparison."""
        if name is None or self.records.origin(name).is_date(name):
            return None
        records, x = self.records, self.records.floats(name, "add_summary()")

        def counted(side: Side) -> tuple[Any, Any, Any]:
            rows = self._rows_of(name, side.splits)
            return records.subject[rows], x[rows], rows

        return Source(
            "numbers", lambda side: counted(side)[1], name, None,
            self.body.section, self._places(name, False, x),
            names=tuple(one for p in stats for one in p.names),
            units=lambda sides: units_from(self.body, sides, counted),
            label=self._called(name),
        )  # fmt: skip

    @property
    def section_key(self) -> str:
        return self.body.section

    def _have(self, name: str, leaf: Leaf, p: Pattern) -> tuple[Have, Any]:
        kept = self.body.kept
        level = level_of(p)
        key = ("numbers", id(self.step), self.scope, name, leaf.splits, level)
        if key not in kept:
            kept[key] = self._calculate(name, leaf, level)
        found: tuple[Have, Any] = kept[key]
        return found

    def _calculate(self, name: str, leaf: Leaf, level: float) -> tuple[Have, Any]:
        """The numbers, and the values behind them."""
        records, table = self.records, self.table
        scope = self.scope + leaf.splits
        rows = self.body.chosen(scope, self.step.where).rows
        known = self._known(name)
        have = self._rows_of(name, leaf.splits)
        date = records.origin(name).is_date(name)
        x = records.floats(name, "add_summary()")
        if date:
            mask = np.zeros(records.data.count, bool)
            mask[have] = True
            values = dates(records.origin(name), name, mask, self.names)
        else:
            values = describe(x[have], self.names, level)
        subjects = records.subject
        gone = np.setdiff1d(subjects[rows[~known[rows]]], subjects[have])
        whole = table.size(table.subjects_only(scope))
        values = {**values, "n": len(have), "N": whole, "missing": len(gone)}
        values["missing percent"] = 100 * len(gone) / whole if whole else None
        places = self._places(name, date, x)
        self._note(name, x, known)
        self._warn_of_units(name, have)
        return (
            Have(
                values, places=places, methods=METHODS, confidence=level,
                parts={"missing percent": (len(gone), whole)},
            ),
            x[have],
        )  # fmt: skip

    def _places(self, name: str, date: bool, x: Any) -> _print.Places:
        """The decimals: the same at all visits of a test, in every column and page."""
        test = tuple(p for p in self.scope if not self.table.is_subject(p[0]))
        test = test[:-1] if len(test) > 1 or self._is_one_test(test, x) else test
        key = ("places", id(self.step), test, name)
        kept = self.body.kept
        if key not in kept:
            at = self.body.chosen(test, self.step.where).at
            kept[key] = _print.places([]) if date else self._like_value(name, at, test)
        found: _print.Places = kept[key]
        return found

    def _is_one_test(self, test: Pairs, x: Any) -> bool:
        """Is the only section a visit? Then all values are about as large."""
        if not test:
            return False
        at = self.body.chosen((), self.step.where).at
        cuts = self.records.cuts(test[0][0], "sections=").values()
        values = [np.abs(x[at][one.rows[at]]) for one in cuts]
        middles = [np.nanmedian(v) for v in values if not np.isnan(v).all()]
        return bool(middles) and max(middles) <= 2 * min(middles)

    def _like_value(self, name: str, at: Any, test: Pairs) -> _print.Places:
        """A change gets the decimals of its value, all others get their own ones."""
        mine, subject = self._own_places(name, at, test), self.records.subject[at]
        if np.bincount(subject).max(initial=0) < 2:
            return mine  # one record for each subject: no visit before
        names = [n for s in self.body.part.steps if isinstance(s, Summary)
                 for n in s.variables]  # fmt: skip
        before = {
            other: self._own_places(other, at, test)
            for other in names[: names.index(name)]
            if not self.records.origin(other).is_date(other)
        }

        def change_of(names: Sequence[str]) -> Iterator[str]:
            values = [
                self.records.floats(n, "add_summary()")[at] for n in [name, *names]
            ]
            is_change = _print.is_change(np.array(values[1:]), values[0], subject)
            return compress(names, is_change)

        unlike = [n for n, places in before.items() if places != mine]
        if not unlike or not any(change_of(unlike)):  # the others change no decimals
            return mine
        return before[next(change_of([*before]))]

    def _own_places(self, name: str, at: Any, test: Pairs) -> _print.Places:
        key = ("own places", id(self.step.where), test, name)
        kept = self.body.kept
        if key not in kept:
            kept[key] = _print.places(self.records.floats(name, "add_summary()")[at])
        found: _print.Places = kept[key]
        return found

    def _note(self, name: str, x: Any, known: Mask) -> None:
        board = self.body.board
        for level in {level_of(p) for p in self.step.stats}:
            names = [
                s.name
                for p in self.step.stats
                for s in p.slots
                if level_of(p) == level and self._fits(p, name)
            ]
            at = self.body.chosen((), self.step.where).at
            rows = np.zeros(len(x), bool)
            rows[at[known[at]]] = True
            note_intervals(board, names, x, rows, self._called(name), level)

    def _warn_of_units(self, name: str, rows: Any) -> None:
        """A mean of kg and pounds is no weight. Nobody sees it in the table."""
        data, key = self.records.origin(name), ("units", id(self.step), name)
        unit = _unit_column(data, name)
        if unit is None or key in self.body.kept or self.names == ["n"]:
            return
        codes, values = self.records.codes(unit)
        kinds = [text_of(values[c]) for c in np.unique(codes[rows]) if c >= 0]
        if len(kinds) > 1:
            self.body.kept[key] = kinds
            section = f" ({self.body.section})" if self.body.section else ""
            warn(
                f"add_summary(): {name} has {len(kinds)} units in one cell{section}: "
                f"{', '.join(kinds[:4])}. A mean of both is wrong. Convert the values, "
                f"or choose one unit with where={{{unit!r}: {kinds[0]!r}}}."
            )

    def _one_each(self, name: str, rows: Any, splits: Pairs) -> Any:
        """A mean needs one value for each subject."""
        records = self.records
        ids, first, often = np.unique(
            records.subject[rows], return_index=True, return_counts=True
        )
        if len(ids) == len(rows):
            return rows
        codes = records.codes(name)[0][rows]
        same = len(np.unique(np.stack([records.subject[rows], codes]), axis=1).T)
        chosen = any(rank is not None for rank in records.ranks.values())
        if same == len(ids) and (chosen or records.of_subject(name)):
            return rows[np.sort(first)]
        if any(rank is None for rank in records.ranks.values()):
            text = "ach value is used, and a subject can have several."
            label = self._called(name)
            self.table.note(f"{label}: e{text}" if label else f"E{text}")
            return rows
        who = records.person(int(rows[first[often.argmax()]]))
        total = self.table.asked.total
        if records.crossover and total in dict(splits).values():
            raise InputError(
                f"add_summary(): in the column {total!r} subject {who!r} has a value "
                f"of {name} for both treatments, and a mean needs one for each "
                "subject. Leave total= out."
            )
        section = f" ({self.body.section})" if self.body.section else ""
        raise InputError(
            f"add_summary(): subject {who!r} has {int(often.max())} values of {name} "
            f"in one column{section}. Choose one: with where=, with sections= for each "
            f'visit or test, or with per_subject={{{name!r}: "highest"}}.'
        )
