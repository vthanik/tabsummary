"""The answer to a question: numbers, table, notes, and the way to a file."""

from __future__ import annotations

import copy
import re
import shutil
import sys
import textwrap
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Self

import narwhals.stable.v2 as nw

from . import _abbreviations, _texts
from ._adjust import Mmrm
from ._ask import Ask, check_unit, note_alike
from ._board import NUMBER_COLUMNS, RAISED, Board, Row, rows_named
from ._data import Data, plain, same_value, text_of
from ._errors import InputError, nearest, warn
from ._group_rows import groups_in_rows
from ._leading import block_columns, gaps, leading, name_first
from ._steps import Look, Step, Steps, star_limits

NBSP = "\u00a0"


@dataclass(frozen=True)
class After:
    """A step that adds something: ``.compare()``, ``.p_values()``."""

    name: str
    options: Mapping[str, Any]


class Result(Steps):
    """A table, with methods to change it and to get its numbers.

    Every method returns a new table. The original does not change.
    """

    _waits: str | None = None
    """What to write if a step is missing that the call asks for."""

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
        board = self._board = self._build()
        board.blocks[()] = block_columns(ask)
        if (step := self._look.groups_in_rows) is not None:
            groups_in_rows(self._ask, board, must=step >= self._own_from)
        name_first(board)
        _texts.apply(board, self._look, self._own_from)
        board.sizes_behind()
        _abbreviations.add(board, look, self._own_from)

    @property
    def _board(self) -> Board:
        """The table, as soon as nothing is missing."""
        if self._waits is not None:
            raise InputError(self._waits)
        return self._made

    @_board.setter
    def _board(self, board: Board) -> None:
        self._made = board

    # ---- steps

    def _block_columns(self) -> dict[str, int]:
        return {k: n for one in self._made.blocks.values() for k, n in one.items()}

    def _with_look(self, look: Look) -> Self:
        new = type(self)(self._make, self._ask, look, self._after, self._own_from)
        for text in look.did_nothing(len(self._look.steps)):
            warn(text)
        if len(look.steps) > len(self._look.steps):
            last, flat = look.steps[-1], not any(r.indent for r in new._made.rows)
            blocks = last.kind == "blank lines" and isinstance(last.what, str | bool)
            if blocks and last.what is not False and flat:
                warn(
                    ".blank_lines(): this table has no blocks, so this step changes "
                    'nothing. For a blank line between all rows write '
                    '.blank_lines(every=1).'
                )
        return new

    def _marked(self, mark: str) -> Result:
        """The same table with this decimal mark, for a figure that prints its texts."""
        if mark == (self._look.decimal_mark or "."):
            return self
        steps = (*self._look.steps, Step("decimal mark", mark))
        look = Look(steps, self._look.defaults)
        # The own texts were checked already, and may name a number as it was
        return type(self)(self._make, self._ask, look, self._after, len(steps))

    def _then(self, name: str, **options: Any) -> Self:
        after = (*self._after, After(name, options))
        return type(self)(self._make, self._ask, self._look, after, self._own_from)

    def _check_columns(self) -> None:
        """A dictionary of this table must name columns of its data, and their values.

        One of ``subject_data`` may be about another table.
        """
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
        from ._counts import by_effect

        board = self._make(self._ask, self._look)
        self._name_blocks(board)
        if self._after and all(row.kind == "empty" for row in board.rows):
            raise InputError(
                f".{self._after[0].name}(): the table has no rows, so there is nothing "
                "to compare."
            )
        if self._after:
            check_unit(self._ask, f".{self._after[0].name}()")
        note_alike(self._ask, board)
        _compare.apply(self._ask, board, self._after)
        self._waits = by_effect(self._ask, board)
        cells = (text for row in board.rows for text in row.cells.values())
        board.note_no_value(text for text in cells if text in board.unknown)
        board.note_stars()
        board.join_notes()
        return board

    def _name_blocks(self, board: Board) -> None:
        """The columns of ``within=``. Labels of the user stand above the rows too."""
        ask = self._ask
        names = [ask.block_labels.get(n) or ask.data.label(n) for n in ask.within]
        board.heads = [*names, *board.heads]
        if not ask.block_labels:
            return
        # How many lines of the heading are about the rows inside the blocks?
        lines = board.stub.count("\n") + 1 if self._all_counts else 0
        if ask.name == "over_time":
            time = ask.options["time"]
            first = time if isinstance(time, str) else next(iter(time))
            lines = int(ask.data.is_number(first))
        board.stub = _with_blocks(board.stub, names, lines)
        if board.plain_stub is not None:
            board.plain_stub = _with_blocks(board.plain_stub, names, lines)

    def compare(
        self,
        to: str | None = None,
        measure: str | Sequence[str] | None = None,
        *,
        groups: Sequence[str] | None = None,
        place: Literal["beside", "below"] | None = None,
        strata: str | Sequence[str] | None = None,
        adjust: str | Sequence[str] | None = None,
        method: str | Mapping[str, str] | Mmrm | None = None,
        confidence: float | None = None,
        **options: Any,
    ) -> Self:
        """Compare the groups with a reference group.

        Adds the difference or the ratio of each group and the reference, with its
        confidence interval. The measure depends on the content of the table, for
        example a difference for means and percentages and a hazard ratio for a time to
        an event.

        Args:
            to: Reference group, as it appears in the heading of the table. Each result
                is the other group minus the reference, or divided by it, so a
                difference of -5 means that the other group is 5 lower.
                - The name of one of your groups, for example ``"Placebo"``. Case
                  matters.
                - ``"all pairs"``: compares every group with every other.
                - Left out: the first group of the table. Set the order with ``levels``
                  when you make the table.
            measure: Measure of the difference between the groups. ``(ci)`` adds the
                confidence interval. A list, ``["difference (ci)", "risk ratio (ci)"]``,
                gives a column for each. By default, each row gets the measure that fits
                it, the first of each line.

                - Percentages: ``"difference (ci)"``, ``"risk ratio (ci)"``,
                  ``"odds ratio (ci)"``, ``"standardized difference"``.
                - Numbers: ``"difference (ci)"``, ``"median difference (ci)"``,
                  ``"mean ratio (ci)"``, ``"standardized difference"``, and
                  ``"adjusted mean (se)"`` with ``adjust`` or ``strata``.
                - Time to an event: ``"hazard ratio (ci)"``,
                  ``"difference at 12 (ci)"``, ``"mean time difference to 24 (ci)"``,
                  ``"mean time ratio to 24 (ci)"``, ``"median difference (ci)"``,
                  ``"q1 difference (ci)"``, ``"q3 difference (ci)"``. 12 and 24 are
                  only examples of a time.
                - Rates: ``"rate ratio (ci)"``, ``"rate difference (ci)"``.
            groups: Groups to compare with the reference, for example ``groups=["High
                Dose"]``. The other groups stay in the table without a comparison. A
                group from ``pool`` also works. Default: all groups.
            place: Position of the comparisons. One of ``"beside"`` or ``"below"``.
            strata: Columns for a stratified analysis, for example ``strata=["STAGE"]``,
                usually the stratification factors of the randomization. Subjects are
                compared within the same stratum, and the results are combined. Each
                value of a column is a stratum, so do not use a column with many values,
                such as age.
            adjust: Columns to adjust for in a model, for example ``adjust=["AGE",
                "STAGE"]``.
            method: Method for the confidence interval, and for some measures also for
                the estimate. The first method of each line is the default.
                - Difference of percentages: ``"newcombe"``, ``"newcombe corrected"``,
                  ``"miettinen-nurminen"``, ``"mee"``, ``"wald"``, ``"wald corrected"``,
                  ``"agresti-caffo"``, ``"hauck-anderson"``, ``"exact"``,
                  ``"exact plain"``.
                - Difference of percentages with ``strata``: ``"mantel-haenszel"``,
                  ``"miettinen-nurminen"``, ``"miettinen-nurminen cmh weights"``,
                  ``"newcombe"``, ``"minimum risk"``, ``"minimum risk uncorrected"``,
                  ``"summary score"``.
                - Risk ratio: ``"log"``, ``"miettinen-nurminen"``, ``"koopman"``. With
                  ``strata``, there is only one method.
                - Odds ratio: ``"log"``, ``"exact"``, ``"mid-p"``,
                  ``"miettinen-nurminen"``. With ``strata``: ``"mantel-haenszel"``,
                  ``"exact"``.
                - Median difference: ``"asymptotic"``, ``"exact"``.
                - Rate ratio: ``"log"``, ``"exact"``, ``"exact by likelihood"``,
                  ``"mid-p"``.
                - Rate difference: ``"miettinen-nurminen"``, ``"normal"``.
                - A dictionary with a method for each measure, for example
                  ``method={"odds ratio": "exact"}``.
                - ``method=ts.mmrm()``: one model over all visits, for a table of
                  ``ts.over_time``. Its options ``covariance`` and ``df`` are shown in
                  the example.
            confidence: Confidence level of the comparisons, between 0 and 1. For
                example, ``confidence=0.90`` gives 90% intervals. Default: the level of
                the table, which is 0.95 unless you changed it. The intervals of the
                single groups do not change.
            **options: Further options, passed by name. Each applies to one kind of
                table. For example ``of="WEIGHTBL"``.

        Raises:
            InputError: The group is not in the table, or the measure or the method does
                not apply to the content of the table.
        """
        if groups is not None:
            groups = [*map(_group, [groups] if isinstance(groups, str) else groups)]
        return self._then(
            "compare", to=_group(to), measure=measure, groups=groups, place=place,
            strata=strata, adjust=adjust, method=method, confidence=confidence,
            **options,
        )  # fmt: skip

    def p_values(
        self,
        tests: str | Mapping[str, Any] | Callable[..., float] | None = None,
        *,
        stars: bool | Sequence[float] = False,
        letters: str | None = None,
        statistic: bool = False,
        mark_tests: bool = False,
        place: Literal["beside", "below"] | None = None,
        **options: Any,
    ) -> Self:
        """Add p-values for the difference between the groups.

        A p-value is the probability of a difference at least as large as the observed
        one if the groups do not differ. It says nothing about the size of the
        difference. For that, use ``.compare()``.

        Args:
            tests: Test to use.
                - Left out: the test that fits the cell. Means: t test, or analysis of
                  variance for three or more groups. Medians alone: Wilcoxon, or
                  Kruskal-Wallis. The p-value of a median difference is the Wilcoxon
                  test. Percentages: chi-square. Times: log-rank. Rates: an
                  exact test, which requires ``.compare()``.
                - The name of a test, for example ``"fisher"``: one test for the
                  whole table.
                - ``"wilcoxon"``: the test of the ranks, for numbers, and for a column
                  of ordered categories. ``levels`` must give their order.
                - A dictionary with a test for each column, for example ``{"AGE":
                  "wilcoxon", "SEX": "fisher"}``. Other columns keep the default.
                - ``False`` in that dictionary: no p-value for this column, for example
                  ``{"AGE": False}``.
                - A function that returns the p-value. For numbers, it receives a list
                  with the values of each group, for categories the table of counts with
                  one line for each group. It can also be a value of the dictionary.
            stars: Stars behind small p-values, with a note that explains them. They
                depend on the exact p-value and not on the rounded one. With
                ``correct_for``, they depend on the corrected p-value.
                - ``True``: ``*`` for p < 0.05, ``**`` for p < 0.01 and ``***`` for
                  p < 0.001.
                - Your own limits, for example ``[0.1, 0.05, 0.01]``, with one star for
                  each limit that the p-value is below.
            letters: Letters behind the mean of each group. Groups that share a letter
                do not differ significantly at the 5% level, and "a" stands at the
                largest mean. The comparisons are in ``.tables["letters"]``.
                - ``"tukey"``: Tukey test, for groups of different size Tukey-Kramer.
                - ``"holm"``, ``"bonferroni"``, ``"hochberg"``, ``"hommel"``,
                  ``"sidak"``, ``"fdr"`` or ``"by"``: t tests with a common variance
                  and this correction.
            statistic: If ``True``, the test statistic stands beside each p-value, in a
                column "Statistic": t, F, z or chi-square. The degrees of freedom are in
                ``.tables["tests"]``. A test without a statistic, such as the Fisher
                exact test, leaves the cell empty.
            mark_tests: If ``True`` and the table has several tests, each p-value has a
                small letter behind it, and a note for each letter names the test.
                Without it, a note names the test and its rows. A table with only one
                test has no letters.
            place: Where the p-values stand.
                - ``"beside"``: in a column at the right. This is the default, but after
                  ``.compare(place="below")`` they stand below as well.
                - ``"below"``: in a row of their own, below the rows of the column.
            **options: Further options, passed by name. For example
                ``strata=["STAGE"]``.

        Raises:
            InputError: The test does not exist or does not apply to the content of the
                table, ``correct_for`` is used without ``family``, or the table shows no
                means for ``letters``.
        """
        limits = star_limits(stars)
        return self._then(
            "p_values", tests=tests, stars=limits, letters=letters,
            statistic=statistic, mark_tests=mark_tests, place=place, **options,
        )  # fmt: skip

    def subgroups(
        self,
        columns: str | Sequence[str] | Mapping[str, str],
        *,
        interaction: bool = False,
    ) -> Self:
        """Show the comparison in subgroups, such as women and men.

        Requires a preceding ``.compare()`` with a single measure. ``.plot()`` draws the
        result as a forest plot, and ``.tables["subgroups"]`` contains its numbers.

        Args:
            columns: Columns that define the subgroups. Each value becomes a row with
                the number of subjects, the effect and its interval. The first row shows
                all subjects.
                - One column, for example ``"SEX"``.
                - A list of columns, for example ``["SEX", "STAGE", "ECOG"]``. The rows
                  of each column are listed below its label.
                - A dictionary with your own labels, for example ``{"SEX": "Sex",
                  "ECOG": "ECOG score"}``.
            interaction: If ``True``, adds the p-value of the interaction test for each
                column: does the effect differ between its values? A large p-value does
                not prove that the effect is the same, because the test has little power
                in small groups.

        Raises:
            InputError: There is no ``.compare()`` before it, a column does not exist,
                or a column has more than 20 values.
        """
        return self._then("subgroups", columns=columns, interaction=interaction)

    def plot(self, **words: Any) -> Any:
        """Draw the figure of this table.

        A table of `ts.survival` draws its curves, also after ``.compare()``. Any other
        table with ``.compare()``, every table with ``.subgroups()`` and a model draw a
        forest plot. To change a part of the figure, call the method with its name:
        ``table.plot().legend("top")``.

        Args:
            words: Parameters of `ts.plot.survival` or `ts.plot.forest`, such as
                ``one_minus=True``.

        Returns:
            A `ts.plot.Figure`.

        Raises:
            InputError: The table has no figure, for example `ts.over_time` without
                ``.compare()``.
        """
        from .plot import forest, survival

        tables = self._board.tables
        drawn = {"comparisons", "subgroups"}
        if self._ask.name == "over_time" and drawn.isdisjoint(tables):
            raise InputError(
                ".plot(): a table over time without .compare() has no figure of its "
                "own. Draw the means at each visit with ts.plot.means(...)."
            )
        if self._ask.name == "correlations":
            raise InputError(
                ".plot(): draw correlations with ts.plot.heatmap(data, columns)."
            )
        curves = self._ask.name == "survival" and "subgroups" not in tables
        return (survival if curves else forest)(self, **words)

    # ---- what comes out

    @property
    def numbers(self) -> Any:
        """All numbers of the table, not rounded, one in each row of a data frame."""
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
        """The table as a data frame of strings, exactly as printed."""
        from ._great_tables import free

        board = self._board
        lead = leading(board)
        rows = lead.rows if lead else board.rows
        columns: dict[str, list[Any]] = {}
        if lead:
            for k, texts in enumerate(lead.printed(), 1):
                columns[free(board, f"label_{k}")] = [
                    x.replace(NBSP, " ") for x in texts
                ]
        else:
            columns[free(board, "label")] = [r.label for r in rows]
            columns[free(board, "indent_level")] = [r.indent for r in rows]
        for c in board.columns:
            columns[c.key] = [r.cells.get(c.key, "").replace(RAISED, " ") for r in rows]
        return self._native(columns, None)

    @property
    def tables(self) -> Tables:
        """All results behind the table as data frames, by name.

        Print it to list the names.
        """
        return Tables(self)

    @property
    def notes(self) -> tuple[str, ...]:
        """The notes below the table, such as excluded subjects and the methods used."""
        return tuple(self._board.all_notes)

    def cell(self, label: str, group: str | None = None) -> str:
        """Return the text of a cell, for example to quote it in an article.

        Args:
            label: Label of the row. If several rows have the same label, put the label
                above it in front: ``cell("Age > Median", "Placebo")``. For a row such
                as "Age, mean (SD)", the label that you gave the column is enough:
                ``cell("Age", "Placebo")``.
            group: Heading of the column. Can be left out if the table has only one.

        Returns:
            The text of the cell, such as ``"75.2 (8.59)"``.

        Raises:
            InputError: The row or the column does not exist, or several rows have this
                label.
        """
        row = self._row(label, "cell()", [r for r in self._board.rows if r.cells])
        keys = [c.key for c in self._board.columns]
        return _single(row.cells.get(_column(group, keys, "cell()"), ""))

    def rows_behind(self, label: str, group: str | None = None) -> Any:
        """Return the rows of your data that a cell counts.

        Args:
            label: Label of the row, as in ``cell``.
            group: Heading of the column. Can be left out if the table has only one.

        Returns:
            A data frame of the same library as your data.

        Raises:
            InputError: The row or the column does not exist, or the cell does not count
                subjects.
        """
        with_data = [r for r in self._board.rows if r.behind]
        own = self._row(label, "rows_behind()", with_data).behind
        rows = own[_column(group, [*own], "rows_behind()")]()
        return self._ask.data.keep(rows).native

    def _row(self, label: str, word: str, rows: Sequence[Row]) -> Row:
        """The one row with this name, or with this name and what stands above."""
        found = rows_named(self._board.rows, label, among=rows)
        # "Rash" is also the row "Rash" that has a "Rash" below it
        found = [one for one in found if one[0] == label] or found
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
        """Return the table as a ``great_tables.GT`` object, for further styling."""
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

    def __tabreport__(self) -> Any:
        from ._great_tables import to_report

        return to_report(self._board, self._native)

    def _repr_html_(self) -> str:
        import tabreport as tr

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
    return text.replace("\n", " ").replace(NBSP, " ").replace(RAISED, " ")


