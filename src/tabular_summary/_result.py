"""The answer to a question: numbers, table, notes, and the way to a file."""

from __future__ import annotations

import re
import textwrap
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import product
from typing import Any, Self

import narwhals.stable.v2 as nw

from . import _texts
from ._ask import Ask
from ._board import NUMBER_COLUMNS, Board, Row
from ._data import Data, plain, same_value, text_of
from ._errors import InputError, nearest, warn
from ._leading import gaps, leading
from ._steps import Look, Steps

NBSP = "\u00a0"


@dataclass(frozen=True)
class After:
    """A step that adds something: ``.compare()``, ``.p_values()``."""

    name: str
    options: Mapping[str, Any]


class Result(Steps):
    """A table that you can look at, change, save and take numbers from."""

    def __init__(
        self,
        make: Callable[[Ask, Look], Board],
        ask: Ask,
        look: Look,
        after: tuple[After, ...] = (),
        own_from: int | None = None,
    ) -> None:
        self._make, self._ask, self._look, self._after = make, ask, look, after
        self._all_counts = ask.name in ("counts", "crosstab")
        self._own_from = len(look.steps) if own_from is None else own_from
        self._check_columns()
        self._board = self._build()
        _texts.apply(self._board, self._look, self._own_from)

    # ---- steps

    def _with_look(self, look: Look) -> Self:
        new = type(self)(self._make, self._ask, look, self._after, self._own_from)
        for text in look.did_nothing(len(self._look.steps)):
            warn(text)
        return new

    def _then(self, name: str, **options: Any) -> Self:
        after = (*self._after, After(name, options))
        return type(self)(self._make, self._ask, self._look, after, self._own_from)

    def _check_columns(self) -> None:
        """A dictionary of this table must name columns of its data, and their
        values. One of ``subject_data`` may be about another table."""
        for i, word, path in self._look.paths():
            if i < self._own_from:
                continue
            for at in range(0, len(path), 2):
                table = self._table_with(path[at], word)
                if at + 1 < len(path):
                    self._check_value(table, path[at], path[at + 1], word)
        for step in self._look.steps[self._own_from :]:
            if step.kind == "data" and isinstance(step.what, str):
                self._ask.data.need(step.what, ".precision(data=)")

    def _table_with(self, name: str, word: str) -> Data:
        """The table that has this column."""
        data, people = self._ask.data, self._ask.people.table
        for table in (data, people):
            if name in table.names:
                return table
        for column in data.names:
            if data.may_hold(column, name):
                raise InputError(
                    f"{word}: {name!r} is not a column of your data. It is a value of "
                    f"{column}: write {{{column!r}: {{{name!r}: ...}}}}."
                )
        data.need(name, word)
        raise AssertionError  # need() always stops here

    def _check_value(self, table: Data, name: str, value: str, word: str) -> None:
        named = self._ask.levels.get(name)
        known = [*table.codes(name)[1], *(table.categories(name) or ())]
        known += [*named] if isinstance(named, Mapping) else []
        if not any(same_value(plain(one), value) for one in known):
            texts = list(dict.fromkeys(map(text_of, known)))
            raise InputError(
                f"{word}: {name} never holds {value!r}. "
                + nearest(value, texts, "It holds")
            )

    def _build(self) -> Board:
        from . import _compare

        board = self._make(self._ask, self._look)
        blocks = [self._ask.data.label(name) for name in self._ask.within]
        board.heads = [*blocks, *board.heads]
        _compare.apply(self._ask, board, self._after)
        cells = (text for row in board.rows for text in row.cells.values())
        board.note_no_value(text for text in cells if text in board.unknown)
        return board

    def compare(
        self,
        to: str | None = None,
        measure: str | Sequence[str] | None = None,
        *,
        groups: Sequence[str] | None = None,
        place: str | None = None,
        strata: str | Sequence[str] | None = None,
        adjust: str | Sequence[str] | None = None,
        method: Any = None,
        confidence: float | None = None,
        **options: Any,
    ) -> Self:
        """Compare every group with one of them.

        Args:
            to: The group to compare with; the first one if you write nothing.
                ``"all pairs"``: every group with every other.
            measure: ``"difference (ci)"`` if you write nothing, or ``"risk ratio
                (ci)"``, ``"odds ratio (ci)"``, ``"mean ratio (ci)"``, or a list.
            groups: Compare only these: ``["High Dose"]``.
            place: ``"beside"`` or ``"below"``.
            strata: Columns, ``["SITEID"]``: compare inside each stratum and put the
                results together (Mantel-Haenszel, stratified log-rank and Cox).
            adjust: Columns for a model, ``["BASE"]``: adjusted means, or an odds
                ratio or hazard ratio with these columns held equal. A column of
                numbers counts as a number there. Sites 701, 702 need ``strata=`` or
                ``levels={"SITEID": [701, 702]}``.
            method: How, for example ``"wald"``, or ``{"odds ratio": "exact"}``. For
                one model over all visits: ``ts.mmrm()``.
            confidence: ``0.90`` gives 90% intervals.
            options: More words. ``of="CHG"`` compares only this column.
                ``use="compared groups"`` leaves the other groups out of a model.
                ``weights="observed"`` is the option OM of SAS. The words of the
                statistics also work, ``ties="breslow"``, ``equal_variances=True`` or
                ``not_worse_by=0.1, higher_is_better=True``.

        The result is always the group minus (or divided by) the one you name.
        """
        if groups is not None:
            groups = [*map(_group, [groups] if isinstance(groups, str) else groups)]
        return self._then(
            "compare", to=_group(to), measure=measure, groups=groups, place=place,
            strata=strata, adjust=adjust, method=method, confidence=confidence,
            **options,
        )  # fmt: skip

    def p_values(self, tests: Any = None, **options: Any) -> Self:
        """Add p-values.

        Args:
            tests: One test for all, ``"fisher"``, or a dictionary with your columns,
                ``{"AGE": "wilcoxon"}``. If you write nothing: the t test (or ANOVA)
                where the table shows means, the Wilcoxon (or Kruskal-Wallis) test
                where it shows only medians, the chi-square test for categories, and
                the log-rank test for times.
            options: ``correct_for="holm"`` corrects for many tests. Say which belong
                together: ``family="groups"``, ``"rows"`` or ``"all"``. ``"dunnett"``
                and ``"tukey"`` are for means.

        After ``.compare()`` the tests follow it: same groups, strata, model, and the
        words that you wrote there, such as ``equal_variances=True``. A word here wins.
        A second ``.p_values()`` replaces the first.
        """
        return self._then("p_values", tests=tests, **options)

    def subgroups(
        self,
        columns: str | Sequence[str] | Mapping[str, str],
        *,
        interaction: bool = False,
    ) -> Self:
        """The effect in every part of the subjects: ``.subgroups(["SEX", "AGEGR1"])``.

        Args:
            columns: One line for each value of these columns: how many, the effect
                and its interval. With your own headings: ``{"SEX": "Women and men"}``.
            interaction: ``True`` adds a p-value for each column: does the effect
                depend on it?

        Follows ``.compare()``. The table must compare one thing.
        ``.tables["subgroups"]`` has the numbers for a forest plot.
        """
        return self._then("subgroups", columns=columns, interaction=interaction)

    def plot(self, **words: Any) -> Any:
        """The figure of this table.

        ``ts.survival(...)`` draws its curves. ``.compare()``, ``.subgroups()`` and a
        model draw a forest plot. The words are those of `ts.plot.survival` and
        `ts.plot.forest`.
        """
        from .plot import forest, survival

        tables = self._board.tables
        drawn = {"comparisons", "subgroups"}
        if self._ask.name == "over_time" and drawn.isdisjoint(tables):
            raise InputError(
                ".plot(): a table over time without .compare() has no figure of its "
                "own. Draw the means at each visit with ts.plot.means(...)."
            )
        curves = self._ask.name == "survival" and "subgroups" not in tables
        return (survival if curves else forest)(self, **words)

    # ---- what comes out

    @property
    def numbers(self) -> Any:
        """Every number behind the table, not rounded, one in each row."""
        rows = self._board.numbers
        schema = dict.fromkeys(NUMBER_COLUMNS, nw.String()) | {
            "value": nw.Float64(),
            "count": nw.Float64(),
            "out_of": nw.Float64(),
            "confidence": nw.Float64(),
        }
        columns = {k: [_cell(r.get(k), k in _FLOATS) for r in rows] for k in schema}
        return self._native(columns, schema)

    @property
    def frame(self) -> Any:
        """The table as it prints: text in every cell."""
        from ._great_tables import free

        board = self._board
        lead = leading(board)
        rows = lead.rows if lead else board.rows
        columns: dict[str, list[Any]] = {}
        if lead:
            for k, texts in enumerate(lead.printed(), 1):
                columns[free(board, f"label_{k}")] = texts
        else:
            columns[free(board, "label")] = [r.label for r in rows]
            columns[free(board, "indent_level")] = [r.indent for r in rows]
        for c in board.columns:
            columns[c.key] = [r.cells.get(c.key, "") for r in rows]
        return self._native(columns, None)

    @property
    def tables(self) -> Tables:
        """Everything inside this result, by name. Print it to see the list."""
        return Tables(self)

    @property
    def notes(self) -> tuple[str, ...]:
        """What the reader must know: who was counted, and which methods."""
        return tuple(self._board.notes)

    def cell(self, label: str, group: str | None = None) -> str:
        """The text of one cell, for a sentence in your article.

        If two rows have the same name, write what stands above it in front:
        ``cell("Age > Median", "Placebo")``. For a row "Age, mean (SD)" the name that
        you gave is enough: ``cell("Age", "Placebo")``.
        """
        row = self._row(label, "cell()", [r for r in self._board.rows if r.cells])
        keys = [c.key for c in self._board.columns]
        return _single(row.cells.get(_column(group, keys, "cell()"), ""))

    def rows_behind(self, label: str, group: str | None = None) -> Any:
        """The rows of your data that a cell counts. Names as in ``cell``."""
        with_data = [r for r in self._board.rows if r.behind]
        own = self._row(label, "rows_behind()", with_data).behind
        rows = own[_column(group, [*own], "rows_behind()")]()
        return self._ask.data.keep(rows).native

    def _row(self, label: str, word: str, rows: Sequence[Row]) -> Row:
        """The one row with this name, or with this name and what stands above."""
        above: list[Row] = []
        found: list[tuple[str, Row]] = []
        short: list[tuple[str, Row]] = []
        for row in self._board.rows:
            above = [*(r for r in above if r.indent < row.indent), row]
            if not any(row is r for r in rows):
                continue
            path = " > ".join(r.label for r in above)
            both = ({r.label, r.said or r.label} for r in above)
            if f" > {path}".endswith(f" > {label}"):
                found.append((path, row))
            elif any(
                f" > {' > '.join(p)}".endswith(f" > {label}") for p in product(*both)
            ):
                short.append((path, row))
        found = found or short
        if len(found) == 1:
            return found[0][1]
        if not found:
            names = dict.fromkeys(r.label for r in rows)
            raise InputError(
                f"{word}: there is no row {label!r}. "
                + nearest(label, names, "The rows are")
            )
        paths = list(dict.fromkeys(path for path, _ in found))
        if len(paths) == 1:
            help = "Give them different names."
        else:
            help = f"Say which one: {' or '.join(map(repr, paths[:3]))}."
        raise InputError(f"{word}: there are {len(found)} rows {label!r}. {help}")

    def gt(self) -> Any:
        """The table as a ``great_tables`` table, to style it further."""
        from ._great_tables import to_gt

        return to_gt(self._board, self._native)

    def _native(self, columns: dict[str, list[Any]], schema: Any) -> Any:
        """A data frame of the library that the user has."""
        own = nw.get_native_namespace(self._ask.data.frame)
        if own.__name__ != "pandas" or not schema:
            return nw.from_dict(columns, schema=schema, backend=own).to_native()
        # pandas has no empty whole number and no empty yes or no, and makes the text
        # "None" of an empty text
        kinds = {
            k: nw.Float64() if v == nw.Int64 and None in columns[k] else v
            for k, v in schema.items()
            if v != nw.String and not (v == nw.Boolean and None in columns[k])
        }
        frame = nw.from_dict(columns, backend=own)
        return frame.with_columns(
            nw.col(k).cast(v) for k, v in kinds.items()
        ).to_native()

    def __tabular_report__(self) -> Any:
        from ._great_tables import to_report

        return to_report(self._board, self._native)

    def _repr_html_(self) -> str:
        import tabular_report as tr

        return str(tr.Report(self)._repr_html_())

    def __repr__(self) -> str:
        return draw(self._board)

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        where = _elsewhere(name)
        known = [n for n in dir(type(self)) if not n.startswith("_")]
        near = nearest(name, known)
        hint = near if near.startswith("Did") else ""
        raise AttributeError(f"There is no .{name}. {where or hint}".strip())


