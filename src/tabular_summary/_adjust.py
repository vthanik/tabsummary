"""What stands behind ``strata=``, ``adjust=`` and ``ts.mmrm()``.

A comparison inside strata, or with a model, needs one line for each thing that is
compared: a row of the data, or a subject. `Units` finds them, with their strata and
their covariates. The models are those of ``ts.stat``.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from numpy.typing import NDArray

from ._ask import Ask
from ._data import Data, Floats, text_of
from ._errors import InputError, one_of, warn
from ._groups import Group, levels_of, many

if TYPE_CHECKING:
    from .stat._fit import Fit

Index = NDArray[np.intp]
GROUP = "group"


@dataclass(frozen=True)
class Mmrm:
    """How a model over all visits is made. `ts.mmrm` makes it."""

    covariance: str = "unstructured"
    df: str = "kenward-roger"


def mmrm(
    covariance: Literal[
        "unstructured",
        "heterogeneous toeplitz",
        "toeplitz",
        "heterogeneous ar(1)",
        "ar(1)",
        "heterogeneous compound symmetry",
        "compound symmetry",
    ] = "unstructured",
    df: Literal["kenward-roger", "satterthwaite", "between-within"] = "kenward-roger",
) -> Mmrm:
    """Set options of a mixed model for repeated measures (MMRM).

    Use it for the ``method`` of ``.compare()`` after `ts.over_time`, for example
    ``.compare("Placebo", adjust=["BASE*AVISIT"], method=ts.mmrm())``, or for the
    ``kind`` of `ts.model`. The model contains the group, the visit and their
    interaction, and the columns in ``adjust`` and ``strata``.

    Args:
        covariance: Covariance structure of the visits of a subject.
            ``"unstructured"`` makes no assumption, the others need fewer parameters.
            It is never replaced by another one, even if the model does not converge.
        df: Method for the degrees of freedom.

    Returns:
        The options, for ``method`` or ``kind``.

    Raises:
        InputError: ``covariance`` or ``df`` is not one of these names.

    Examples:
        >>> import tabular_summary as ts
        >>> ts.mmrm(covariance="toeplitz").df
        'kenward-roger'
    """
    from .stat.mmrm import COVARIANCES, METHODS

    one_of(covariance, COVARIANCES, "covariance")
    one_of(df, METHODS, "df")
    return Mmrm(covariance, df)


@dataclass(frozen=True)
class Way:
    """How a comparison is made, beside the two groups."""

    strata: tuple[str, ...] = ()
    adjust: tuple[str, ...] = ()
    model: Mmrm | None = None
    everybody: bool = True
    """Are all groups in the model, or only the two that are compared?"""
    weights: str = "equal"
    confidence: float = 0.95
    classes: tuple[str, ...] = ()
    """Columns of numbers that are categories in the model."""
    ties: str = "efron"
    """Of a Cox model."""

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


def columns_of(term: str) -> list[str]:
    """The columns of ``"BASE*AVISIT"``."""
    return [x.strip() for x in re.split(r"[*:]", term)]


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
    """For subjects: rows of the data where their other columns are looked up."""

    def only(self, keep: NDArray[np.bool_]) -> Units:
        return replace(
            self, group=self.group[keep], subject=self.subject[keep], y=self.y[keep],
            rows=None if self.rows is None else self.rows[keep],
        )  # fmt: skip

    def column(self, name: str, word: str, category: bool = False) -> list[Any]:
        """The values of a column, one for each unit. Numbers, or names of levels."""
        data, subjects = self.ask.data, self.ask.people.table
        if self.rows is not None and name in data.names:
            return [_values(data, name, self.ask, category)[i] for i in self.rows]
        if name in subjects.names:
            table, owner, rows = subjects, self.ask.people.subject, None
        elif name in data.names:
            table, owner, rows = data, self.ask.rows.subject, self.known
        else:
            table = data if len(data.names) >= len(subjects.names) else subjects
            table.need(name, word)
        return self._of_subjects(table, owner, rows, name, word, category)

    def _of_subjects(
        self, table: Data, owner: Index, rows: Index | None, name: str, word: str,
        category: bool,
    ) -> list[Any]:  # fmt: skip
        values = _values(table, name, self.ask, category)
        found: dict[int, Any] = {}
        for i in range(table.count) if rows is None else rows:
            who, value = int(owner[i]), values[i]
            if value is None or who < 0:
                continue
            if found.setdefault(who, value) != value:
                raise InputError(
                    f"{word}: {table.label(name)} changes within a subject, from "
                    f"{text_of(found[who])} to {text_of(value)}. It needs one value "
                    "for each subject."
                )
        return [found.get(int(s)) for s in self.subject]

    def strata(self, names: Sequence[str]) -> tuple[Units, Index, int]:
        """Units that have a stratum, the stratum of each, and the number of strata."""
        if not names:
            return self, np.zeros(len(self.y), np.intp), 1
        columns = [self.column(n, "strata=", category=True) for n in names]
        keys = [*zip(*columns, strict=True)]
        keep = np.array([None not in k for k in keys], bool)
        place: dict[Any, int] = {}
        for k in sorted({k for k in keys if None not in k}, key=str):
            place[k] = len(place)
        codes = np.array([place[k] for k in keys if None not in k], np.intp)
        return self.only(keep), codes, len(place)

    def counts(self, stratum: Index, many_strata: int, levels: int) -> Floats:
        """How many: for each stratum, group and level."""
        out = np.zeros((many_strata, len(self.groups), levels))
        np.add.at(out, (stratum, self.group, self.y.astype(int)), 1)
        return out


def _values(data: Data, name: str, ask: Ask, category: bool) -> list[Any]:
    """The column as a model needs it: numbers, or names of levels."""

    def make() -> list[Any]:
        if name not in ask.levels:
            if data.is_number(name) and not category:
                return [None if v != v else float(v) for v in data.floats(name)]
            return [None if v is None else text_of(v) for v in data.values(name)]
        out: list[Any] = [None] * data.count
        for one in levels_of(data, name, ask.levels):
            for i in np.flatnonzero(one.mask):
                out[i] = one.label
        return out

    found: list[Any] = ask.once(("covariate", id(data), name, category), make)
    return found


def units_of(ask: Ask, source: Any, groups: Sequence[Group]) -> Units:
    """The units behind a row of the table."""
    if source.units is not None:
        found: Units = source.units(groups)
        return found
    parts = [_units(ask, source, g) for g in groups]
    sizes = [len(p[0]) for p in parts]
    joined = [np.concatenate([p[k] for p in parts]) for k in range(3)]
    subject, y, rows = joined
    by_row = source.kind in ("numbers", "survival")
    return Units(
        ask,
        tuple(groups),
        np.repeat(np.arange(len(groups)), sizes),
        subject.astype(np.intp),
        y.astype(float),
        rows.astype(np.intp) if by_row else None,
        None if by_row else rows.astype(np.intp),
    )


def _units(ask: Ask, source: Any, g: Group) -> tuple[Any, Any, Any]:
    """Subjects, values and rows of one group."""
    rows = np.flatnonzero(source.rows(g))
    subject = ask.rows.subject
    if source.kind == "numbers":
        return subject[rows], ask.data.floats(source.column)[rows], rows
    if source.kind == "survival":
        return subject[rows], source.hit[rows].astype(float), rows
    if source.kind == "table":
        return *_levels_of(source, subject, rows), rows
    n, whole = source.of(g)
    who = np.unique(subject[rows])
    if len(who) != whole:
        who = _everybody(ask, source, g, int(whole))
    hit = np.unique(subject[rows[source.hit[rows]]])
    yes = np.isin(who, hit)
    if len(who) != whole or yes.sum() != n:
        raise InputError(
            "strata= and adjust= need one line for each subject, and here 100% is "
            'something else. Write percent_of="group" in the question.'
        )
    return who, yes, rows


def _everybody(ask: Ask, source: Any, g: Group, whole: int) -> Index:
    """The subjects of a group, also those without a row."""
    for block in ask.blocks():
        if source.within.startswith(block.text):
            for one in block.people.groups:
                if one.key == g.key and int(one.members.sum()) == whole:
                    return np.flatnonzero(one.members)
    return np.zeros(0, np.intp)


def _levels_of(source: Any, subject: Index, rows: Index) -> tuple[Any, Any]:
    level: dict[int, int] = {}
    for k, mask in enumerate(source.levels):
        for i in rows[mask[rows]]:
            if level.setdefault(int(subject[i]), k) != k:
                raise InputError(
                    f"strata=: a subject has two values of {source.column}. A test "
                    "needs one for each subject."
                )
    who = np.array(sorted(level), np.intp)
    return who, np.array([level[int(w)] for w in who], float)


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
    if way.model is not None:
        key = ("mmrm", *key[1:4], id(source.visits), *key[5:])
    out: Fit = ask.once(key, lambda: _fit(ask, source, groups, ref, way, logs))
    return out


def _fit(
    ask: Ask, source: Any, groups: Sequence[Group], ref: Group, way: Way, logs: bool
) -> Fit:
    if way.model is not None:
        return _over_visits(ask, source, groups, ref, way)
    units = units_of(ask, source, groups)
    data, reference = _columns(units, way, ref)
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
        return linear(y, data, terms, weights=way.weights, **more)
    if source.kind == "share":
        from .stat.logistic import logistic

        return logistic(units.y, data, terms, weights=way.weights, **more)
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
    more["ties"] = way.ties
    return cox(time, units.y, data, terms, strata=strata[0] if strata else None, **more)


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
    own = [a for a in way.adjust if a != by]
    return [*([] if any(by in columns_of(a) for a in own) else [by]), *way.strata, *own]


def _columns(
    units: Units, way: Way, ref: Group, time: str | None = None
) -> tuple[dict[str, list[Any]], dict[str, Any]]:
    """The columns of the model, and what each category is compared with."""
    by = units.ask.people.by[0]
    out: dict[str, list[Any]] = {by: [units.groups[i].key for i in units.group]}
    for name in way.strata:
        out[name] = units.column(name, "strata=", category=True)
    for term in way.adjust:
        for name in columns_of(term):
            if name not in out and name != time:
                out[name] = units.column(name, "adjust=", name in way.classes)
    return out, {by: ref.key}


def _over_visits(
    ask: Ask, source: Any, groups: Sequence[Group], ref: Group, way: Way
) -> Fit:
    """One model for all visits, as PROC MIXED with REPEATED."""
    from .stat.mmrm import mmrm as fit_mmrm

    visits, by = source.visits, ask.people.by[0]
    assert way.model is not None
    if source.kind != "numbers" or visits is None:
        raise InputError(
            "ts.mmrm() needs numbers at several visits. Start with ts.over_time()."
        )
    values = ask.data.floats(source.column)
    rows, group, visit = [], [], []
    for level in visits.levels:
        here = level.mask & visits.rows & ~np.isnan(values)
        found = values[here]
        if len(found) == 0 or (found == found[0]).all():
            continue  # the change at baseline is always 0
        for i, g in enumerate(groups):
            mine = np.flatnonzero(here & ask.rows.groups[_place(ask, g)])
            rows.append(mine)
            group.append(np.full(len(mine), i))
            visit += [level.label] * len(mine)
    if not rows:
        raise InputError(f"ts.mmrm(): {source.column} has no values that differ.")
    at = np.concatenate(rows).astype(np.intp)
    units = Units(
        ask, tuple(groups), np.concatenate(group).astype(np.intp),
        ask.rows.subject[at], values[at], at,
    )  # fmt: skip
    _warn_of_copies(units, visit, visits.time)
    data, reference = _columns(units, way, ref, visits.time)
    data[visits.time] = visit
    used = [v.label for v in visits.levels if v.label in set(visit)]
    if len(used) < 2:
        raise InputError(
            "ts.mmrm() needs at least two visits after the start. For one visit write "
            'adjust=["baseline"] without it.'
        )
    terms = [f"{by}*{visits.time}", *way.strata]
    terms += [a for a in way.adjust if a not in (by, visits.time)]
    return fit_mmrm(
        units.y, data, terms, id=units.subject, time=visits.time,
        covariance=way.model.covariance, df=way.model.df, reference=reference,
        levels={by: _present(units), visits.time: used}, means=by,
        weights=way.weights, confidence=way.confidence,
    )  # fmt: skip


def _warn_of_copies(units: Units, visit: Sequence[str], time: str) -> None:
    """A visit such as "Last value" repeats another one, so the values count twice."""
    values: dict[tuple[int, float], set[str]] = {}
    of_visit: dict[str, list[tuple[int, float]]] = {}
    for key, at in zip(
        zip(units.subject.tolist(), units.y.tolist(), strict=True), visit, strict=True
    ):
        values.setdefault(key, set()).add(at)
        of_visit.setdefault(at, []).append(key)
    copies = [
        (len(keys), at)
        for at, keys in of_visit.items()
        if len(keys) >= 10 and all(len(values[key]) > 1 for key in keys)
    ]
    if copies:
        at = max(copies)[1]
        warn(
            f"ts.mmrm(): every value at {at!r} is also the value of the same subject "
            "at another visit, so the model counts it twice. Leave these rows out, "
            f"where={{{time!r}: {'!=' + at!r}}}."
        )


def _place(ask: Ask, g: Group) -> int:
    return next(i for i, one in enumerate(ask.groups) if one.key == g.key)


def without_stratum(
    ask: Ask, source: Any, groups: Sequence[Group], names: Sequence[str]
) -> str:
    """The note about what is in no stratum, and so in no comparison."""
    units = units_of(ask, source, groups)
    kept = units.strata(names)[0]
    word = "subject" if units.rows is None else "row"
    every, there = (
        np.unique(u.subject if u.rows is None else u.rows) for u in (units, kept)
    )
    gone = len(every) - len(there)
    return (
        f"Excluded from the comparison: {many(gone, word)} with a missing stratum."
        * (gone > 0)
    )


def left_out(found: Fit) -> str:
    """The note about rows that the model could not use."""
    gone = found.fit.rows_read - found.fit.rows_used
    return (
        f"Excluded from the model: {many(gone, 'row')} with missing values."
        if gone
        else ""
    )
