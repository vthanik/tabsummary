"""``pages=``: the same figure for each value of a variable, on a page of its own."""

from __future__ import annotations

import re
import traceback
import warnings
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import partial
from itertools import product
from typing import TYPE_CHECKING, Any

import numpy as np

from .._data import Data, Found, Mask, is_frame, text_of
from .._errors import InputError, bare, nearest, warn
from .._groups import Level, many, unnamed
from ._own import Source
from ._spec import Axis, Panel, Spec, no_values

if TYPE_CHECKING:
    from .._subject_data import SubjectData
    from ._comparison import Comparison
    from .figure import Figure

OF_ROWS = ("bars", "butterfly", "dots", "forest", "heatmap", "swimmer")
"""Their ``per_page=`` is a number of rows."""
MISSING = "Missing"
"""The last page: those without a value."""


@dataclass(frozen=True)
class _Value:
    """One value of a variable of ``pages=``."""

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
    calls = [partial(asked.figure, pairs) for pairs in chosen]
    try:
        plots = each_once(calls)
    except InputError as error:
        pages = [asked.values_of(pairs) for pairs in chosen]
        raise InputError(f"{error}{_on_which(calls, pages)}") from None
    return _joined(plots, [asked.values_of(pairs) for pairs in chosen], asked)


def _on_which(
    calls: Sequence[Callable[[], Figure]], pages: Sequence[Mapping[str, str]]
) -> str:
    """``" This is the page SEX = F."``, unless every page has the same fault.

    The kind of a fault is the line of our program that found it. Its text can name a
    subject, who is another one on each page.
    """
    faults: list[Any] = []
    for call in calls:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            try:
                call()
                faults.append("")
            except InputError as error:
                found = traceback.extract_tb(error.__traceback__)[-1]
                faults.append((found.filename, found.lineno))
        if len({*faults}) > 1:
            break
    else:
        return ""
    page = pages[next(i for i, fault in enumerate(faults) if fault)]
    return f" This is the page {', '.join(f'{k} = {v}' for k, v in page.items())}."


def each_once(calls: Sequence[Callable[[], Figure]]) -> list[Figure]:
    """The figures of these calls. What several of them warn about is said once."""
    with warnings.catch_warnings(record=True) as seen:
        warnings.simplefilter("always")
        plots = [call() for call in calls]
    for text in dict.fromkeys(str(one.message) for one in seen):
        warn(text)
    return plots


def in_parts(plot: Figure, size: Any, split: bool) -> Figure:
    """``per_page=6``: so many plots in one picture."""
    if not isinstance(size, int) or isinstance(size, bool) or size < 1:
        raise InputError(f"per_page=: write a number of plots, 6, not {size!r}.")
    if not split and len(plot._spec.panels) < 2:
        raise InputError(
            "per_page=: this figure has one plot. Name a variable with a plot for each "
            "value, panels=."
        )
    spec = plot._spec.each(lambda s: replace(s, per_page=size))
    out = plot._with(_spec=spec)
    return as_one_comparison(out, [plot], lambda new: in_parts(new[0], size, split))


def as_one_comparison(
    out: Figure, plots: Sequence[Figure], join: Callable[[list[Figure]], Figure],
    no: str = "",
) -> Figure:  # fmt: skip
    """``.add_comparison()`` compares in each of the plots that ``out`` joins."""
    can = next((p._comparable for p in plots if p._comparable), None)
    if can is None:
        return out

    def draw(how: Comparison | None) -> Figure:
        return join([p._comparable.draw(how) if p._comparable else p for p in plots])

    def at_level(level: float) -> Figure:
        return join([p._comparable.at_level(level) if p._comparable
                     and p._comparable.at_level else p for p in plots])  # fmt: skip

    can = replace(can, draw=draw, at_level=at_level if can.at_level else None)
    return out._with(_comparable=replace(can, no=no or can.no))