def _group(name: Any) -> Any:
    """The heading of a group: ``1`` in the data prints as "1"."""
    return name if name is None else text_of(plain(name))


def _column(group: Any, known: Sequence[str], word: str) -> str:
    group = group if group in known else _group(group)
    if group is None and len(known) == 1:
        return known[0]
    if group in known:
        return str(group)
    what = "name a column." if group is None else f"there is no column {group!r}."
    raise InputError(f"{word}: {what} {nearest(group, known, 'The columns are')}")


_FLOATS = {"value", "count", "out_of", "confidence"}


def _cell(value: Any, number: bool) -> Any:
    if value is None:
        return None
    return float(value) if number else str(value)


def _single(text: str) -> str:
    return text.replace("\n", " ").replace(NBSP, " ")


def _elsewhere(name: str) -> str:
    """Steps that belong to another package: say where."""
    if name.startswith(("tab_", "cols_", "fmt", "opt_")):
        return f"It is a step of great_tables: write table.gt().{name}(...)."
    if name in (
        "save", "view", "page", "title", "footnote", "style", "groups", "spanners",
    ):  # fmt: skip
        return (
            f"It is a step of tabular_report: write tr.Report(table).{name}(...), "
            "with import tabular_report as tr."
        )
    if name.startswith(("to_", "write_", "as_", "export")):
        return (
            "For a file, write tr.Report(table).save('table.docx'), with import "
            "tabular_report as tr. For the numbers, table.frame.to_csv(...)."
        )
    return ""


