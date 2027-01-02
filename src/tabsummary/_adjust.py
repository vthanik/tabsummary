"""What stands behind ``strata=`` and ``covariates=`` of a comparison.

A comparison inside strata, or with a model, needs one line for each thing that is
compared: a row of the data, or a subject. `Units` finds them, with their strata and
their covariates. The models are those of ``ts.stat``.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any

import numpy as np
from numpy.typing import NDArray

from ._ask import Ask
from ._data import Data, Floats, Mask, text_of
from ._errors import InputError
from ._groups import Group, levels_of, many, natural

if TYPE_CHECKING:
    from .stat._fit import Fit

Index = NDArray[np.intp]


@dataclass(frozen=True)
class Way:
    """How a comparison is made, beside the two groups."""

    strata: tuple[str, ...] = ()
    adjust: tuple[str, ...] = ()
    confidence: float = 0.95
    classes: tuple[str, ...] = ()
    """Variables of numbers that are categories in the model."""

    def text(self, label: Callable[[str], str]) -> str:
        """``"stratified by Sex, adjusted for Baseline"``."""
        parts = []
        if self.strata:
            parts.append(f"stratified by {listed(label(s) for s in self.strata)}")
        if self.adjust:
            shown = (_shown(a, label) for a in self.adjust)
            parts.append(f"adjusted for {listed(shown)}")
        return ", ".join(parts)


def _shown(term: str, label: Callable[[str], str]) -> str:
    return " by ".join(label(name) for name in columns_of(term))


def listed(words: Any) -> str:
    """``"a, b and c"``."""
    *first, last = [*words] or [""]
    return f"{', '.join(first)} and {last}" if first else last


def first_ten(names: Iterable[str]) -> str:
    """``"A, B and C"``, and a number in place of the names after the tenth."""
    first, more = (names := [*names])[:10], len(names) - 10
    return listed([*first, many(more, "other")] if more > 0 else first)


def columns_of(term: str) -> list[str]:
    """The variables of ``"BASE*AVISIT"``."""
    return [x.strip() for x in re.split(r"[*:]", term)]


def without(way: Way, column: str) -> Way:
    """Inside the women, sex explains nothing."""
    strata = tuple(s for s in way.strata if s != column)
    rest = dict.fromkeys(rest_of(a, column) for a in way.adjust)
    return replace(way, strata=strata, adjust=tuple(filter(None, rest)))


def rest_of(term: str, column: str) -> str:
    """What stays of ``"SEX*AGE"`` inside the women: ``"AGE"``."""
    sign = "*" if "*" in term else ":"
    return sign.join(c for c in columns_of(term) if c != column)


# ---- who is compared


@dataclass(frozen=True)
class Units:
    """One line for each thing that is compared."""

    ask: Ask
    groups: tuple[Group, ...]
    group: Index
    """The place of its group in ``groups``."""
    subject: Index
    y: Floats
    """The number; for shares 1 or 0; for categories the place of the level."""
    rows: Index | None = None
    """Its row of the data, if it is one."""
    known: Index | None = None
    """For subjects: rows of the data where their other variables are looked up."""
    any_value: bool = False
    """May a subject have several values? Then the first one is taken."""

    def only(self, keep: NDArray[np.bool_]) -> Units:
        return replace(
            self, group=self.group[keep], subject=self.subject[keep], y=self.y[keep],
            rows=None if self.rows is None else self.rows[keep],
        )  # fmt: skip

    def column(self, name: str, word: str, category: bool = False) -> list[Any]:
        """The values of a variable, one for each unit. Numbers, or names of levels."""
        codes, known = self._codes(name, word, category)
        values = [*known, None]  # the code of nothing is -1
        return [values[i] for i in codes.tolist()]

    def _codes(self, name: str, word: str, category: bool) -> tuple[Index, list[Any]]:
        """The place of each unit's value in the list of all values, or -1."""
        data, subjects = self.ask.data, self.ask.people.table
        if self.rows is not None and name in data.names:
            codes, known = _values(data, name, self.ask, category)
            return codes[self.rows], known
        if name in subjects.names:
            key = ("covariate", "of subjects", name, category)
            owner = self.ask.people.subject
            first, known = self.ask.once(
                key, lambda: self._first(subjects, owner, None, name, word, category)
            )
            return first[self.subject], known
        if name in data.names:
            table, owner, rows = data, self.ask.rows.subject, self.known
        else:
            table = data if len(data.names) >= len(subjects.names) else subjects
            table.need(name, word)
        first, known = self._first(table, owner, rows, name, word, category)
        return first[self.subject], known

    def _first(
        self, table: Data, owner: Index, rows: Index | None, name: str, word: str,
        category: bool,
    ) -> tuple[Index, list[Any]]:  # fmt: skip
        """The one value of each subject, as its place in the list of all values."""
        codes, known = _values(table, name, self.ask, category)
        at = np.arange(table.count) if rows is None else rows
        at = at[(codes[at] >= 0) & (owner[at] >= 0)]
        who, own = owner[at], codes[at]
        size = 1 + max(owner.max(initial=-1), self.ask.people.subject.max(initial=-1))
        first = np.full(size, -1, np.intp)
        first[who[::-1]] = own[::-1]  # the first record of a subject comes last
        if (other := first[who] != own).any() and not self.any_value:
            i = int(np.argmax(other))
            raise InputError(
                f"{word}: {table.label(name)} changes within a subject, from "
                f"{text_of(known[first[who[i]]])} to {text_of(known[own[i]])}. It "
                "needs one value for each subject."
            )
        return first, known

    def not_listed(self, names: Iterable[str]) -> list[tuple[Mask, str]]:
        """Units that ``levels=`` leaves out, and the values that they have.

        Each unit stands once, and never if it has no value in one of the variables.
        """
        ask, word = self.ask, "covariates="
        plain = replace(self, any_value=True, ask=ask.once(
            ("covariate", "all values"), lambda: replace(ask, levels={}, memo={})
        ))  # fmt: skip
        names = [*names]
        found = {name: plain._codes(name, word, category=True) for name in names}
        open_ = ~np.isnan(self.y)
        for codes, _ in found.values():
            open_ &= codes >= 0
        out = []
        for name in names:
            if name not in ask.levels:
                continue
            codes, known = found[name]
            gone = open_ & (self._codes(name, word, category=True)[0] < 0)
            if gone.any():
                values = sorted({known[i] for i in codes[gone].tolist()}, key=natural)
                more = ", ..." if len(values) > 3 else ""
                label = (ask.data if name in ask.data.names else ask.people.table).label
                shown = f"{', '.join(values[:3])}{more}"
                out.append((gone, f"another value of {label(name)} ({shown})"))
                open_ &= ~gone
        return out

    def strata(self, names: Sequence[str]) -> tuple[Units, Index, int]:
        """Units that have a stratum, the stratum of each, and the number of strata."""
        if not names:
            return self, np.zeros(len(self.y), np.intp), 1
        columns = [self._codes(n, "strata=", category=True) for n in names]
        each = np.stack([codes for codes, _ in columns], axis=1)
        keep = (each >= 0).all(axis=1)
        both = np.zeros(int(keep.sum()), np.intp)
        for codes, known in columns:
            both = both * (len(known) + 1) + codes[keep]
        _, at, codes = np.unique(both, return_index=True, return_inverse=True)
        there = [
            str(tuple(known[i] for i, (_, known) in zip(own, columns, strict=True)))
            for own in each[keep][at].tolist()
        ]
        place = np.zeros(len(there), np.intp)
        place[sorted(range(len(there)), key=there.__getitem__)] = range(len(there))
        return self.only(keep), place[codes.ravel()], len(there)

    def counts(self, stratum: Index, many_strata: int, levels: int) -> Floats:
        """How many: for each stratum, group and level."""
        out = np.zeros((many_strata, len(self.groups), levels))
        np.add.at(out, (stratum, self.group, self.y.astype(int)), 1)
        return out


