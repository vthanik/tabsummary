"""``pages=``: the same figure for each value of a column, each on a page of its own."""

from __future__ import annotations

import re
import warnings
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import product
from typing import TYPE_CHECKING, Any

import numpy as np

from .._data import Data, Mask, is_frame, text_of
from .._errors import InputError, nearest, warn
from .._groups import Level, many, unnamed
from ._spec import Axis, Panel, Spec, no_values

if TYPE_CHECKING:
    from .._subject_data import SubjectData
    from ._comparison import Comparison
    from .figure import Figure

MISSING = "Missing"
"""The last page: those without a value."""


@dataclass(frozen=True)
class _Value:
    """One value of a column of ``pages=``."""

    label: str
    values: list[Any]
    """The values of the data. ``[None]``: the empty cells."""
    rows: Mask
    listed: bool = False
    """Did the user name it in ``levels=``? Then it has a page also without subjects."""
    whole: bool = False
    """All subjects, as ``total=`` asks for."""


def paged(
    name: str, function: Callable[..., Figure], said: Mapping[str, Any]
) -> Figure:
    """The figure for each page."""
    asked = _Pages(name, function, said)
    chosen = asked.combinations()
    if not chosen:
        raise InputError(
            "pages=: no rows are left. Look at where= and at the values of "
            f"{' and '.join(asked.names)} in your data."
        )
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        plots = [asked.figure(pairs) for pairs in chosen]
    for text in dict.fromkeys(str(one.message) for one in seen):
        warn(text)
    return _joined(plots, [asked.values_of(pairs) for pairs in chosen], asked)