# ---- .tables


class Tables(Mapping[str, Any]):
    """The tables inside a result, each as a data frame."""

    def __init__(self, result: Result) -> None:
        self._result = result
        self._own = result._board.tables
        self._made = {"numbers": _MADE["numbers"]} | {
            k: v for k, v in result._board.tables.items()
        }

    def __getitem__(self, name: str) -> Any:
        if name == "numbers" and name not in self._own:
            return self._result.numbers
        if name in self._made:
            rows, schema = self._made[name]["rows"], self._made[name].get("schema")
            keys = list(dict.fromkeys([*(schema or {}), *(k for r in rows for k in r)]))
            return self._result._native(
                {k: [r.get(k) for r in rows] for k in keys}, schema
            )
        not_made = self._result._board.not_made
        if name in not_made:
            how = not_made[name][1]
            raise KeyError(f"{name!r} was not made. To get it, add {how}.")
        for own, one in self._made.items():
            if _said(name) & (_said(one.get("sas", "")) | _said(one.get("r", ""))):
                raise KeyError(f"Here {name!r} is called {own!r}.")
        for own, (sas, how, *r) in not_made.items():
            if _said(name) & (_said(sas) | _said(*r)):
                raise KeyError(
                    f"Here {name!r} is called {own!r}. It was not made. To get it, "
                    f"add {how}."
                )
        raise KeyError(nearest(name, self._made, "There are"))

    def __iter__(self) -> Iterator[str]:
        return iter(self._made)

    def __len__(self) -> int:
        return len(self._made)

    def __repr__(self) -> str:
        lines = [("Name", "What it is", "Rows", "SAS name", "R name")]
        for name, one in self._made.items():
            count = (
                len(one["rows"]) if "rows" in one else len(self._result._board.numbers)
            )
            sas, r = one.get("sas", ""), one.get("r", "")
            lines.append((name, one["what"], str(count), sas, r))
        for name, (sas, how, *more) in self._result._board.not_made.items():
            lines.append((name, f"not made: add {how}", "", sas, "".join(more)))
        width = [max(len(x[i]) for x in lines) for i in range(5)]
        return "\n".join(
            "  ".join(
                x[i].rjust(width[i]) if i == 2 else x[i].ljust(width[i])
                for i in range(5)
            ).rstrip()
            for x in lines
        )