def _values(
    data: Data, name: str, ask: Ask, category: bool
) -> tuple[Index, list[Any]]:
    """The variable as a model needs it: numbers, or names of levels.

    Each value is a place in the list of all different values, and -1 is no value.
    """

    def values() -> list[Any]:
        if name not in ask.levels:
            if data.is_number(name) and not (category or data.is_category(name)):
                return [None if v != v else float(v) for v in data.floats(name)]
            return [None if v is None else text_of(v) for v in data.values(name)]
        out: list[Any] = [None] * data.count
        for one in levels_of(data, name, ask.levels):
            for i in np.flatnonzero(one.mask):
                out[i] = one.label
        return out

    def make() -> tuple[Index, list[Any]]:
        known: dict[Any, int] = {}
        codes = [
            -1 if v is None else known.setdefault(v, len(known)) for v in values()
        ]
        return np.array(codes, np.intp), [*known]

    key = ("covariate", id(data), name, category)
    found: tuple[Index, list[Any]] = ask.once(key, make)
    return found


def units_of(ask: Ask, source: Any, groups: Sequence[Group]) -> Units:
    """The units behind a row of the table."""
    if source.units is not None:
        found: Units = source.units(groups)
        return replace(found, ask=ask)
    parts = [np.flatnonzero(source.rows(g)) for g in groups]
    rows = np.concatenate(parts).astype(np.intp)
    group = np.repeat(np.arange(len(groups)), [len(part) for part in parts])
    y = source.hit[rows].astype(float)
    return Units(ask, tuple(groups), group, ask.rows.subject[rows], y, rows)


# ---- models


def fit(
    ask: Ask, source: Any, groups: Sequence[Group], ref: Group, way: Way,
    logs: bool = False,
) -> Fit:  # fmt: skip
    """The model behind one row of the table. Every model is fitted once."""
    key = (
        "model", source.kind, source.column, source.level, source.within,
        tuple(g.key for g in groups), ref.key, way, logs,
    )  # fmt: skip
    out: Fit = ask.once(key, lambda: _fit(ask, source, groups, ref, way, logs))
    return out