class _Pages:
    """What a call with ``pages=`` says, and the data for each page."""

    def __init__(
        self, name: str, function: Callable[..., Figure], said: Mapping[str, Any]
    ) -> None:  # fmt: skip
        from .._subject_data import SubjectData

        self.figure_name, self.function = name, function
        self.said = {k: v for k, v in said.items() if k != "pages"}
        self.names = _columns(said["pages"])
        data, out_of = self.said.get("data"), self.said.get("out_of")
        self.study: SubjectData | None = (
            out_of if isinstance(out_of, SubjectData) else None
        )
        self.records = self._records(data)
        self.subjects = self._subjects(out_of)
        options = self.study._options if self.study else {}
        self.levels = {**(options.get("levels") or {}), **(said.get("levels") or {})}
        self.id = str(self.said.get("id") or options.get("id") or "")
        self.own_by = _listed(self.said.get("by"))
        self.by = self.own_by or _listed(options.get("by"))
        self._check()
        self.on_pages = [n for n in self.names if n in self.by or not self.by]
        """The columns of the groups, if these are on the pages."""
        every = self.said.get("total") if self.on_pages else None
        self.total = "Total" if every is True else every or ""
        if self.on_pages:  # all subjects have pages, and are no group on each of them
            self.said.pop("total", None)
        self.options = {name: self._values(name) for name in self.names}

    def _records(self, data: Any) -> Data | None:
        if (
            data is not None
            and not is_frame(data)
            and not isinstance(data, str | Mapping | Sequence)
        ):
            raise InputError(
                f"{self.figure_name}(): pages= needs your data. Here the numbers are "
                "calculated already: make one table for each page, with where=."
            )
        if not is_frame(data):
            return None
        return Data(data, self.said.get("labels")).chosen(self.said.get("where"))

    def _subjects(self, out_of: Any) -> Data | None:
        """The table of the subjects, if it is another one."""
        if self.study is None:
            return None if out_of is None else Data(out_of, self.said.get("labels"))
        table = self.study._people.table
        return table if self.records else table.chosen(self.said.get("where"))

    def _check(self) -> None:
        for name in self.names:
            for word, own in (("by", self.own_by), ("panels", self.said.get("panels"))):
                if name in _listed(own):
                    raise InputError(
                        f"pages=: {name} is also in {word}=. Leave it out of one of "
                        "the two."
                    )
            self._table(name)

    def _table(self, name: str) -> Data:
        """The table with this column. The one of the subjects goes first."""
        tables = [t for t in (self.subjects, self.records) if t is not None]
        if not tables:
            raise InputError(f"{self.figure_name}(): give your data first.")
        for table in tables:
            if name in table.names:
                return table
        known = [*dict.fromkeys(n for t in tables for n in t.names)]
        raise InputError(
            f"pages=: there is no column {name!r}. "
            + nearest(name, known, "The columns are")
        )

    def of_subjects(self, name: str) -> bool:
        return self.subjects is not None and name in self.subjects.names

    # ---- the values of a column

    def _values(self, name: str) -> list[_Value]:
        table = self._table(name)
        levels = self._in_order(table, name)
        codes, values = table.codes(name, "pages=")
        listed = name in self.levels
        out = [
            _Value(one.label, _meant(one, values), one.mask, listed) for one in levels
        ]
        if lost := int(unnamed(table, name, levels).sum()):
            warn(
                f"pages=: {many(lost, 'row')} with a value of {name} that levels= "
                "leaves out, on no page."
            )
        if (codes < 0).any():
            if self.study and name in self.by:
                who = many(int((codes < 0).sum()), "subject")
                raise InputError(
                    f"pages=: {name} is empty for {who}, who belong to no group. "
                    f'Leave them out: where={{"{name}": "!="}}.'
                )
            out.append(_Value(MISSING, [None], codes < 0))
        if self.total and name == next(iter(self.on_pages), None):
            whole = np.logical_or.reduce([one.rows for one in out])
            every = [v for one in out for v in one.values]
            out.append(_Value(self.total, every, whole, whole=True))
        return out

    def _in_order(self, table: Data, name: str) -> list[Level]:
        from ._read import in_order

        return in_order(table, name, self.levels)

    # ---- which pages there are

    def combinations(self) -> list[tuple[_Value, ...]]:
        """The first column changes slowest."""
        return [c for c in product(*self.options.values()) if self._exists(c)]

    def _exists(self, pairs: Sequence[_Value]) -> bool:
        """Has anybody these values? One that ``levels=`` names may be empty."""
        return all(one.listed or one.whole for one in pairs) or self._rows(pairs) > 0

    def _rows(self, pairs: Sequence[_Value]) -> int:
        """The number of rows behind a page: subjects, or records."""
        here, own = self._subject_rows(pairs), self._record_rows(pairs)
        if own is None:
            return int(here.sum()) if here is not None else 0
        if self.subjects is None or here is None or self.records is None:
            return int(own.sum())
        ids = _texts(self.subjects, self.id, here)
        inside = [v in ids for v in _each_text(self.records, self.id)]
        return int((own & np.array(inside, bool)).sum())

    def _subject_rows(self, pairs: Sequence[_Value]) -> Mask | None:
        """Of the table of the subjects. None: no page column is in it."""
        own = [one.rows for name, one in zip(self.names, pairs, strict=True)
               if self.of_subjects(name)]  # fmt: skip
        return np.logical_and.reduce(own) if own else None

    def _record_rows(self, pairs: Sequence[_Value]) -> Mask | None:
        own = [one.rows for name, one in zip(self.names, pairs, strict=True)
               if not self.of_subjects(name)]  # fmt: skip
        return np.logical_and.reduce(own) if own else None

    # ---- the figure of a page

    def values_of(self, pairs: Sequence[_Value]) -> dict[str, str]:
        return {n: one.label for n, one in zip(self.names, pairs, strict=True)}

    def label(self, name: str) -> str:
        known = self.said.get("labels") or {}
        return str(known.get(name, self._table(name).label(name)))

    def figure(self, pairs: Sequence[_Value]) -> Figure:
        """The figure with the data of this page only."""
        from .figure import Figure

        if self._rows(pairs) == 0:
            return Figure._of(_empty(self.figure_name))
        words = dict(self.said)
        chosen = dict(zip(self.names, pairs, strict=True))
        if own := {n: v.values for n, v in chosen.items() if not self.of_subjects(n)}:
            words["where"] = {**(words.get("where") or {}), **own}
        levels = {**(words.get("levels") or {}), **self._same_groups()}
        people = {n: v for n, v in chosen.items() if self.of_subjects(n)}
        if people:
            self._only(words, people, self._subject_rows(pairs))
        for name, one in people.items():
            if one.whole and self.study:
                levels[name] = {one.label: one.values}
        if levels:
            words["levels"] = levels
        return self.function(**words)

    def _only(
        self, words: dict[str, Any], chosen: Mapping[str, _Value], rows: Mask | None
    ) -> None:
        """Only these subjects, and only the records of these subjects."""
        if self.study:
            where = {n: v.values for n, v in chosen.items()}
            part = self.study._part(where)
            part._known.pop(self.id, None)  # levels= of the ids would choose subjects
            words["out_of"] = part
            return
        assert self.subjects is not None and rows is not None
        words["out_of"] = self.subjects.keep(rows)
        if (data := words.get("data")) is not None and self.id:
            table = Data(data)
            here = _texts(self.subjects, self.id, rows)
            other = {*_each_text(self.subjects, self.id)} - here
            mask = [v not in other for v in _each_text(table, self.id)]
            words["data"] = table.keep(np.array(mask, bool))

    def _same_groups(self) -> dict[str, Any]:
        """All groups and colors on every page, also those that nobody has there."""
        out = {}
        names = [*self.own_by, *(self.said.get(w) for w in ("color", "stack"))]
        for name in names:
            if not isinstance(name, str) or name in self.levels:
                continue
            for table in (self.subjects, self.records):
                if table is not None and name in table.names:
                    values = table.codes(name)[1]
                    out[name] = {
                        one.label: _meant(one, values)
                        for one in self._in_order(table, name)
                    }
                    break
        return out