def _said(names: str = "") -> set[str]:
    """The single names in "ModelANOVA (Type3 in older SAS)", in small letters."""
    parts = re.split(r",|\(| in older SAS", re.sub(r"\([^)]*=[^)]*\)|\(\)", "", names))
    return {x.strip(" )").lower() for x in parts} - {""}


_MADE: dict[str, dict[str, Any]] = {
    "numbers": {"what": "Every number of the table, not rounded"}
}


# ---- as text


def draw(board: Board) -> str:
    """The table for the console."""
    from ._great_tables import aligned

    cells = [[_single(x) for x in column] for column in aligned(board, len)]
    labels = [["  " * r.indent + _single(r.label) for r in board.rows]]
    titles = [board.stub]
    if lead := leading(board):
        cells = [[column[i] for i in lead.kept] for column in cells]
        labels = [[x.replace(NBSP, " ") for x in column] for column in lead.printed()]
        titles = lead.heads
    left = len(titles)
    texts = {*range(left)}
    texts |= {left + i for i, c in enumerate(board.columns) if c.align == "left"}
    heads = [title.split("\n") for title in titles] + [
        [*c.label.split("\n"), *filter(None, [board.count_of(c)])]
        for c in board.columns
    ]
    body = [*labels, *cells]
    width = [
        max([len(x) for x in head] + [len(x) for x in column] + [1])
        for head, column in zip(heads, body, strict=True)
    ]
    spans = _spans(board, width, left)
    margin = " " * (sum(width[:left]) + 2 * left)
    total = sum(width) + 2 * (len(width) - 1)
    out = ["─" * total]
    for runs in spans:
        depth = max(len(text.split("\n")) for text, _, _ in runs)
        for k in range(depth):
            line = margin
            for text, first, last in runs:
                room = sum(width[first : last + 1]) + 2 * (last - first)
                part = text.split("\n")
                part = [""] * (depth - len(part)) + part
                line += part[k].center(room) + "  "
            out.append(line.rstrip())
        line = margin
        for text, first, last in runs:
            room = sum(width[first : last + 1]) + 2 * (last - first)
            line += ("─" if text else " ") * room + "  "
        out.append(line.rstrip())
    deep = max(map(len, heads))
    for k in range(deep):
        parts = []
        for i, head in enumerate(heads):
            text = ([""] * (deep - len(head)) + head)[k]
            parts.append(text.ljust(width[i]) if i in texts else text.center(width[i]))
        out.append("  ".join(parts).rstrip())
    out.append("─" * total)
    empty = gaps(board, lead)
    for i in range(len(body[0])):
        if empty[i]:
            out.append("")
        parts = [
            column[i].ljust(width[j]) if j in texts else column[i].center(width[j])
            for j, column in enumerate(body)
        ]
        out.append("  ".join(parts).rstrip())
    out.append("─" * total)
    for note in board.notes:
        out += textwrap.wrap(note, max(total, 70))
    return "\n".join(out)


def _spans(
    board: Board, width: list[int], left: int
) -> list[list[tuple[str, int, int]]]:
    """The headings above the columns, from the top; columns get wider if needed."""
    deep = max((len(c.spanners) for c in board.columns), default=0)
    out = []
    for level in range(deep):
        runs: list[tuple[str, int, int]] = []
        for i, c in enumerate(board.columns, left):
            text = c.spanners[level] if level < len(c.spanners) else ""
            above = c.spanners[:level]
            if runs and text and runs[-1][0] == text and i > left:
                before = board.columns[i - left - 1].spanners[:level]
                if before == above:
                    runs[-1] = (text, runs[-1][1], i)
                    continue
            runs.append((text, i, i))
        for text, first, last in runs:
            need = max(map(len, text.split("\n")))
            have = sum(width[first : last + 1]) + 2 * (last - first)
            if need > have:
                width[last] += need - have
        out.append(runs)
    return out