def _elsewhere(name: str) -> str:
    """Steps that belong to another table or package: say where."""
    if name == "show_fit":
        return "Only a table of ts.model() has it."
    if name.startswith(("tab_", "cols_", "fmt", "opt_")):
        return f"It is a step of great_tables: write table.gt().{name}(...)."
    if name in (
        "save", "view", "page", "title", "footnote", "style", "groups", "spanners",
        "to_docx",
    ):  # fmt: skip
        return (
            f"It is a step of tabreport: write tr.Report(table).{name}(...), "
            "with import tabreport as tr."
        )
    if name.startswith(("to_", "write_", "as_", "export")):
        return (
            "For a file, write tr.Report(table).save('table.docx'), with import "
            "tabreport as tr. For the numbers, table.frame.to_csv(...)."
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
            rows, schema = _rows(self._made[name]), self._made[name].get("schema")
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
        lines = [("Name", "What it is", "Rows")]
        for name, one in self._made.items():
            count = (
                len(_rows(one)) if "rows" in one else len(self._result._board.numbers)
            )
            lines.append((name, one["what"], str(count)))
        for name, (_, how, *_) in self._result._board.not_made.items():
            lines.append((name, f"not made: add {how}", "-"))
        a, b, c = (max(len(x[i]) for x in lines) for i in range(3))
        rows = [f"{x:<{a}}  {y:<{b}}  {z:>{c}}" for x, y, z in lines]
        first = [*self._made][min(1, len(self._made) - 1)]
        return "\n".join([*rows, "", f'Take one with .tables["{first}"].'])


def _rows(one: dict[str, Any]) -> list[dict[str, Any]]:
    """The rows of a table. Some are calculated only when somebody asks for them."""
    if callable(one["rows"]):
        one["rows"] = one["rows"]()
    out: list[dict[str, Any]] = one["rows"]
    return out


def _said(names: str = "") -> set[str]:
    """The single names in "ModelANOVA (Type3 in older SAS)", in small letters."""
    parts = re.split(r",|\(| in older SAS", re.sub(r"\([^)]*=[^)]*\)|\(\)", "", names))
    return {x.strip(" )").lower() for x in parts} - {""}


_MADE: dict[str, dict[str, Any]] = {
    "numbers": {"what": "Every number of the table, not rounded"}
}


# ---- as text


def draw(board: Board) -> str:
    """The table for the console.

    A terminal would break the lines of a table that is too wide. There, the columns
    come in blocks below each other, each with the names of the rows.
    """
    grid = _grid(board)
    room = shutil.get_terminal_size().columns if sys.stdout.isatty() else 0
    if room and len(board.columns) > 1 and max(map(len, grid)) > room:
        grid, rest = [], [*board.columns]
        while rest:
            block = _grid(_some(board, rest[:1]))
            count = 1
            while count < len(rest):
                more = _grid(_some(board, rest[: count + 1]))
                if max(map(len, more)) > room:
                    break
                block, count = more, count + 1
            grid += [*([""] if grid else []), *block]
            rest = rest[count:]
    total = max(map(len, grid))
    for note in board.all_notes:
        grid += textwrap.wrap(note, max(total, 70))
    return "\n".join(grid)


def _some(board: Board, columns: list[Any]) -> Board:
    out = copy.copy(board)
    out.columns = columns
    return out


def _grid(board: Board) -> list[str]:
    """The lines of the table, without its notes."""
    from ._great_tables import aligned

    cells = [[_single(x) for x in column] for column in aligned(board, len)]
    marks = board.marks
    for c, column in zip(board.columns, cells, strict=True) if marks else ():
        for i, row in enumerate(board.rows):
            if text := row.marks.get(c.key):
                number = column[i].rstrip()
                column[i] = f"{number}{marks[text]}{column[i][len(number) :]}"
            elif any(c.key in r.marks for r in board.rows):
                column[i] += " "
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
        [*c.label.split("\n"), *filter(None, board.count_of(c).split("\n"))]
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
    return out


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


def _with_blocks(stub: str, names: Sequence[str], inside: int) -> str:
    """The heading above the rows, with the columns of ``within=``.

    ``inside``: so many lines at its end name the rows inside a block, such as "Class"
    and "Term", or the time. The others are about all rows: "Weight, mean".
    """
    lines = [x.strip() for x in stub.split("\n")] if stub else []
    split = max(len(lines) - inside, 0)
    levels = [*names, *lines[split:]]
    return "\n".join([*lines[:split], *("  " * k + x for k, x in enumerate(levels))])