def _columns(said: Any) -> list[str]:
    names = [said] if isinstance(said, str) else said
    if not isinstance(names, list | tuple) or not names or not all(
        isinstance(one, str) for one in names
    ):  # fmt: skip
        raise InputError(
            f'pages=: write a column, or a list of columns: pages=["arm", "sex"], '
            f"not {said!r}."
        )
    if len({*names}) < len(names):
        twice = next(n for n in names if [*names].count(n) > 1)
        raise InputError(f"pages=: {twice} is listed twice.")
    return [*names]


def _listed(said: Any) -> list[str]:
    return [said] if isinstance(said, str) else [*(said or ())]


def _meant(level: Level, values: Sequence[Any]) -> list[Any]:
    """The values of the data behind a level."""
    return [v for v, hit in zip(values, level.hits, strict=False) if hit]


def _each_text(table: Data, id: str) -> list[str]:
    codes, values = table.codes(id)
    known = [*map(text_of, values), ""]
    return [known[i] for i in codes]


def _texts(table: Data, id: str, rows: Mask) -> set[str]:
    return {v for v, here in zip(_each_text(table, id), rows, strict=True) if here}


# ---- all pages as one figure


def _joined(
    plots: Sequence[Figure], values: Sequence[Mapping[str, str]], asked: _Pages
) -> Figure:
    """One figure with a picture for each page. A step changes all of them."""
    from .figure import Figure

    labels = {name: asked.label(name) for name in asked.names}
    pictures = [
        (page, one) for plot, page in zip(plots, values, strict=True)
        for one in (replace(plot._spec, others=()), *plot._spec.others)
    ]  # fmt: skip
    taken = {k for _, s in pictures for row in (*s.numbers[:1], *s.statistics[:1])
             for k in row}  # fmt: skip
    first = next((s for _, s in pictures if s.parts), pictures[0][1])
    specs = []
    for page, one in pictures:
        columns = {f"page_{k}" if k in taken else k: v for k, v in page.items()}
        if not one.parts:  # a page without subjects takes every step too
            one = replace(one, parts=first.parts, groups=first.groups)
        specs.append(replace(
            one, page={k: (labels[k], v) for k, v in page.items()},
            file={**one.file, **page}, alt=f"{_label(labels, page)}. {one.alt}",
            numbers=[{**columns, **row} for row in one.numbers],
            statistics=[{**columns, **row} for row in one.statistics],
        ))  # fmt: skip
    out = Figure._of(replace(specs[0], others=tuple(specs[1:])))
    can = next((p._comparable for p in plots if p._comparable), None)
    if can is None:
        return out

    def draw(how: Comparison | None) -> Figure:
        again = [p._comparable.draw(how) if p._comparable else p for p in plots]
        return _joined(again, values, asked)

    def at_level(level: float) -> Figure:
        again = [p._comparable.at_level(level) if p._comparable
                 and p._comparable.at_level else p for p in plots]  # fmt: skip
        return _joined(again, values, asked)

    beside = [n for n in asked.names if n in asked.by]
    no = f"{beside[0]} is on the pages, so its groups do not stand side by side. " \
         "Leave it out of pages=." if beside else can.no  # fmt: skip
    can = replace(can, at_level=at_level if can.at_level else None)
    return out._with(_comparable=replace(can, draw=draw, no=no))


def _label(labels: Mapping[str, str], page: Mapping[str, str]) -> str:
    return ", ".join(f"{labels[k]}: {v}" if labels[k] else v for k, v in page.items())


def _empty(name: str) -> Spec:
    """A page that ``levels=`` asks for, and nobody belongs to it."""
    none = Axis(kind="none", low=0.0, high=1.0)
    return Spec(
        name, {}, (Panel("", (no_values(none, none),), none, none),), alt="No values",
    )  # fmt: skip


# ---- the words {SEX} in a title

_WORD = re.compile(r"\{([^{}]*)\}")


def title_lines(lines: Sequence[str], spec: Spec) -> list[str]:
    """The title with the value of this page in place of ``{SEX}``."""
    known = spec.file

    def one(found: re.Match[str]) -> str:
        if found[1] not in known:
            raise InputError(
                f"title(): {found[0]} is not known. "
                + nearest(found[1], [*known], "Write")
            )
        return known[found[1]]

    if not known:
        return [*filter(None, lines)]
    return [_WORD.sub(one, line) for line in lines if line]


def heading(lines: Sequence[str], spec: Spec) -> str:
    """The line above all panels: ``Treatment: Placebo, Sex: F``, and the subject.

    A value that stands in the title is not said again.
    """
    said = {w for line in lines for w in _WORD.findall(line)}
    own = [
        f"{label}: {value}" if label else value
        for name, (label, value) in spec.page.items() if name not in said
    ]  # fmt: skip
    return ", ".join([*own, *filter(None, [spec.heading])])