class _Pages:
    """What a call with ``pages=`` says, and the data for each page."""

    def __init__(
        self, name: str, function: Callable[..., Figure], said: Mapping[str, Any]
    ) -> None:  # fmt: skip
        from .._subject_data import SubjectData

        self.figure_name, self.function = name, function
        self.said = {k: v for k, v in said.items() if k != "pages"}
        self.names = _columns(said["pages"])
        data, subject_data = self.said.get("data"), self.said.get("subject_data")
        self.study: SubjectData | None = (
            subject_data if isinstance(subject_data, SubjectData) else None
        )
        self.records = self._records(data)
        self.subjects = self._subjects(subject_data)
        options = self.study._options if self.study else {}
        self.levels = {**(options.get("levels") or {}), **(said.get("levels") or {})}
        self.id = str(self.said.get("id") or options.get("id") or "")
        self.own_by = _listed(self.said.get("by"))
        self.by = self.own_by or _listed(options.get("by"))
        self._check()
        self.on_pages = [n for n in self.names if n in self.by or not self.by]
        """The variables of the groups, if these are on the pages."""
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

    def _subjects(self, subject_data: Any) -> Data | None:
        """The table of the subjects, if it is another one."""
        if self.study is None:
            return (
                None
                if subject_data is None
                else Data(subject_data, self.said.get("labels"))
            )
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
        """The table with this variable. The one of the subjects goes first."""
        tables = [t for t in (self.subjects, self.records) if t is not None]
        if not tables:
            raise InputError(f"{self.figure_name}(): give your data first.")
        for table in tables:
            if name in table.names:
                return table
        known = [*dict.fromkeys(n for t in tables for n in t.names)]
        raise InputError(
            f"pages=: there is no variable {name!r}. "
            + nearest(name, known, "The variables are")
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
            out.append(_Value(MISSING, Found([None]), codes < 0))
        if self.total and name == next(iter(self.on_pages), None):
            whole = np.logical_or.reduce([one.rows for one in out])
            every = Found(v for one in out for v in one.values)
            out.append(_Value(self.total, every, whole, whole=True))
        return out

    def _in_order(self, table: Data, name: str) -> list[Level]:
        from ._read import in_order

        return in_order(table, name, self.levels)

    # ---- which pages there are

    def combinations(self) -> list[tuple[_Value, ...]]:
        """The first variable changes slowest."""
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
        """Of the table of the subjects. None: no page variable is in it."""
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

    def with_braces(self) -> frozenset[str]:
        """The texts of the data like ``"{sex}"``, which name no page."""
        named = [*self.by]
        for one in self.said.values():
            if isinstance(one, str | list | tuple | Mapping):
                named += _listed(one)
        return frozenset(
            text_of(value) for table in (self.subjects, self.records) if table
            for name in {n for n in named if isinstance(n, str)} & {*table.names}
            for value in table.codes(name)[1]
            if isinstance(value, str) and _WORD.search(value)
        )  # fmt: skip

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
            words["subject_data"] = part
            return
        assert self.subjects is not None and rows is not None
        words["subject_data"] = self.subjects.keep(rows)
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
            f'pages=: write a variable, or a list of variables: pages=["arm", "sex"], '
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
    return Found(v for v, hit in zip(values, level.hits, strict=False) if hit)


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
    specs, braces = [], asked.with_braces()
    for page, one in pictures:
        columns = {f"page_{k}" if k in taken else k: v for k, v in page.items()}
        if not one.parts:  # a page without subjects takes every step too
            one = replace(one, parts=first.parts, groups=first.groups)
        specs.append(replace(
            one, page={k: (labels[k], v) for k, v in page.items()},
            file={**one.file, **page}, as_they_are=braces,
            alt=f"{_label(labels, page)}. {one.alt}",
            numbers=[{**columns, **row} for row in one.numbers],
            statistics=[{**columns, **row} for row in one.statistics],
        ))  # fmt: skip
    # Panels with other units have axes of their own, on every page.
    says = next((plot._says for plot in plots if plot._says), ())
    out = Figure._of(replace(specs[0], others=tuple(specs[1:])))._with(_says=says)
    if len(specs) == len(plots):  # and not a picture for each subject
        rows = Source(specs[0].data, None, None, None, pages=tuple(
            _own_groups(p._own or Source(p._spec.data, None, None, None), page)
            for p, page in zip(plots, values, strict=True)
        ))  # fmt: skip
        out = out._with(_own=rows)
    beside = [n for n in asked.names if n in asked.by]
    no = f"{beside[0]} is on the pages, so its groups do not stand side by side. " \
         "Leave it out of pages=." if beside else ""  # fmt: skip
    return as_one_comparison(out, plots, lambda new: _joined(new, values, asked), no)


def _own_groups(rows: Source, page: Mapping[str, str]) -> Source:
    """All subjects of a page are in its group, also on the page of them all."""
    whose = rows.data.whose if rows.data is not None else None
    if whose is None or not whose[0].people.by:
        return rows
    people = whose[0].people
    return replace(rows, named={
        name: {one.label: _meant(one, people.table.codes(name)[1]) for one in levels}
        for name, levels in zip(people.by, people.by_levels, strict=False)
        if name in page
    })  # fmt: skip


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
        return [line for line in lines if line.strip()]
    return [type(x)(_WORD.sub(one, x)) for x in lines if x.strip()]  # also Markdown


def filled(text: str, spec: Spec) -> str:
    """Any other text with the value of this page. Other braces stay as they are.

    A word that is nearly a variable of the pages is a slip, and stops as in the title.
    """
    if text in spec.as_they_are:
        return text

    def one(found: re.Match[str]) -> str:
        if found[1] in spec.file:
            return spec.file[found[1]]
        if near := [name for name in spec.file if _nearly(found[1], name)]:
            raise InputError(
                f"{found[0]} in {str(text)!r} is not known. Did you mean {near[0]!r}?"
            )
        return found[0]

    return type(text)(_WORD.sub(one, text))  # Markdown stays Markdown


def _nearly(word: str, name: str) -> bool:
    """In other letters, or one letter more, less or different."""
    a, b = bare(word), bare(name)
    if a == b or len(name) < 3:
        return a == b
    while a[:1] == b[:1]:
        a, b = a[1:], b[1:]
    return a[1:] == b[1:] or a[1:] == b or a == b[1:]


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
