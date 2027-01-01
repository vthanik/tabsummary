"""``ts.table`` and ``SubjectData.table``: a table as a chain of steps.

``table()`` says what stands where, each ``add_`` step adds rows, and all other steps
change the look. Every step returns a new table. Names are checked at once, and the
numbers are calculated at the first output.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from functools import wraps
from inspect import Parameter, signature
from typing import TYPE_CHECKING, Any, NoReturn, ParamSpec, TypeVar

import narwhals.stable.v2 as nw
import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame
from tabreport._build import decimal_mark
from tabreport._look import LookSteps
from tabreport._theme import Step as Said

from . import _add_numbers, _add_rate
from ._add_comparison import Comparison, read_comparison
from ._add_count import Count
from ._add_model import read_models
from ._add_summary import Summary, fits_dates
from ._add_survival import read_survival
from ._arrange import (
    ACROSS,
    BASES,
    KNOWN,
    RECORD,
    STATISTICS,
    VARIABLES,
    WHOLE,
    WORDS,
    Arranged,
    Asked,
    Page,
    Part,
    RowStep,
)
from ._board import NUMBER_COLUMNS, Board
from ._cells import Records
from ._comma import Say, as_it_is, in_words
from ._data import Data, text_of
from ._errors import (
    InputError,
    NoStepError,
    bare,
    nearest,
    need_dictionary,
    warn_once,
)
from ._explain import Explanation, explain, with_rows
from ._groups import People, many
from ._order import least_of
from ._precision import Look, Step, check_fits
from ._print import is_precision
from ._several import Call, no_nested_list, several
from ._to_report import told
from ._words import (
    CUMULATIVE,
    DECIMAL_NAMES,
    PERCENTILE,
    Pattern,
    by_keyword,
    is_statistic,
    read_cells,
)

if TYPE_CHECKING:
    from ._subject_data import SubjectData

P = ParamSpec("P")
R = TypeVar("R")
Names = str | Sequence[str] | None
Rules = Mapping[str, Any] | None

SUMMARY = ("n", "mean (sd)", "median", "min, max")
COUNTED = {"n", "N", "percent", "events"}

_OTHER_WORDS = {
    "by": "columns= says where the treatment stands: columns={0}. by= belongs to "
    "ts.subject_data() and to figures, and says who is compared.",
    "rows": "rows come from the steps, for example .add_count({0}).",
    "filter": "write where={0}.",
    "query": 'write where={{"sex": "F"}}.',
    "page_by": "write pages={0}.",
    "statistics": "write stats={0}.",
    "statistic": "write stats={0}.",
    "stat": "write stats={0}.",
    "denominator": "write percent_of={0}.",
    "missing": 'the row "Missing" comes by itself if there are empty values.',
    "population": "make one more ts.subject_data() for these subjects.",
    "count": 'for records write stats="events".',
    "confidence": 'the level stands in the word: stats="mean (90% ci)".',
}
"""What people write who know another program, and what to write here."""

_OTHER_STEPS = {
    "footnote": ".add_footnote()",
    "footnotes": ".add_footnote()",
    "header": ".column_headings()",
    "spanner": ".column_headings()",
    "spanners": ".column_headings()",
    "add_p": '.add_comparison("p-value")',
    "add_overall": 'total="All subjects" in table()',
    "add_total": 'total="All subjects" in table()',
    "filter": "where= in table()",
    "style": ".cells()",
    "to_pandas": ".numbers, a data frame with a row for each number",
    "to_polars": ".numbers, a data frame with a row for each number",
    "to_frame": ".numbers, a data frame with a row for each number",
    "df": ".numbers, a data frame with a row for each number",
    "data": ".numbers, a data frame with a row for each number",
    "to_docx": '.save("table.docx")',
    "to_excel": '.save("table.xlsx")',
    "to_rtf": '.save("table.rtf")',
    "to_pdf": '.save("table.pdf")',
}


def known_words(function: Callable[P, R]) -> Callable[P, R]:
    """A wrong word before ``=`` stops, and names the right one."""
    all_ = signature(function).parameters
    names = [
        name for name, one in all_.items()
        if name != "self" and one.kind is not one.VAR_POSITIONAL
    ]  # fmt: skip
    places = [n for n, one in all_.items() if one.kind is one.POSITIONAL_OR_KEYWORD]
    needed = [name for name in places if all_[name].default is Parameter.empty]
    many = any(one.kind is one.VAR_POSITIONAL for one in all_.values())
    call = "table" if function.__name__ in ("table", "_table") else function.__name__

    @wraps(function)
    def checked(*args: P.args, **words: P.kwargs) -> R:
        for word, value in words.items():
            if word in names:
                continue
            if word == "rows" and isinstance(value, Mapping) and value:
                part = f".add_part({next(iter(value))!r}, where={{...}})"
                hint = f"write {part} before the step, one for each condition."
            elif word in _OTHER_WORDS:
                hint = _OTHER_WORDS[word].format(_written(value))
            else:
                hint = nearest(word, names, "Its words are")
            raise InputError(f"{call}() has no {word}=: {hint}")
        if len(args) > len(places) and not many:
            value = args[len(places)]
            said = repr(value) if isinstance(value, _SHORT) else type(value).__name__
            raise InputError(
                f"{call}(): write a word in front of {said}. The words are "
                f"{', '.join(f'{name}=' for name in names if name not in places)}."
            )
        for name in needed[len(args) :]:
            if name not in words:
                raise InputError(f"{call}(): {_FIRST[name]}")
        heard = {*args[0]._heard} if args and isinstance(args[0], Table) else set()
        with warn_once(heard):
            out = function(*args, **words)
        if isinstance(out, Table):
            out._heard = out._heard | heard
        return out

    return checked


_SHORT = (str, int, float, list, tuple, Mapping)
"""Values that a message can show."""
_FIRST = {
    "kind": 'say first which model, for example .add_model("linear", value="change", '
    'predictors=["age"]).',
    "frame": "give first the data frame with your numbers, for example "
    '.add_numbers(frame, rows="label", stats="{mean:.1f}").',
    "heading": 'write a heading, .add_part("Safety").',
}
"""What a step cannot do without."""


def _written(value: Any) -> str:
    """A text in double quotes, as in all our examples."""
    return f'"{value}"' if isinstance(value, str) and '"' not in value else repr(value)


def _tuple(value: Any, word: str) -> tuple[str, ...]:
    """A name, or a list of names."""
    if value is None:
        return ()
    names = [value] if isinstance(value, str) else value
    if isinstance(names, Mapping) or not isinstance(names, Sequence):
        raise InputError(
            f"{word}: write the name of a column or a list of names, not {value!r}."
        )
    if twice := [x for i, x in enumerate(names) if x in names[:i]]:
        raise InputError(f"{word}: {twice[0]!r} is listed twice.")
    return tuple(names)


class Table(LookSteps):
    """A table with its steps: see `ts.table`."""

    _asked: Asked
    _parts: tuple[Part, ...]
    _percent_of: str
    _look: Look
    _by_row: tuple[tuple[Any, tuple[Step, ...]], ...]
    """``.precision(rows=)``: which rows, and what is different there."""
    _shown: tuple[tuple[str, tuple[Any, ...], dict[str, Any]], ...]
    """The steps for `tabreport`, as they were written."""
    _beside: tuple[Comparison, ...]
    """The columns of ``.add_comparison()``. They hold for all rows."""
    _pages: list[Page] | None
    _other_mark: str | None
    """The decimal mark that a report asks for, instead of that of the steps."""
    _heard: set[str]
    """The warnings of the steps. They come once."""

    @classmethod
    def _of(
        cls, people: People | None, data: Data | None, asked: Asked, percent_of: str,
        words: dict[str, Any], sections: tuple[str, ...], where: Rules,
        per_subject: Rules,
    ) -> Table:  # fmt: skip
        """``people=None``: the table waits for the frame of ``add_numbers()``."""
        out = object.__new__(cls)
        out._data, out._words, out._parts = data, words, ()
        out._where, out._per_subject = where, per_subject
        out._asked, out._percent_of = asked, percent_of
        out._look = Look()
        out._shown, out._pages, out._by_row = (), None, ()
        out._other_mark = None
        out._beside, out._heard, out._plot_theme = (), set(), None
        if people is not None:
            out._people = people
            records = Records(
                people, data, where=where, per_subject=per_subject, **words
            )
            out._parts = (Part(None, records, sections),)
            out._check()
        return out

    _people: People
    _data: Data | None
    _words: dict[str, Any]
    _where: Rules
    _per_subject: Rules
    _plot_theme: Any
    """``.plot_theme()`` of the study, for the forest figure of this table."""

    def _with(self, **changes: Any) -> Table:
        out = object.__new__(type(self))
        out.__dict__.update({**self.__dict__, "_pages": None, **changes})
        return out

    # ---- checks

    def _check(self) -> None:
        """All names of ``table()`` must exist, and stand in one place only."""
        asked, first = self._asked, self._parts[0]
        places = {
            "pages=": asked.pages, "sections=": first.sections,
            "subgroups=": asked.subgroups, "columns=": asked.columns,
        }  # fmt: skip
        seen: dict[str, str] = {}
        for word, names in places.items():
            for name in names:
                if word == "columns=" and name in WORDS:
                    self._check_no_column(name)
                    continue
                if name in seen:
                    raise InputError(
                        f"{word} {name} stands in {seen[name]} already. A column can "
                        "split the table in one place only."
                    )
                seen[name] = word
                self._need(first.records, name, word)
        records = first.records
        for name in asked.subgroups:
            if not records.of_subject(name):
                raise InputError(
                    f"subgroups=: {name} is no column of the subject data. A subgroup "
                    "is a part of the subjects, such as the women. For a visit or a "
                    "test write sections=."
                )
        for name in [*asked.columns, *asked.pages]:
            if name not in WORDS:
                records.cuts(name, "columns=")
        for name, word in seen.items():
            self._check_repeat(records, name, word)
        if self._percent_of not in BASES:
            self._check_base(records, self._percent_of, None)

    def _check_repeat(self, records: Records, name: str, word: str) -> None:
        """A treatment that only the records have cannot split N."""
        for by in records.people.by:
            if records.repeats(name, by):
                raise InputError(
                    f"{word} {name} holds the same groups as {by} of the subject data, "
                    f"but N of {name} is not known, because a subject without a record "
                    f"has none. 100 % would be all subjects. Write {word}{by!r} or "
                    f"leave out {name}."
                )

    def _check_no_column(self, word: str) -> None:
        for data in (self._parts[0].records.data, self._parts[0].records.table):
            if word in data.names:
                raise InputError(
                    f"columns=: {word!r} means the {word} of the table, but your data "
                    "have a column with this name too. Rename the column."
                )

    def _need(self, records: Records, name: Any, word: str) -> str:
        if records.own and isinstance(name, str) and not records.has(name):
            near = any(bare(one) == bare(name) for one in records.table.names)
            if self._people.id is not None and self._is_study and not near:
                raise InputError(
                    f"{word}: {name} is no column of the subject data. If it stands in "
                    "another data frame, such as the adverse events, give it to the "
                    "table: .table(events)."
                )
        return records.need(name, word)

    _is_study = True
    """Do the subjects come from ``ts.subject_data``?"""

    def _check_base(
        self, records: Records, of: Any, variables: Sequence[str] | None
    ) -> str:
        """``variables``: those of a row step, or None for the whole table."""
        if of in BASES:
            if of == KNOWN and not variables:
                raise InputError(
                    f'percent_of=: "{KNOWN}" needs a column in add_count(). Whose '
                    "value is it?"
                )
            if of == KNOWN and variables:
                _check_known(records, variables[-1])
            return str(of)
        if not isinstance(of, str) or not records.has(of):
            raise InputError(
                f"percent_of=: write {', '.join(map(repr, BASES))}, or a column, not "
                f"{of!r}."
            )
        asked = self._asked
        places = (*asked.pages, *asked.subgroups, *asked.columns, *(variables or ()))
        if variables is None:
            return of
        places += self._part.sections
        if of not in places:
            split_by = ", ".join(x for x in places if x not in WORDS)
            raise InputError(
                f"percent_of=: {of} does not split these rows, so it says nothing "
                "about a cell. "
                + (f"Columns that do: {split_by}." if split_by else 'Write "N".')
            )
        if records.ranks.get(of) is not None and of not in variables:
            raise InputError(
                f"percent_of=: per_subject= chooses the {of} of a subject in each row "
                f'again, so it gives no 100 %. Write "{WHOLE}" or "{RECORD}".'
            )
        return of

    def _check_no_row(
        self, of: str, names: Sequence[str], cells: Sequence[Pattern], where: Rules
    ) -> None:
        """``add_count("race", percent_of="race")`` prints 100 % everywhere."""
        if of in BASES or not names or of != names[-1] or where:
            return
        records = self._part.records
        split = [name for name in self._asked.columns if name not in WORDS]
        if not all(map(records.of_subject, split)):
            return  # a shift: the grade after it, for the same grade before
        if records.of_subject(of) and not records.own:
            return  # the women with an event, of all women
        if any(p.has(["percent"]) for p in cells):
            raise InputError(
                f"percent_of=: {of} is the row itself, so each cell would be 100 %. "
                'For the total of the row write percent_of="row". For N leave '
                "percent_of= out."
            )

    def _variables(self, names: Sequence[Any], step: str) -> tuple[str, ...]:
        if len(names) == 1 and isinstance(names[0], list | tuple):
            names = names[0]
        no_nested_list(names, step)
        out = tuple(self._need(self._part.records, name, f"{step}()") for name in names)
        if len({*out}) < len(out):
            raise InputError(f"{step}(): {out[0]} is listed twice.")
        return out

    @property
    def _part(self) -> Part:
        return self._parts[-1]

    def _add(self, step: RowStep) -> Table:
        part = replace(self._part, steps=(*self._part.steps, step))
        self._asked.check_columns([*(s for p in self._parts for s in p.steps), step])
        return self._with(_parts=(*self._parts[:-1], part))

    def _in_turn(self, step: str, calls: Sequence[Call]) -> Table:
        table = self
        for names, words in calls:
            table = getattr(table, step)(*names, **words)
        return table

    # ---- rows

    @known_words
    def add_count(
        self,
        *variables: str | Sequence[str],
        inside: Names = None,
        rows: Mapping[str, Mapping[str, Any]] | None = None,
        label: str | None = None,
        stats: Any = "n (%)",
        where: Rules = None,
        percent_of: str | None = None,
        at_risk: Mapping[str, Mapping[str, Any]] | None = None,
        at_least: Any = None,
        sort: str | None = None,
    ) -> Table:
        """Add the number of subjects: one row, or one row for each value of a column.

        Args:
            *variables: Columns to count, for example ``"SEX", "RACE"``. They stand
                below each other. Without a column, one row counts all subjects with a
                record that meets ``where``.
            inside: The column in which this one stands: ``add_count("AEDECOD",
                inside="AEBODSYS")`` prints the terms within their class. A list has
                the outermost one first. A class where nobody has a term has no row
                below it, unless ``levels=`` names the empty value too, for example
                ``"Not coded": None``.
            rows: Several rows in one call, each with its text and its condition:
                ``{"Any event": {}, "Related": {"AEREL": "Y"}}``.
            label: Text of the row, ``"Any adverse event"``. With a column, it replaces
                the heading above its values, and ``""`` leaves that heading out.
            stats: What stands in the cells: ``"n (%)"``, ``"n"``, ``"events"`` for the
                number of records, or ``"% (90% exact ci)"``. A list prints one row for
                each of them.
            where: Counts only these records in this row, ``{"AESER": "Y"}``. N stays.
            percent_of: What 100 % is, if it differs from that of the table: ``"N"``,
                ``"non-missing"``, ``"with a record"``, ``"row"``, or a column.
            at_risk: Rows that only some subjects can have, by the text of the row:
                ``{"Prostate cancer": {"SEX": "M"}}``. It also holds for the rows below
                this one, such as its grades.
            at_least: Prints only rows that reach this limit in at least one treatment:
                ``"5%"``, ``10`` subjects, or a function.
            sort: ``"frequency"`` for the most frequent row first, over all treatments,
                or the heading of one treatment. Classes that ``levels`` puts in order
                keep it, and only the rows inside them are sorted.

        Returns:
            A new table with these rows.

        Raises:
            InputError: A column does not exist, or a subject would stand in several
                rows of an ordered column, such as two grades.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"arm": ["A", "A", "B"], "sex": ["F", "M", "F"]})
            >>> ts.table(people, id="row", columns="arm").add_count("sex")
            ──────────────────────
                    A         B
                  (N=2)     (N=1)
            sex   n (%)     n (%)
            ──────────────────────
            F    1 (50.0)  1 (100)
            M    1 (50.0)  0
            ──────────────────────
        """
        names = self._variables(variables, "add_count")
        outer = self._variables([inside] if inside else [], "add_count")
        records = self._part.records
        label = "" if label and label.isspace() else label
        words = {
            "label": label, "stats": stats, "where": where, "percent_of": percent_of,
            "at_risk": at_risk, "at_least": at_least, "sort": sort,
        }  # fmt: skip
        if calls := several(records, names, outer, rows, words, "add_count"):
            return self._in_turn("add_count", calls)
        names = (*outer, *names)
        if not names and not label:
            raise InputError(
                'add_count(): name a column to count, .add_count("sex"), or write '
                'the text of one row: .add_count(label="Any adverse event").'
            )
        _check_limit(names, at_least, sort, "add_count")
        _check_labels(stats, names, "add_count")
        cells = read_cells(stats, "add_count(): stats=", "percent")
        for p in cells:
            self._check_counted(p)
        if where is not None:
            records.meets(where, "where=")
        for name in names:
            records.levels_of(name, "add_count()")
        if at_risk:
            self._check_risk(at_risk, names, label)
        if any(p.has(CUMULATIVE) for p in cells):
            self._check_cumulative(names, at_least, at_risk, percent_of)
        of = self._percent_of if percent_of is None else percent_of
        if not (of == KNOWN and not names and percent_of is None):
            of = self._check_base(records, of, names)
        else:
            of = WHOLE
        self._check_no_row(of, names, cells, where)
        step = Count(
            names, label, cells, where, of, dict(at_risk or {}), at_least, sort
        )
        return self._add(step)

    def _check_risk(
        self, at_risk: Mapping[str, Any], names: Sequence[str], label: str | None
    ) -> None:
        records = self._part.records
        need_dictionary(at_risk, "at_risk=", '{"Prostate cancer": {"sex": "M"}}')
        rows = [one.label for name in names for one in records.levels_of(name)]
        rows = rows or [str(label)]
        for row in at_risk:
            if row not in rows:
                raise InputError(
                    f"at_risk=: no row has the text {row!r}. "
                    + nearest(row, rows, "The rows are")
                )

    def _check_counted(self, p: Pattern) -> None:
        if p.call is not None:
            raise InputError(
                "add_count(): a function calculates with numbers, so it belongs to "
                ".add_summary()."
            )
        _add_rate.not_here(p, "add_count")
        names = {s.base for s in p.slots}
        if CUMULATIVE[0] in names and "percent" in names and "n" not in names:
            raise InputError(
                f"add_count(): {p.text!r} puts a cumulative count beside the "
                'percentage of one row. Write "cumulative n (cumulative %)".'
            )
        if names & {"missing", "missing percent"}:
            raise InputError(
                'add_count(): the row "Missing" comes by itself if the column has '
                f"empty values. For a numeric column write .add_summary(..., "
                f"stats={p.text!r})."
            )
        if other := sorted(names - {*COUNTED, *CUMULATIVE}):
            from .stat import numbers  # loads scipy, and only an error needs it

            said = f"{other[0]!r} in {p.text!r} is not a count."
            if all(x in numbers.WORDS or PERCENTILE.fullmatch(x) for x in other):
                said = (
                    f"{other[0]!r} is a statistic of numbers. Write "
                    f".add_summary(..., stats={p.text!r})."
                )
            raise InputError(
                f'add_count(): {said} Here you can write "n (%)", "n", "%", "events" '
                'or "% (ci)".'
            )

    def _check_cumulative(
        self, names: Sequence[str], at_least: Any, at_risk: Any, percent_of: str | None
    ) -> None:
        """Rows add up only if all of them print and have the same 100 %."""
        if not names:
            raise InputError(
                "add_count(): a cumulative number adds up the rows of a column, so "
                "name one."
            )
        if at_least is not None:
            raise InputError(
                "add_count(): a cumulative number needs all rows, and at_least= leaves "
                "some out."
            )
        of = percent_of or self._percent_of
        if at_risk or of == ACROSS or of == names[-1]:
            raise InputError(
                "add_count(): a cumulative number needs the same 100 % in all rows. "
                'Leave at_risk= out, and write percent_of="N" or "non-missing".'
            )

    @known_words
    def add_summary(
        self,
        *variables: str | Sequence[str],
        stats: Any = SUMMARY,
        where: Rules = None,
    ) -> Table:
        """Add statistics of numeric columns.

        Args:
            *variables: Numeric columns, for example ``"AGE"``. Each gets its own rows.
            stats: What to print: ``"mean (sd)"`` for one row, or a list for one row
                each. A dictionary has your own labels, and may hold a function:
                ``{"CV (%)": cv}``. For other statistics of another column, write
                another step. Default: n; mean (SD); median; min, max.
            where: Uses only these records in these rows.

        Returns:
            A new table with these rows.

        Raises:
            InputError: A column is not numeric, or a subject has several values where
                one is needed.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"arm": ["A", "A", "B"], "age": [61, 70, 58]})
            >>> table = ts.table(people, id="row", columns="arm")
            >>> table.add_summary("age", stats=["n", "mean (sd)"])
            ─────────────────────────────────
                            A           B
            age           (N=2)       (N=1)
            ─────────────────────────────────
            n           2            1
            Mean (SD)  65.5 (6.36)  58.0 (NE)
            ─────────────────────────────────
            Abbreviation: NE, not estimable.
        """
        names = self._variables(variables, "add_summary")
        if not names:
            raise InputError(
                'add_summary(): name a numeric column, .add_summary("age").'
            )
        records = self._part.records
        _check_labels(stats, names, "add_summary")
        cells = read_cells([*stats] if stats is SUMMARY else stats,
                           "add_summary(): stats=")  # fmt: skip
        for p in cells:
            _add_rate.not_here(p, "add_summary")
            if shares := {s.base for s in p.slots} & {"percent", "events"}:
                word = "%" if "percent" in shares else "events"
                raise InputError(
                    f"add_summary(): {word!r} in {p.text!r} counts subjects. Write "
                    f".add_count({names[0]!r}, stats={p.text!r})."
                )
        for name in names:
            records.floats(name, "add_summary()")
            if stats is not SUMMARY and records.origin(name).is_date(name):
                for p in cells:
                    if not fits_dates(p):
                        raise InputError(
                            f"add_summary(): {p.text!r} does not fit {name}, a column "
                            "of dates. Use n, mean, median, q1, q3, min and max."
                        )
        if where is not None:
            records.meets(where, "where=")
        return self._add(Summary(names, cells, where))

    @known_words
    def add_rate(
        self,
        *variables: str | Sequence[str],
        inside: Names = None,
        rows: Mapping[str, Mapping[str, Any]] | None = None,
        label: str | None = None,
        count: str | None = None,
        time: str | None = None,
        time_unit: str | None = None,
        until: str | None = None,
        per: str = "100 years",
        stats: Any = "rate (ci)",
        where: Rules = None,
        at_least: Any = None,
        sort: str | None = None,
    ) -> Table:
        """Add rates: subjects with an event, or all events, for the time at risk.

        The rows are those of `add_count`: one, or one for each value of a column.

        Args:
            *variables: Columns to count, for example ``"AEDECOD"``. Several stand below
                each other. Without a column, one row counts all records that meet
                ``where``.
            inside: The column in which this one stands, ``"AEBODSYS"``. A list has the
                outermost one first.
            rows: Several rows in one call, each with its text and its condition:
                ``{"Any event": {}, "Related": {"AEREL": "Y"}}``.
            label: Text of the row, ``"Any adverse event"``. With a column, it replaces
                the heading above its values.
            count: Needed. ``"subjects"`` counts each subject once, with the first
                event. ``"events"`` counts all events, also repeated ones.
            time: Needed. Column of the subject data with the time of each subject, for
                example ``"TRTDURD"``. Subjects without an event count with their time
                too.
            time_unit: Needed. What ``time`` counts: ``"hours"``, ``"days"``,
                ``"weeks"``, ``"months"`` or ``"years"``.
            until: Column of the events with their day, for example ``"ASTDY"``, in the
                same unit as ``time``. The time of a subject then ends at the first
                event of the row. An event after the end uses the whole time, and a note
                counts these events. Without ``until``, the whole time always counts.
            per: What the rate refers to: ``"100 years"``, ``"1000 days"``,
                ``"24 hours"``.
            stats: What stands in the cells: ``"rate (ci)"``, ``"n"``, ``"n (%)"``,
                ``"events"``, ``"years"`` for the time at risk, ``"at risk"`` for the
                subjects with a known time. A pattern has the decimals,
                ``"{rate:.1f}"``. The interval is the exact Poisson one. Others are
                ``"rate (90% byar ci)"``, ``"rate (log ci)"`` and
                ``"rate (normal ci)"``.
            where: Counts only these records in this row, ``{"AESER": "Y"}``.
            at_least: Prints only rows that reach this limit in at least one treatment:
                ``"5%"`` of the subjects, ``10`` subjects, or a function. It is no limit
                for the rate.
            sort: ``"frequency"`` for the row with the most subjects first, over all
                treatments, or the heading of one treatment. Classes that ``levels``
                puts in order keep it, and only the rows inside them are sorted.

        Returns:
            A new table with these rows. In ``.numbers``, ``count`` and ``out_of`` of a
            rate are its events and its time.

        Raises:
            InputError: ``count``, ``time`` or ``time_unit`` is missing, an event has no
                day, or its day is before the first dose.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"id": [1, 2, 3], "days": [200, 400, 300]})
            >>> events = pd.DataFrame({"id": [1, 1], "term": "Rash", "day": [50, 90]})
            >>> table = ts.subject_data(people, id="id").table(events)
            >>> table.add_rate(
            ...     "term", count="subjects", time="days", time_unit="days",
            ...     until="day", stats=["n", "years", "rate (ci)"],
            ... )
            ───────────────────────────────────────
                                      (N=3)
            ───────────────────────────────────────
            term
              Rash
                n               1
                Years           2.1
                Rate (95% CI)  48.70 (1.23, 271.34)
            ───────────────────────────────────────
            Rate = subjects with the event per 100 subject-years at risk. Time at
            risk ends at the first event.
            1 year = 365.25 days.
            95% CI for rates: Exact Poisson.
        """
        names = self._variables(variables, "add_rate")
        outer = self._variables([inside] if inside else [], "add_rate")
        records = self._part.records
        words = {
            "label": label, "count": count, "time": time, "time_unit": time_unit,
            "until": until, "per": per, "stats": stats, "where": where,
            "at_least": at_least, "sort": sort,
        }  # fmt: skip
        if calls := several(records, names, outer, rows, words, "add_rate"):
            return self._in_turn("add_rate", calls)
        names = (*outer, *names)
        if not names and label is None:
            raise InputError(
                'add_rate(): name a column to count, .add_rate("term", ...), or write '
                'the text of one row: .add_rate(label="Any adverse event", ...).'
            )
        if not names and where is None and records.own and records.kept.all():
            raise InputError(
                "add_rate(): this table has no events, so every subject would count as "
                "one. Give the events to the table, .table(events), or say who has "
                'one: where={"event": 1}.'
            )
        _check_limit(names, at_least, sort, "add_rate")
        clock = _add_rate.read_clock(records, count, time, time_unit, until, per)
        _check_labels(stats, names, "add_rate")
        cells = read_cells(stats, "add_rate(): stats=", "rate")
        _add_rate.check_cells(cells)
        if where is not None:
            records.meets(where, "where=")
        for name in names:
            records.levels_of(name, "add_rate()")
        of = self._percent_of
        shares = at_least is not None or any(p.has(["percent"]) for p in cells)
        if not shares or (of == KNOWN and not names):
            of = WHOLE
        self._check_no_row(of, names, cells, where)
        return self._add(
            _add_rate.Rate(
                names, label, cells, where, self._check_base(records, of, names),
                at_least=at_least, sort=sort, counted=str(count), clock=clock,
            )
        )  # fmt: skip

    @known_words
    def add_numbers(
        self,
        frame: IntoDataFrame,
        *,
        rows: Names = None,
        columns: Names = None,
        stats: Any = None,
    ) -> Table:
        """Add numbers that somebody else calculated, for example with SAS.

        Nothing is calculated, only the decimals change. A note and ``.numbers`` say
        that these rows were brought in.

        Args:
            frame: Data frame with one row for each cell of the table, and a column for
                each number. If the table has pages, sections or subgroups, it needs
                their columns too, with the same names. The rows for all subjects have
                an empty subgroup.
            rows: Column with the text of the rows, ``"label"``. Of two columns,
                ``["class", "term"]``, the second stands inside the first.
            columns: Column that says in which column of the table a number stands,
                ``"TRT01A"``. Not needed if it has the same name as in the table.
            stats: What stands in a cell, with your columns in braces:
                ``"{mean:.1f} ({sd:.2f})"``. A list has one row for each text, and a
                dictionary your labels: ``{"Mean (SD)": "{mean:.1f} ({sd:.2f})"}``.

        Returns:
            A new table with these rows, in the order of the frame. A cell without a row
            in the frame stays empty, and a missing number prints NE.

        Raises:
            InputError: The frame does not have a page column of the table, two of its
                rows belong to one cell, or a row has no place in the table.

        Examples:
            Beside rows that are calculated here:

            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"arm": ["A", "A", "B"], "age": [61, 70, 58]})
            >>> own = pd.DataFrame({"label": "AUC", "arm": ["A", "B"], "auc": [9.6, 7]})
            >>> table = ts.table(people, id="row", columns="arm")
            >>> table.add_summary("age", stats="mean").add_numbers(
            ...     own, rows="label", columns="arm", stats="{auc:.1f}"
            ... )
            ───────────────────────
                         A      B
                       (N=2)  (N=1)
            ───────────────────────
            age, mean  65.5   58.0
            AUC         9.6    7.0
            ───────────────────────
            Calculated outside this table: AUC.

            Alone, in a table without data:

            >>> ts.table().add_numbers(
            ...     own, rows="label", columns="arm", stats="{auc:.1f}"
            ... )
            ─────────────
                  A    B
            ─────────────
            AUC  9.6  7.0
            ─────────────
            All numbers were calculated outside this table.
        """
        try:
            data = Data(frame)
        except InputError as error:
            raise InputError(f"add_numbers(): {error}") from None
        data.finished = True
        if not data.count:
            raise InputError("add_numbers(): your data frame has no rows.")
        inside = _tuple(rows, "add_numbers(): rows=")
        if not inside:
            raise InputError(
                "add_numbers(): name the column with the text of the rows, "
                f'rows="{data.names[0]}".'
            )
        for name in inside:
            data.need(name, "add_numbers(): rows=")
        table = self._for_numbers(data, _tuple(columns, "add_numbers(): columns="))
        asked = table._asked
        _add_numbers.check_places(data, {
            "pages": asked.pages, "sections": table._part.sections,
            "subgroups": asked.subgroups,
        })  # fmt: skip
        dims = [name for name in asked.columns if name not in WORDS]
        across = _add_numbers.read_columns(data, columns, dims)
        cells = _add_numbers.read_stats(stats, data)
        return table._add(_add_numbers.Numbers(data, inside, across, cells))

    def _for_numbers(self, data: Data, columns: tuple[str, ...]) -> Table:
        """The table that gets these finished numbers."""
        return self

    @known_words
    def add_survival(
        self,
        *,
        time: str | None = None,
        time_unit: str | None = None,
        show_in: str | None = None,
        event: Rules = None,
        at: float | Sequence[float] | str | None = None,
        stats: Any = None,
    ) -> Table:
        """Add the time to an event, with the Kaplan-Meier method.

        Args:
            time: Column with the time to the event, or to the last contact of a subject
                without the event. Each subject has one.
            time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``,
                ``"months"`` or ``"years"``. Any other text prints as it stands.
            show_in: Unit that prints, if it is another one. A month has 365.25 / 12
                days.
            event: What means that it happened: ``{"CNSR": 0}`` or ``{"died": 1}``. All
                other subjects are censored.
            at: Times with a row of their own, ``[6, 12]`` or ``"every 6"``, in the unit
                that prints.
            stats: The rows: ``"events (%)"``, ``"censored (%)"``, ``"median (ci)"``,
                ``"q1, q3"``, ``"min, max"``, ``"follow-up"``,
                ``"mean time to 12 (ci)"``, and at each time ``"event-free (ci)"``,
                ``"at risk"`` and ``"cumulative events"``. Default: the first four, and
                event-free if there are times.

        Returns:
            A new table with these rows. NE stands for a time that is not reached, and
            for a percentage after the last follow-up.

        Raises:
            InputError: A word is missing or wrong, a time is negative, or a subject has
                several times in one column.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> days = [61, 122, 152, 274]
            >>> data = pd.DataFrame({"days": days, "died": [1, 1, 0, 1]})
            >>> ts.table(data, id="row", labels={"days": "Survival"}).add_survival(
            ...     time="days", time_unit="days", show_in="months", event={"died": 1},
            ...     at=6, stats=["events (%)", "median", "event-free"],
            ... )
            ───────────────────────────
                                (N=4)
            ───────────────────────────
            Events, n (%)      3 (75.0)
            <BLANKLINE>
            Survival, months
              Median           6.505
            <BLANKLINE>
            Event-free, %
              At 6 months     50.0
            ───────────────────────────
            Kaplan-Meier estimates.
            1 month = 30.4375 days.
        """
        step = read_survival(
            self._part.records, time, time_unit, show_in, event, at, stats
        )
        return self._add(step)

    @known_words
    def add_model(
        self,
        kind: str,
        *,
        value: Names = None,
        time: str | None = None,
        event: Rules = None,
        predictors: str | Sequence[str] = (),
        separate: bool = False,
        classes: Names = None,
        reference: Rules = None,
        show: Names = None,
        log: bool = False,
        label: str | None = None,
        stats: Any = None,
        options: Rules = None,
    ) -> Table:
        """Add a regression model: one row for each number, or for each class.

        The columns are the estimates, not the treatments. So a table with a model holds
        only models. Sections and pages have one model for each value.

        Args:
            kind: ``"linear"``, ``"logistic"``, ``"ordinal"``, ``"poisson"``,
                ``"negative binomial"``, ``"cox"``, or ``"mmrm"`` for all visits of a
                subject.
            value: Column with the outcome, if it is a number or an ordered class. A
                list, ``["AUC", "CMAX"]``, prints one model for each outcome.
            time: Column with the time to the event, for ``"cox"``, or with the visit,
                for ``"mmrm"``.
            event: What means that it happened, for ``"logistic"`` and ``"cox"``:
                ``{"died": 1}``.
            predictors: All columns of the model. ``"ARM*AVISIT"`` adds both and their
                interaction. For the effect of 10 years divide the column by 10 first.
            separate: Puts each predictor into its own model, for the results without
                adjustment. By default one model has all predictors together.
            classes: The predictors that are classes, as in the CLASS statement of SAS.
                All others are numbers. ``[]`` says that there is none.
            reference: The class that the others are compared with,
                ``{"ARM": "Placebo"}``. Needed for each class whose estimate prints.
            show: The predictors that print. The others stay in the model, and a note
                names them. Default: all.
            log: Takes the logarithm of ``value``. A class then prints the ratio of
                geometric means, and a table with numbers only their slopes.
            label: Replaces the name of the predictor above the rows. An empty text
                leaves this row out.
            stats: The columns: ``"n"``, ``"events (%)"``, ``"estimate (ci)"``,
                ``"estimate (se)"``, ``"mean (90% ci)"`` for the adjusted mean of each
                class, and ``"p-value"``. Default: n, events, estimate and p-value.
            options: What the analysis plan fixes, by kind:

                - linear: ``weights``
                - logistic: ``method``, ``ci``, ``test``, ``weights``
                - ordinal: ``ci``, ``test``
                - poisson: ``exposure``, ``scale``, ``test``, ``weights``
                - negative binomial: ``exposure``, ``test``, ``weights``
                - cox: ``strata``, ``ties``, ``ci``, ``test``, ``robust``
                - mmrm: ``covariance``, ``df``, ``weights``

        Returns:
            A new table with these rows.

        Raises:
            InputError: A word is missing or does not fit the kind, nobody says whether
                a column with few whole numbers is a class, or a subject has several
                records.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> data = pd.DataFrame({
            ...     "arm": ["A", "A", "A", "B", "B", "B"],
            ...     "age": [51, 62, 70, 55, 63, 74], "change": [2, 5, 6, 7, 9, 13],
            ... })
            >>> ts.table(data, id="row").add_model(
            ...     "linear", value="change", predictors=["arm", "age"],
            ...     classes=["arm"], reference={"arm": "A"},
            ...     stats=["n", "estimate (ci)", "p-value"],
            ... )
            ────────────────────────────────────
                 n  Difference (95% CI)  p-value
            ────────────────────────────────────
            arm
              A  3  reference
              B  3  4.5 (2.7, 6.4)        0.004
            <BLANKLINE>
            age  6  0.27 (0.15, 0.38)     0.005
            ────────────────────────────────────
            age is a number in the model: the estimate belongs to an increase of
            1.
            Linear model, type 3 F tests, t confidence limits.
        """
        table = self
        for step in read_models(
            self._part.records, kind, separate, value=value, time=time, event=event,
            predictors=predictors, classes=classes, reference=reference, show=show,
            log=log, label=label, stats=stats, options=options,
        ):  # fmt: skip
            table = table._add(step)
        return table

    @known_words
    def add_part(
        self,
        heading: str,
        *,
        data: IntoDataFrame | None = None,
        id: str | None = None,
        where: Rules = None,
        sections: Names = None,
        per_subject: Rules = None,
    ) -> Table:
        """Start a part of the table with its own heading.

        The next steps add their rows to it.

        Args:
            heading: Text above the rows, ``"Safety"``. ``""`` prints no heading.
            data: Other records for this part, such as the adverse events. It starts
                without the filter of the table. By default the part uses the records
                and the filter of the table.
            id: What this part counts, if it is not the subjects: the column with the
                number of the event, ``"AESEQ"``, or ``"row"`` if each row is one event.
                The numbers may start again with 1 for each subject.
                100 % are the events then, and the heading of the part prints their
                number. The treatment comes from the subject data.
            where: Uses only these records in this part. With ``id=`` it chooses the
                events that are 100 %.
            sections: Columns with a heading for each value inside this part.
            per_subject: One value for each subject in this part: see `ts.table`.

        Returns:
            A new table with this part.

        Raises:
            InputError: The data have the column of the filter of the table, and nobody
                says whether it applies here too. Or two subjects have an event with the
                same ``id``.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"id": [1, 2], "age": [61, 70]})
            >>> events = pd.DataFrame({"id": [1, 1], "term": ["Rash", "Ache"]})
            >>> study = ts.subject_data(people, id="id")
            >>> table = study.table().add_part("Baseline").add_summary("age", stats="n")
            >>> table.add_part("Safety", data=events).add_count(label="Any event")
            ────────────────────────────
                                 (N=2)
            ────────────────────────────
            Baseline
              age, n            2
            <BLANKLINE>
            Safety
              Any event, n (%)  1 (50.0)
            ────────────────────────────

            A part that counts events, and not subjects:

            >>> table = study.table(events).add_part("Subjects").add_count(label="Any")
            >>> table.add_part("Events", id="row").add_count(
            ...     label="Rash", where={"term": "Rash"})
            ────────────────
                     (N=2)
                     n (%)
            ────────────────
            Subjects
              Any   1 (50.0)
            <BLANKLINE>
            Events   (N=2)
              Rash  1 (50.0)
            ────────────────
        """
        if not isinstance(heading, str):
            raise InputError('add_part(): write a heading, .add_part("Safety").')
        if id is not None and not heading.strip():
            raise InputError(
                "add_part(): with id= the part has its own 100 %, and this N stands "
                'beside the heading. Write one, .add_part("Events", id=...).'
            )
        own = None if data is None else Data(data)
        rules = dict(self._where or {})
        if own is not None:
            if where is None and (both := [n for n in rules if n in own.names]):
                name = both[0]
                raise InputError(
                    f"add_part({heading!r}): the table has the filter {name}, and "
                    f"these data have the column too, but a part with its own data "
                    f"starts without a filter. Write where={{{name!r}: "
                    f"{rules[name]!r}}} to use it here, or where={{}} to count all."
                )
            rules = {}
        source = self._data if own is None else own
        if id is not None:
            records = self._events(heading, source, id, rules, where, per_subject)
        else:
            records = Records(
                self._people, source, where=rules, also=where,
                per_subject=self._per_subject if per_subject is None and own is None
                else per_subject, **self._words,
            )  # fmt: skip
        first = self._parts[0]
        inside = _tuple(sections, "sections=")
        if sections is None:
            inside = first.sections
        for name in inside:
            if not records.has(name) and sections is None:
                raise InputError(
                    f"add_part({heading!r}): the table has sections of {name}, and "
                    "these data have no such column. Write sections=[] for a part "
                    "without them."
                )
            records.need(name, "sections=")
        for word, places in (("pages=", self._asked.pages),
                             ("columns=", self._asked.columns)):  # fmt: skip
            for name in places:
                if name not in WORDS and not records.has(name):
                    raise InputError(
                        f"{word} the data of the part {heading!r} have no column "
                        f"{name}, so nobody knows where its rows belong. Add the "
                        "column, or make a table of its own."
                    )
        parts = self._parts
        if (
            id is None and len(parts) == 1
            and parts[0].heading is None and not parts[0].steps
        ):  # fmt: skip
            parts = ()
        part = Part(heading, records, inside, own_unit=id is not None)
        return self._with(_parts=(*parts, part))

    def _events(
        self, heading: str, data: Data | None, id: str, rules: Rules, where: Rules,
        per_subject: Rules,
    ) -> Records:  # fmt: skip
        """The records of a part that counts something else than the subjects."""
        step, study = f"add_part({heading!r})", self._people
        if data is None or study.id is None:
            what = "data= with the events" if data is None else "the subjects"
            more = "" if data is None else ', with a column in id= and not "row"'
            raise InputError(f"{step}: id= needs {what}{more}.")
        person = person_column(data, id)
        if person is not None:
            data.need(person, f"{step}: id=")
        records = Records(study, data, **self._words)
        for name in (*study.by, *self._asked.columns, *self._asked.pages):
            if name not in WORDS and records.has(name):
                records.codes(name, step)  # stops if the two files disagree
        events = Data(records.with_subjects(), {**study.table.labels, **data.labels})
        people = People(events, id=person, where=rules, also=where)
        people.by = study.by
        if person is not None:
            codes, values = events.codes(person)
            subject = events.codes(str(study.id))[0]
            pairs = np.unique(np.stack([codes, subject]), axis=1)
            often = np.bincount(pairs[0])
            if (often > 1).any() and pairs.shape[1] == events.count:
                # 1, 2, 3 for each subject again: each row is one event.
                people = People(events, where=rules, also=where)
                people.by = study.by
            elif (often > 1).any():
                worst = int(often.argmax())
                raise InputError(
                    f"{step}: id= {person} {text_of(values[worst])} belongs to "
                    f"{often[worst]} subjects, so it is no number of one event. If "
                    'each row is one event, write id="row".'
                )
        out = Records(people, None, per_subject=per_subject, **self._words)
        out.where, out.also = dict(rules or {}), dict(where or {})
        out.own_unit = True
        return out

    # ---- columns

    @known_words
    def add_comparison(
        self,
        *comparisons: str | Sequence[str],
        to: str | None = None,
        groups: Names = None,
        tests: Any = None,
        covariates: Names = None,
        strata: Names = None,
        correct_for: str | None = None,
        each: str | None = None,
    ) -> Table:
        """Compare the treatments: differences, ratios and p-values in new columns.

        It holds for all rows of the table, also for those that you add later. Times to
        an event are compared in rows below them. Each page, section and subgroup has
        its own comparison. A total takes no part.

        Args:
            *comparisons: What to show, one column each.

                - ``"difference (ci)"``: of means, medians, percentages or rates, as
                  the row needs it.
                - ``"p-value"``: the test is named below the table.
                - ``"risk ratio (ci)"``, ``"odds ratio (ci)"``, ``"mean ratio (ci)"``,
                  ``"rate ratio (ci)"``, ``"standardized difference"``.
                - ``"hazard ratio (ci)"``, ``"difference at 12 (ci)"``.
                - ``"adjusted mean (se)"``: a row with the means of the model.
                - ``"interaction p-value"``: does the effect depend on the subgroup?

                Another interval stands in the word: ``"difference (90% wald ci)"``.
            to: The treatment that is subtracted, ``"Placebo"``. Without it, a p-value
                compares all treatments at once, and a difference stops.
            groups: Compares only these treatments.
            tests: Another test for the p-value: ``"fisher"``, ``"wilcoxon"``,
                ``"anova"``, or one for each column, ``{"AGE": "wilcoxon"}``.
                ``{"SEX": False}`` leaves out the p-value of a column. A function
                gets the values of each treatment and returns the p-value.

                With ``to``, or with two treatments in the table, a p-value compares
                two treatments, else all at once. ``"wilcoxon"`` and
                ``"kruskal-wallis"`` both run the Wilcoxon rank sum test for two
                treatments and the Kruskal-Wallis test for more. ``"t test"`` runs the
                analysis of variance for more than two. The note names the test that
                ran.

                Rates have the exact Poisson test, twice the smaller tail;
                ``poisson.test`` of R adds up probabilities instead, as
                ``"rate ratio (exact by likelihood ci)"`` does.

                Treatments of the same subjects need ``"paired t test"``,
                ``"signed rank"`` or ``"mcnemar"``, with ``each="variable"`` for more
                than two values the test of Bowker.
            covariates: Columns of a linear model for means, ``["BASE"]``, of a logistic
                model for an odds ratio, or of a Cox model.
            strata: Columns whose values are compared each for itself and then put
                together: Cochran-Mantel-Haenszel, stratified log-rank test.
            correct_for: Correction of the p-values if several treatments are compared
                with one: ``"bonferroni"``, ``"holm"``, ``"hochberg"``, ``"hommel"``,
                ``"sidak"``, ``"fdr"`` (Benjamini-Hochberg), ``"by"``
                (Benjamini-Yekutieli), or ``"dunnett"`` for means. It covers the
                treatments of one row.
            each: One p-value for each ``"row"``, or one for all values of a
                ``"variable"``. By default a column of the subject data gets one, and
                each adverse event its own. ``"row means"`` and the rank tests of
                ordered categories always give one for the whole column.

        Returns:
            A new table with these columns.

        Raises:
            InputError: A difference without ``to``, treatments that do not stand in the
                columns, or a word that fits no row.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({
            ...     "arm": ["Drug"] * 4 + ["Placebo"] * 4,
            ...     "age": [61, 70, 58, 66, 52, 49, 60, 55],
            ... })
            >>> table = ts.table(people, id="row", columns="arm")
            >>> table = table.add_summary("age", stats="mean (sd)")
            >>> table.add_comparison("difference (ci)", "p-value", to="Placebo")
            ───────────────────────────────────────────────────────
                    Drug        Placebo         Drug
                    (N=4)        (N=4)      minus Placebo
                  Mean (SD)    Mean (SD)      (95% CI)      p-value
            ───────────────────────────────────────────────────────
            age  63.8 (5.32)  54.0 (4.69)  9.8 (1.0, 18.5)   0.034
            ───────────────────────────────────────────────────────
            Difference in means: t interval, unequal variances.
            p-value: Welch t test.
        """
        records = self._parts[0].records
        said = {
            "to": to, "groups": groups, "tests": tests, "covariates": covariates,
            "strata": strata, "correct_for": correct_for, "each": each,
        }  # fmt: skip
        step = read_comparison(
            comparisons, records, self._asked, self._parts[0].sections,
            self._people.by, said,
        )  # fmt: skip
        return self._with(_beside=(*self._beside, step))

    # ---- the look

    def _add_look(
        self, name: str, args: tuple[Any, ...], words: dict[str, Any]
    ) -> Table:
        """A step of `tabreport`. No number is calculated again for it."""
        if name == "title":
            pages = dict.fromkeys(self._asked.pages, "")
            for line in args:
                _filled(line, pages, set(), "title()")
        shown = (*self._shown, (name, args, words))
        out = self._with(_shown=shown)
        if out._mark == self._mark:
            out._pages = self._pages
        return out

    @wraps(LookSteps.title)
    def title(self, *lines: Any, **look: Any) -> Table:
        both = [one if isinstance(one, list | tuple) else [one] for one in lines]
        return super().title(*(line for one in both for line in one), **look)

    def pipe(self, function: Callable[..., Any], *args: Any, **words: Any) -> Any:
        """Apply your own function to the table, within the chain.

        ``table.pipe(house_style, 9)`` is the same as ``house_style(table, 9)``. Use it
        for steps that several tables share.

        Args:
            function: It gets the table first, and returns a table.
            *args: What else it gets.
            **words: The same, by name.

        Returns:
            What the function returns.

        Raises:
            InputError: The function returns nothing.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"arm": ["A", "A", "B"], "age": [61, 70, 58]})
            >>> def our_ages(table, digits):
            ...     return table.add_summary("age", stats="mean").precision(digits)
            >>> ts.table(people, id="row", columns="arm").pipe(our_ages, ".2f")
            ─────────────────
                   A      B
                 (N=2)  (N=1)
                 Mean   Mean
            ─────────────────
            age  65.50  58.00
            ─────────────────
        """
        if not callable(function):
            raise InputError(
                f"pipe(): write a function, .pipe(house_style), not {function!r}."
            )
        out = function(self, *args, **words)
        if out is None:
            raise InputError(
                "pipe(): the function must return a table, not a NoneType. Write "
                "return in front of its last line."
            )
        return out

    @known_words
    def __tabreport__(self, decimal_mark: str | None = None) -> dict[str, Any]:
        """The table for `tabreport`: ``tr.Report(table)``."""
        if decimal_mark not in (None, self._mark):
            return self._with(_other_mark=decimal_mark).__tabreport__()
        first, sections = self._parts[0].records, [p.sections for p in self._parts]
        names = {*self._asked.pages, *(name for one in sections for name in one)}
        labels = {name: first.label(name) for name in names}
        called = [self._names_of(page) for page in self._result]
        return told(
            self._result, called, sections, labels, self._native, self._shown,
            self._n_alone, self._missing, self._mark,
        )  # fmt: skip

    @property
    def _mark(self) -> str:
        """The decimal mark of the numbers, by the last step that says one."""
        steps = [Said(*one) for one in self._shown]
        return self._other_mark or decimal_mark(steps) or "."

    @property
    def _in_words(self) -> Say:
        """Gives our words, such as "97.5% CI", as they are printed."""
        if self._mark == ".":
            return as_it_is
        return in_words(page.board for page in self._result)

    def _missing(self, name: str) -> str:
        """The text that the missing values of a column have in this table."""
        records = [part.records for part in self._parts if part.records.has(name)]
        return records[0].missing(name) if records else ""

    @property
    def _n_alone(self) -> str:
        """N where no heading has a text: ``"N=254"``, or as the user writes it."""
        text = "N={n}"
        for name, _, words in self._shown:
            if name == "column_headings" and words.get("columns") is None:
                text = words.get("n_text") or text
                text = "" if words.get("n") is False else text
        return text

    def precision(  # type: ignore[override]  # decimals are set before the report
        self, format: str | None = None, *, rows: Any = None, **statistics: str
    ) -> Table:
        """Set the number of decimals.

        The most exact word wins, in any order of the steps: decimals in ``stats=``,
        ``"{mean:.1f}"``, then a step with ``rows=``, then one statistic, ``mean=``,
        then ``format``. Of two equal steps the last one wins.

        Args:
            format: The format of all statistics that come from your numbers, such as
                means and medians: ``".1f"`` for one decimal, ``",.1f"`` to separate
                the thousands as well, ``".3g"`` for three significant figures.
            rows: Only these rows: the printed label, also with what stands above it,
                ``"Week 8 > Rash"``, or a dictionary with a column and its values,
                ``{"PARAM": "Creatinine"}``.
            **statistics: The format of one statistic, ``mean=".2f"``. In a name with a
                space write ``_``: ``geometric_mean=".3g"``.

        Returns:
            A new table with these decimals.

        Raises:
            InputError: There is no such statistic, or the step changes nothing in the
                whole table, for example because all its decimals stand in ``stats=``.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"arm": ["A", "A", "B"], "age": [61, 70, 58]})
            >>> table = ts.table(people, id="row", columns="arm")
            >>> table.add_summary("age", stats="mean").precision(mean=".2f")
            ─────────────────
                   A      B
                 (N=2)  (N=1)
                 Mean   Mean
            ─────────────────
            age  65.50  58.00
            ─────────────────
        """
        steps, named = [], {}
        if format is not None:
            _check_format("", format)
            steps.append(Step(format, rows is not None))
        for word, text in statistics.items():
            name = by_keyword(word)
            if not is_statistic(name):
                self._no_statistic(word, text)
            _check_format(f"{word}=", text)
            check_fits(name, text)
            named[name] = text
        if named:
            steps.append(Step(named, rows is not None))
        if not steps:
            raise InputError('precision(): write a format, .precision(mean=".2f").')
        if rows is not None:
            return self._with(_by_row=(*self._by_row, (rows, tuple(steps))))
        return self._with(_look=Look((*self._look.steps, *steps)))

    def _no_statistic(self, word: str, text: Any) -> NoReturn:
        """``.precision(AGE=".2f")``: a column stands in ``rows=``."""
        if any(part.records.has(word) for part in self._parts):
            raise InputError(
                f"precision(): {word} is a column, not a statistic. Write "
                f'.precision("{text}", rows="{word}").'
            )
        raise InputError(
            f"precision(): there is no statistic {word!r}. "
            + nearest(by_keyword(word), DECIMAL_NAMES, "The statistics are")
        )

    # ---- output

    @property
    def _result(self) -> list[Page]:
        try:
            with warn_once(self._heard):
                return self._calculated()
        except AttributeError as error:  # Python would only say "_result"
            raise RuntimeError(f"The table could not be calculated: {error}") from error

    def _calculated(self) -> list[Page]:
        if self._pages is None:
            parts = tuple(p for p in self._parts if p.steps or p.heading is not None)
            self._check_levels()
            said = (
                self._asked, parts or self._parts, self._look, self._by_row,
                self._beside, self._parts[0].records if self._parts else None,
            )  # fmt: skip
            table = Arranged(*said, mark=self._mark)
            pages = table.pages()
            empty = table.empty_columns(pages)
            # A single row needs its name if another page has another one.
            may_fold = len(table.folded) < 2
            if empty or not may_fold:
                pages = Arranged(*said, empty, may_fold, self._mark).pages()
            self._pages = pages
        return self._pages

    def _check_levels(self) -> None:
        """A part can have the column too, so nobody knows before the last step."""
        records = [part.records for part in self._parts]
        for name in self._words.get("levels") or {}:
            if not any(one.has(name) for one in records):
                records[0].need(name, "levels=")

    @property
    def pages(self) -> list[PageView]:
        """Every page of the table: its label, columns, rows and notes, as text."""
        return [PageView(one, self) for one in self._result]

    def explain(self, row: str, column: str | None = None) -> Explanation:
        """Say where one cell comes from.

        Args:
            row: The text of the row. If several rows have it, write what stands above
                it too: ``"Week 8 > Rash"``, and first the page: ``"Sex: F > Rash"``.
                A heading between them can be left out.
            column: The heading, ``"Drug"`` or ``"Drug > Grade 1"``, of a comparison
                ``"Drug minus Placebo"`` or the words that print,
                ``"Risk ratio Drug / Placebo"``. After ``.column_headings()`` or
                ``.texts()``, write what prints, or the heading from before. Not needed
                in a table with one column.

        Returns:
            Who is counted, what 100 % is, and the numbers that are not rounded. Its
            ``.records`` are the rows of your data that the cell uses.

        Raises:
            InputError: There is no such row or column, or there are several.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"arm": ["A", "A", "B"], "sex": ["F", "M", "F"]})
            >>> table = ts.table(people, id="row", columns="arm").add_count("sex")
            >>> table.explain("F", "A")
            F | A: 1 (50.0)
            Counts 1 record: arm: A; sex: F.
            100 % is 2 records: all records of this column and page.
            n = 1
            percent = 50
        """
        row = re.sub(r" \(N=\d+\)(?= > )", "", row)  # as the label of a page prints
        return explain(self._boards, row, column, self._shown, self._in_words)

    @property
    def _boards(self) -> list[tuple[list[str], Board]]:
        """The names of each page, and its table."""
        return [(self._names_of(page), page.board) for page in self._result]

    @property
    def numbers(self) -> Any:
        """All numbers of the table, not rounded, one in each row of a data frame."""
        columns: dict[str, list[Any]] = {"page": []}
        columns |= {name: [] for name in NUMBER_COLUMNS}
        pages = with_rows(self._boards, self._shown, self._in_words)
        for page, numbers in zip(self._result, pages, strict=True):
            for one in numbers:
                columns["page"].append(page.label() or "")
                for name in NUMBER_COLUMNS:
                    value = one.get(name)
                    number = name in ("value", "count", "out_of", "confidence")
                    empty = float("nan") if number else ""
                    columns[name].append(
                        empty if value is None else float(value) if number else value
                    )
        return self._native(columns)

    def _native(self, columns: dict[str, list[Any]], _: Any = None) -> Any:
        own = nw.get_native_namespace(self._people.table.frame)
        return nw.from_dict(columns, backend=own).to_native()

    def _lines(self, page: Page) -> tuple[list[str], set[str]]:
        """The title with the values of the page, and the columns that it names."""
        used: set[str] = set()
        return [_filled(x, page.values, used, "title()") for x in self._title()], used

    def _names_of(self, page: Page) -> list[str]:
        """The whole name of a page, and the one that prints below the title."""
        both = (page.label(), page.label(self._lines(page)[1]))
        return [*dict.fromkeys(filter(None, both))]

    def _title(self) -> tuple[str, ...]:
        lines = [args for name, args, _ in self._shown if name == "title" and args]
        return lines[-1] if lines else ()

    def __getattr__(self, name: str) -> Any:
        if name.startswith("_"):
            raise AttributeError(name)
        if hasattr(type(self), name):  # a fault inside a property: show that one
            return object.__getattribute__(self, name)
        if name in _OTHER_STEPS:
            raise NoStepError(f"There is no .{name}. Write {_OTHER_STEPS[name]}.")
        known = [n for n in dir(type(self)) if not n.startswith("_")]
        raise NoStepError(
            f"There is no .{name}. {nearest(name, known, 'The steps are')}"
        )


class PageView:
    """One page as text, for tests and programs."""

    def __init__(self, page: Page, table: Table) -> None:
        board = page.board
        self.label = page.label(table._lines(page)[1], sized=True)
        self.columns = [
            (*c.spanners, "\n".join(filter(None, (c.label, _size(board, c)))))
            for c in board.columns
        ]
        keys = [c.key for c in board.columns]
        self.rows = [(r.label, [r.cells.get(k, "") for k in keys]) for r in board.rows]
        self.notes = board.all_notes


def _check_labels(stats: Any, names: Sequence[str], step: str) -> None:
    """A key of ``stats=`` is the label of a row. Statistics by column need steps."""
    if not isinstance(stats, Mapping) or not (own := [k for k in stats if k in names]):
        return
    more = ", ..." if step == "add_rate" else ""
    right = "".join(
        f'.{step}("{k}", stats="{stats[k]}"{more})'
        for k in own
        if isinstance(stats[k], str)
    )
    right = right or f'.{step}("{own[0]}", stats=...)'
    raise InputError(
        f"{step}(): in a dictionary for stats= the key is the label of a row, and "
        f"{own[0]!r} is a column. Write one step for each column: {right}."
    )


def _check_limit(names: Sequence[str], at_least: Any, sort: Any, step: str) -> None:
    if not names and (at_least is not None or sort is not None):
        raise InputError(
            f"{step}(): at_least= and sort= choose and order the values of a "
            "column, so name one."
        )
    if at_least is not None and not callable(at_least):
        least_of(at_least)


def _check_format(word: str, text: Any) -> None:
    """``word``: the statistic with its ``=``, or nothing for all of them."""
    if is_precision(text):
        return
    if isinstance(text, int) and not isinstance(text, bool) and text >= 0:
        raise InputError(
            f"precision(): {word}{text} is no format. For {many(text, 'decimal')} "
            f'write .precision({word}".{text}f").'
        )
    raise InputError(
        f"precision(): {word}{text!r} is no format. Write for example "
        f'.precision({word}".1f") for one decimal, or ".3g" for three significant '
        "figures."
    )


def _check_known(records: Records, name: str) -> None:
    """A class with empty values has no percentage of those with a value."""
    if mixed := records.mixes_empty(name):
        raise InputError(
            f'percent_of=: "{KNOWN}" leaves the empty values of {name} out of 100 %, '
            f"and {mixed!r} counts them. Leave them out there too, "
            f'levels={{{name!r}: {{{mixed!r}: ["!=A", "not missing"]}}}}, or write '
            'percent_of="N".'
        )


def _size(board: Any, column: Any) -> str:
    if column.count is None:
        return ""
    return str(board.count_text.replace("{n}", str(column.count)))


def _filled(text: str, values: Mapping[str, str], used: set[str], word: str) -> str:
    """``"Events, {SEX}"`` with the value of the page."""

    def change(found: re.Match[str]) -> str:
        name = found[1]
        if name in ("page", "pages") and name not in values:
            raise InputError(
                f"{word}: the page number stands in the header or footer of the page: "
                '.page_header(right="Page {page} of {pages}").'
            )
        if not values:
            raise InputError(
                f"{word}: {{{name}}} stands for the value of a page, and this table "
                f"has no pages=. Write pages={name!r} in table(), or leave it out."
            )
        if name not in values:
            raise InputError(
                f"{word}: {{{name}}} in {text!r} is no column of pages=. "
                + nearest(name, values, "The columns are")
            )
        used.add(name)
        return values[name]

    names = [r"\w+", *map(re.escape, sorted(values, key=len, reverse=True))]
    return re.sub(rf"\{{({'|'.join(names[::-1])})\}}", change, text)


# ---- the way in

LEVELS = '{"sex": {"Women": "F", "Men": "M"}}'
LABELS = '{"age": "Age (years)"}'


def person_column(data: Data, id: str) -> str | None:
    """``id="row"``: each row is one person, so no column says who."""
    return None if id == "row" and "row" not in data.names else id


def new_table(
    people: People, data: IntoDataFrame | None, words: Mapping[str, Any],
    levels: Mapping[str, Any], labels: Mapping[str, str], crossover: bool = False,
    is_study: bool = True, usual: Mapping[str, Any] | None = None,
) -> Table:  # fmt: skip
    """The table without rows. ``words`` are those of ``table()``.

    ``usual``: the levels of the subject data.
    """
    need_dictionary(words["per_subject"], "per_subject=", '{"grade": "highest"}')
    pages = _tuple(words["pages"], "pages=")
    sections = _tuple(words["sections"], "sections=")
    said = words["columns"]
    if said is None:
        used = {*pages, *sections, *_tuple(words["subgroups"], "subgroups=")}
        columns = tuple(name for name in people.by if name not in used)
    else:
        columns = () if said is False else _tuple(said, "columns=")
    total = words["total"]
    if not isinstance(total, bool | str) or total == "":
        raise InputError(
            f'total=: write a heading, total="All subjects", not {total!r}.'
        )
    label = ("Total" if total is True else total) or None
    own = {
        "levels": levels, "labels": labels, "crossover": crossover, "usual": usual
    }  # fmt: skip
    whose = None
    if label is not None:
        places = [n for n in (*columns, *pages) if n not in WORDS]
        treatment = [n for n in people.by if n in places]
        first = [n for n in columns if n in people.table.names]
        whose = next(iter([*treatment, *first]), None)
        if whose is None:
            raise InputError(
                "total= adds all subjects beside the treatments, and no treatment "
                "stands in columns= or pages=."
            )
    asked = Asked(
        columns, pages, _tuple(words["subgroups"], "subgroups="), label, whose,
        chosen=said is not None,
    )  # fmt: skip
    cls = Table if is_study else _Single
    return cls._of(
        people, None if data is None else Data(data), asked,
        words["percent_of"], own, sections, words["where"], words["per_subject"],
    )  # fmt: skip


class _Single(Table):
    """A table of one data frame, without ``ts.subject_data``."""

    _is_study = False


class _Finished(Table):
    """``ts.table()`` without data: all its rows come from ``add_numbers()``."""

    _is_study = False

    def _stop(self, step: str) -> NoReturn:
        raise InputError(
            f"{step}: ts.table() without data calculates nothing, so it takes only "
            ".add_numbers(). To calculate, give it the data: ts.table(data, id=...)."
        )

    def _variables(self, names: Sequence[Any], step: str) -> tuple[str, ...]:
        self._stop(f"{step}()")

    def add_part(self, *_: Any, **__: Any) -> NoReturn:
        """Not here. Headings come from ``rows=["part", "label"]``."""
        raise InputError(
            "add_part(): in a table of finished numbers the headings are a column of "
            'your numbers: .add_numbers(frame, rows=["part", "label"], ...).'
        )

    def add_comparison(self, *_: Any, **__: Any) -> NoReturn:
        """Not here. A comparison needs the data, or comes as one of your numbers."""
        self._stop("add_comparison()")

    def _add(self, step: RowStep) -> Table:
        if not step.given:
            self._stop("This step")
        return super()._add(step)

    @property
    def _part(self) -> Part:
        return self._parts[-1] if self._parts else self._stop("This step")

    def _for_numbers(self, data: Data, columns: tuple[str, ...]) -> Table:
        """The first frame gives the headings, in its order."""
        if self._parts:
            return self
        for name in columns:
            data.need(name, "add_numbers(): columns=")
        asked = replace(self._asked, columns=(*columns, *self._asked.columns))
        words = {"levels": {name: data.codes(name)[1] for name in columns}}
        made = self._of(People(data), None, asked, WHOLE, words, (), None, None)
        own = ("_people", "_words", "_asked", "_parts")
        return self._with(**{name: getattr(made, name) for name in own})


def _finished_table(id: str | None, words: Mapping[str, Any]) -> Table:
    """``ts.table()``, or ``ts.table(columns="statistics")``."""
    said = [k for k, v in {"id": id, **words}.items() if v and v != WHOLE]
    columns = _tuple(words["columns"] or None, "columns=")
    if columns == (STATISTICS,):
        said.remove("columns")
    if said:
        raise InputError(
            f"table(): {said[0]}= needs data: ts.table(data, id=...). Without data the "
            'table takes finished numbers, and only columns="statistics" can stand '
            'here. The other headings come from .add_numbers(frame, columns="arm").'
        )
    asked = Asked(columns, (), (), None, None, finished=True)
    return _Finished._of(None, None, asked, WHOLE, {}, (), None, None)


@known_words
def table(
    data: IntoDataFrame | None = None,
    *,
    id: str | None = None,
    where: Rules = None,
    columns: Names | bool = None,
    sections: Names = None,
    subgroups: Names = None,
    pages: Names = None,
    total: bool | str = False,
    percent_of: str = WHOLE,
    per_subject: Mapping[str, Any] | None = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Table:
    """Start a table of one data frame. The steps behind it add the rows.

    For a study with several data frames, `ts.subject_data` says once who is counted.

    Args:
        data: Data frame of pandas or Polars. Without it, the table takes numbers that
            somebody else calculated: ``ts.table().add_numbers(frame, ...)``. Then only
            ``columns="statistics"`` can be written here.
        id: Who a row is: the column with the subject, ``"USUBJID"``, or ``"row"`` if
            each row is one person. N counts the subjects of ``data``. Adverse events
            hold only subjects with an event; for the percent of all subjects write
            ``ts.subject_data(subjects, id="USUBJID").table(events)``.
        where: Uses only these records, ``{"TRTEMFL": "Y"}``. N does not change.
        columns: Columns beside each other, the outer one first. Two words are no
            columns of the data: ``"statistics"`` puts the statistics beside each other,
            and ``"variables"`` the numeric columns.
        sections: Columns with a heading for each value above its rows, such as the
            visit.
        subgroups: Columns of the subjects, such as the sex. The rows repeat for all
            subjects and for each value.
        pages: Columns with a page for each value, or for each combination.
        total: Adds a column with all subjects: ``True``, or its heading.
        percent_of: What 100 % is.

            - ``"N"``: the subjects of the column.
            - ``"non-missing"``: those with a value.
            - ``"with a record"``: those with a record in this column and section.
            - ``"row"``: the total of the row over all treatments. If another column
              stands beside the treatment, the total within each treatment.
            - A column: the subjects with the same value of it.
        per_subject: Chooses one value for each subject: ``{"AETOXGR": "highest"}``,
            ``"lowest"``, or for a text its values in a list, the lowest first.
            ``"each"`` allows several.
        levels: Order, names and classes of the values of a column:
            ``{"SEX": {"Women": "F", "Men": "M"}}``. A class takes the conditions of
            ``where``: ``{"DOSE": {"None": 0, "Any dose": ">0"}}``. The name of another
            column sorts by it: ``{"AVISIT": "AVISITN"}``.
        labels: Texts for your columns, ``{"AGE": "Age (years)"}``.

    Returns:
        A `Table`. Add rows with ``.add_count()`` and ``.add_summary()``.

    Raises:
        InputError: A column does not exist, or stands in two places.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"arm": ["A", "A", "B"], "age": [61, 70, 58]})
        >>> ts.table(people, id="row", columns="arm").add_summary("age", stats="median")
        ───────────────────
               A       B
             (N=2)   (N=1)
             Median  Median
        ───────────────────
        age   65.5    58.0
        ───────────────────
    """
    words = {
        "where": where, "columns": columns, "sections": sections,
        "subgroups": subgroups, "pages": pages, "total": total,
        "percent_of": percent_of, "per_subject": per_subject,
    }  # fmt: skip
    if data is None:
        more = {"levels": levels, "labels": labels}
        return _finished_table(id, {**words, **more})
    need_dictionary(levels, "levels=", LEVELS)
    if id is None:
        raise InputError(
            'table(): say who a row is: id="id" for the column with the subject, '
            'or id="row" if each row is one person.'
        )
    need_dictionary(labels, "labels=", LABELS)
    native = Data(data, labels)
    people = People(native, id=person_column(native, id))
    people.single = True
    return new_table(people, None, words, levels or {}, labels or {}, is_study=False)


def study_table(
    study: SubjectData, data: IntoDataFrame | None, words: Mapping[str, Any],
    levels: Mapping[str, Any] | None, labels: Mapping[str, str] | None,
) -> Table:  # fmt: skip
    """``SubjectData.table``."""
    need_dictionary(levels, "levels=", LEVELS)
    need_dictionary(labels, "labels=", LABELS)
    own = study._options
    table = new_table(
        study._people, data, words, levels or {},
        {**(own["labels"] or {}), **(labels or {})}, bool(own.get("crossover")),
        usual=own["levels"],
    )  # fmt: skip
    return table._with(_plot_theme=study._plot_theme)


__all__ = ["STATISTICS", "VARIABLES", "Table", "table"]