def _fit(
    ask: Ask, source: Any, groups: Sequence[Group], ref: Group, way: Way, logs: bool
) -> Fit:
    units = units_of(ask, source, groups)
    found = _of_units(ask, source, units, ref, way, logs)
    if found.fit.rows_read > found.fit.rows_used:
        adjust = [c for term in way.adjust for c in columns_of(term)]
        columns = [n for n in dict.fromkeys([*way.strata, *adjust])
                   if n != ask.people.by[0]]  # fmt: skip
        others = [(int(rows.sum()), said) for rows, said in units.not_listed(columns)]
        found = replace(found, more={"not listed": others})
    return found


def _of_units(
    ask: Ask, source: Any, units: Units, ref: Group, way: Way, logs: bool
) -> Fit:
    data, reference = model_columns(units, way, ref)
    _check_complete(source, data)
    more: dict[str, Any] = {
        "reference": reference,
        "levels": {ask.people.by[0]: _present(units)},
        "means": ask.people.by[0],
        "confidence": way.confidence,
    }
    terms = _terms(ask, way)
    if source.kind == "numbers":
        from .stat.linear import linear

        y = _logs(units.y, source) if logs else units.y
        return linear(y, data, terms, **more)
    if source.kind == "share":
        from .stat.logistic import logistic

        return logistic(units.y, data, terms, **more)
    from .stat.cox_model import cox

    assert units.rows is not None
    terms = [t for t in terms if t not in way.strata]
    strata = [data[s] for s in way.strata]
    if len(strata) > 1:
        cells = [
            None if None in c else " | ".join(c) for c in zip(*strata, strict=True)
        ]
        strata = [cells]
    time = source.time[units.rows]
    data = {k: v for k, v in data.items() if k not in way.strata}
    return cox(time, units.y, data, terms, strata=strata[0] if strata else None, **more)


def _check_complete(source: Any, data: Mapping[str, Sequence[Any]]) -> None:
    """A model needs somebody with a value in all variables."""
    others = [*data][1:]
    if any(None not in values for values in zip(*data.values(), strict=True)):
        return
    raise InputError(
        f"covariates=: nobody has a value of {listed(others)} together with one of "
        f"{source.label or source.column}, so there is no model. Look at the missing "
        "values, or leave the variable out."
    )


def _logs(y: Floats, source: Any) -> Floats:
    if (y <= 0).any():
        raise InputError(
            f"mean ratio: {source.column} has values of 0 or below, and they have no "
            "logarithm."
        )
    return np.log(y)


def _present(units: Units) -> list[str]:
    here = set(units.group.tolist())
    return [g.key for i, g in enumerate(units.groups) if i in here]


def _terms(ask: Ask, way: Way) -> list[str]:
    by = ask.people.by[0]
    alone = not any(by in columns_of(term) for term in way.adjust)
    return [*([by] if alone else []), *way.strata, *way.adjust]


def model_columns(
    units: Units, way: Way, ref: Group
) -> tuple[dict[str, list[Any]], dict[str, Any]]:
    """The variables of the model, and what each category is compared with."""
    by = units.ask.people.by[0]
    out: dict[str, list[Any]] = {by: [units.groups[i].key for i in units.group]}
    for name in way.strata:
        out[name] = units.column(name, "strata=", category=True)
    for term in way.adjust:
        for name in columns_of(term):
            if name not in out:
                out[name] = units.column(name, "covariates=", name in way.classes)
    return out, {by: ref.key}


def without_stratum(
    ask: Ask, source: Any, groups: Sequence[Group], names: Sequence[str]
) -> list[str]:
    """The notes about what is in no stratum, and so in no comparison."""
    subjects = ask.people.table
    if all(
        name in subjects.names and (_values(subjects, name, ask, True)[0] >= 0).all()
        for name in names
    ):
        return []  # the same answer for each row, without looking at its subjects
    units = units_of(ask, source, groups)
    kept = units.strata(names)[0]
    gone = len(np.unique(units.subject)) - len(np.unique(kept.subject))
    if not gone:
        return []
    others = [
        (len(np.unique(units.subject[rows])), said)
        for rows, said in units.not_listed(names)
    ]
    return _excluded("comparison", gone, "subject", "a missing stratum", others)


def left_out(found: Fit) -> list[str]:
    """The notes about rows that the model could not use."""
    fit = found.fit
    gone = fit.rows_read - fit.rows_used
    word = "record" if fit.subjects and fit.subjects < fit.rows_used else "subject"
    others = found.more.get("not listed", [])
    return _excluded("model", gone, word, "missing values", others)


def _excluded(
    what: str, gone: int, word: str, missing: str, others: Sequence[tuple[int, str]]
) -> list[str]:
    """A note for each reason. What ``levels=`` leaves out is not missing."""
    rest = gone - sum(count for count, _ in others)
    return [
        f"Excluded from the {what}: {many(count, word)} with {why}."
        for count, why in [(rest, missing), *others]
        if count > 0
    ]
