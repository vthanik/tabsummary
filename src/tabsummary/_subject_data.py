"""``ts.subject_data``: say once who the subjects are and how they are grouped."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from inspect import signature
from itertools import product
from typing import TYPE_CHECKING, Any, Self

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from . import (
    _correlations,
    _counts,
    _crosstab,
    _model,
    _over_time,
    _summary,
    _survival,
)
from ._ask import Ask, ask
from ._board import Board
from ._data import Data, is_frame
from ._errors import InputError, nearest, warn
from ._groups import Level, People, levels_of, many
from ._result import Result
from ._steps import Look, Step, Steps

if TYPE_CHECKING:
    from .plot import Theme
    from .plot._subjects import SubjectPlots

_GROUPS = ("by", "levels", "pool", "total")


def _defaults(question: Callable[..., Any]) -> dict[str, Any]:
    """The words of a question that the subjects do not answer, with their defaults."""
    common = {
        *_GROUPS, "data", "columns", "id", "out_of", "where", "within", "labels",
        "confidence", "weights", "strata", "clusters",
    }  # fmt: skip
    return {
        name: None if one.default is one.empty else one.default
        for name, one in signature(question).parameters.items()
        if name not in common
    }


def _values(table: Data, name: str, level: Level) -> list[Any]:
    """The values of the data that this level stands for."""
    values = table.codes(name)[1]
    return [value for value, hit in zip(values, level.hits, strict=False) if hit]


_SUMMARY = _defaults(_summary.summary)
_CORRELATIONS = _defaults(_correlations.correlations)
_COUNTS: dict[str, Any] = _defaults(_counts.counts) | {"totals": {}}
_OVER_TIME = _defaults(_over_time.over_time)
_CROSSTAB = _defaults(_crosstab.crosstab) | {"totals": False}
"""Its ``total=`` adds sums, and no column of everybody: see ``crosstab`` below."""
_SURVIVAL = _defaults(_survival.survival)


class SubjectData(Steps):
    """The subjects of a study, with a method for each table: see `ts.subject_data`."""

    def __init__(self, data: Data, options: Mapping[str, Any], look: Look) -> None:
        self._data, self._options, self._look = data, dict(options), look
        self._people = self._groups_of({}, None)
        self._people.check_one_row()
        self._known: dict[str, Any] = {}
        """After ``split_by()``: the categories of all subjects."""

    def _with_look(self, look: Look) -> Self:
        new = object.__new__(type(self))
        new.__dict__.update(self.__dict__)
        new._look = look
        return new

    @property
    def n(self) -> int:
        """The number of subjects, for a title: ``f"Placebo (N = {placebo.n})"``.

        One number for all subjects, also with ``by``. The number of each group:
        ``safety.split_by("TRT01A")["Placebo"].n``. Subjects without a group are counted
        too, so it can be larger than the N of all columns together.
        """
        return self._people.count

    def split_by(self, column: str | Sequence[str]) -> dict[Any, SubjectData]:
        """Split the subjects into subgroups, such as women and men.

        Each subgroup is a `SubjectData` object with its own N, so its tables have the
        same columns as a table of all subjects. Use it for one page per subgroup:
        ``for sex, group in safety.split_by("SEX").items():``.

        Args:
            column: Column of the subjects that defines the subgroups.
                - One column, for example ``"SEX"``: one subgroup for each value. The
                  keys are the values.
                - A list of columns, for example ``["SEX", "AGEGR1"]``: one subgroup for
                  each combination that occurs. The keys are tuples, such as ``("F",
                  ">64")``.

        Returns:
            A dictionary with a `SubjectData` object for each subgroup, in the order of
            ``levels``. A warning counts the subjects with a missing value: they are in
            no subgroup.

        Raises:
            InputError: The column does not exist, or is listed twice.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame(
            ...     {"id": [1, 2, 3], "arm": ["A", "B", "B"], "sex": ["F", "F", "M"]}
            ... )
            >>> subjects = ts.subject_data(people, id="id", by="arm")
            >>> subjects.split_by("sex")["F"]
            2 subjects
            by arm: A (N = 1), B (N = 1)
        """
        names = [column] if isinstance(column, str) else [*column]
        table, said = self._people.table, self._options["levels"] or {}
        for name in names:
            table.need(name, "split_by()")
        if not names or len(set(names)) < len(names):
            raise InputError(
                'split_by(): name each column once, for example ["sex", "stage"].'
            )
        parts = [levels_of(table, name, said) for name in names]
        rows = np.zeros(table.count, bool)
        out: dict[Any, SubjectData] = {}
        for chosen in product(*parts):
            mask = np.all([one.mask for one in chosen], axis=0)
            if mask.any():
                rows |= mask
                key = tuple(one.label for one in chosen)
                where = {
                    n: _values(table, n, one)
                    for n, one in zip(names, chosen, strict=True)
                }
                out[key[0] if isinstance(column, str) else key] = self._part(where)
        if lost := int((~rows).sum()):
            what = " or ".join(table.label(name) for name in names)
            warn(
                f"split_by(): {many(lost, 'subject')} without {what}, or with a value "
                "that levels= leaves out, in no subgroup."
            )
        return out

    def _part(self, where: Mapping[str, Any]) -> SubjectData:
        """These subjects, with the groups and categories of all subjects."""
        table, options = self._people.table, self._options
        known = {
            name: {x.label: _values(table, name, x) for x in levels_of(table, name)}
            for name in table.names
            if name not in where
            and not (table.is_number(name) and name not in self._people.by)
            and not table.is_date(name)
            and not table.is_yes_no(name)
        }  # fmt: skip
        groups = {name: known[name] for name in self._people.by if name in known}
        levels = {**groups, **(options["levels"] or {})}
        for name in {*self._people.by} & {*where}:  # its own group only
            labels = [
                x.label for x in levels_of(table, name, options["levels"])
                if {*map(str, _values(table, name, x))} & {*map(str, where[name])}
            ]  # fmt: skip
            levels[name] = {labels[0]: where[name]} if len(labels) == 1 else where[name]
        new = SubjectData(
            self._data,
            options
            | {
                "where": {**(options["where"] or {}), **where},
                "levels": levels,
            },
            self._look,
        )
        new._known = {**self._known, **known}
        return new

    def _groups_of(
        self, own: Mapping[str, Any], where: Any, data: Data | None = None
    ) -> People:
        said = {k: own.get(k, self._options[k]) for k in _GROUPS}
        people = People(
            data or self._data, id=self._options["id"], where=self._options["where"],
            also=where, survey=self._options["survey"], **said,
        )  # fmt: skip
        people.before = getattr(self, "_people", None)
        if people.table is not self._data:  # a value of another subject is no mistake
            people.table.other = self._data
        return people

    def _ask(
        self,
        name: str,
        make: Callable[[Ask, Look], Board],
        what: tuple[Any, ...],
        defaults: Mapping[str, Any],
        options: dict[str, Any],
        columns: str = "columns",
    ) -> Result:
        """Fit the call together with what was said once."""
        question = self._question(name, what, defaults, options, columns)
        return Result(make, question, self._look)

    def _question(
        self,
        name: str,
        what: tuple[Any, ...],
        defaults: Mapping[str, Any],
        options: dict[str, Any],
        columns: str = "columns",
    ) -> Ask:
        """The data, the subjects and the groups. Figures ask the same way."""
        data, rest = (what[0], what[1:]) if what and is_frame(what[0]) else (None, what)
        if len(rest) > 1:
            raise InputError(f".{name}(): give a table and the columns, nothing more.")
        if rest:
            if columns in options:
                raise InputError(f".{name}(): {columns}= is given twice.")
            options[columns] = rest[0]
        unknown = set(options) - set(defaults) - {*_GROUPS, "where", "id", "within"}
        unknown -= {"levels", "confidence", "labels", "out_of", columns}
        if unknown:
            word = sorted(unknown)[0]
            known = [*defaults, *_GROUPS, "where", "within", "confidence"]
            raise InputError(f".{name}(): {word}= is not known. {nearest(word, known)}")
        where, id = options.pop("where", None), options.pop("id", None)
        own = {k: options.pop(k) for k in _GROUPS if k in options}
        if not own.get("levels", True):  # None and {} say nothing new
            del own["levels"]
        levels = own.get("levels")
        if levels is not None and not isinstance(levels, Mapping):
            raise InputError('levels=: write {"sex": ["female", "male"]}.')
        if levels:
            own["levels"] = {**(self._options["levels"] or {}), **levels}
        if data is None and self._known:  # a subgroup prints all categories
            own["levels"] = {
                **self._known, **(self._options["levels"] or {}), **(levels or {}),
            }  # fmt: skip
        labels = options.pop("labels", None)
        out_of = options.pop("out_of", None)
        if data is None:
            for word, value in (("out_of", out_of), ("id", id)):
                if value is not None:
                    raise InputError(
                        f".{name}(): {word}= needs another table, given first: "
                        f".{name}(table, ...)."
                    )
            people = self._people
            if own or where or labels:
                base = Data(self._data, {**self._data.labels, **(labels or {})})
                people = self._groups_of(own, where, base)
            table = people.table
        else:
            table = Data(data)
            table.labels = {
                **self._data.labels, **table.labels,
                **(self._options["labels"] or {}), **(labels or {}),
            }  # fmt: skip
            self._check_names(table, id, own, where, out_of)
            table.other = self._data
            table = table.chosen(where)
            if out_of is None:
                people = self._groups_of(own, None) if own else self._people
                people = people.named(labels) if labels else people
            else:
                said = {k: own.get(k, self._options[k]) for k in _GROUPS}
                people = People(
                    Data(out_of, table.labels), id=self._options["id"],
                    survey=self._options["survey"],
                    among=self._people.position if self._options["where"] else None,
                    **said,
                )  # fmt: skip
        question = ask(
            name, table, people, id=id, levels=levels,
            **{**defaults, columns: None, **options},
        )  # fmt: skip
        return question

    def _check_names(
        self, table: Data, id: Any, own: Mapping[str, Any], where: Any, out_of: Any
    ) -> None:
        """A column can be in the other of the two tables. Then say so."""
        subject = self._options["id"]
        if id is None and subject not in table.names:
            raise InputError(
                f"id=: this table has no column {subject!r}. If the subject has "
                'another name here, write it: id="...". '
                + nearest(subject, table.names, "The columns are")
            )
        by = own.get("by") or ()
        for name in [by] if isinstance(by, str) else by:
            if out_of is None and name in table.names and name not in self._data.names:
                raise InputError(
                    f"by=: {name!r} is only in this table. The groups come from the "
                    "table of the subjects, so that subjects without a row here count "
                    f"too. Name a column of that table, or add {name!r} to it, with "
                    "one value for each subject. If a subject had several, as in a "
                    "crossover study, give out_of= a table with one row for each "
                    f"subject and {name!r}."
                )
        for name in where if isinstance(where, Mapping) else ():
            if name in self._data.names and name not in table.names:
                raise InputError(
                    f"where=: {name!r} is a column of the subjects, and this where= "
                    "picks rows of the other table. To pick subjects, write it in "
                    f"ts.subject_data(..., where={{{name!r}: {where[name]!r}}})."
                )

    def summary(self, *what: Any, **options: Any) -> Result:
        """Summarize columns of the subjects: ``.summary(["AGE", "SEX"])``.

        For columns of another data frame, pass it first:
        ``.summary(adpp, "AVAL", within="PARAM")``. Takes all parameters of
        `ts.summary`.
        """
        return self._ask("summary", _summary.make, what, _SUMMARY, options)

    def correlations(self, *what: Any, **options: Any) -> Result:
        """Show the correlation of each pair: ``.correlations(["AGE", "BMIBL"])``.

        All subjects count together, whatever their group. For one group, use
        ``where``. Takes all parameters of `ts.correlations`.
        """
        for word in ("by", "pool", "total", "within", "levels", "out_of"):
            if options.get(word) is not None:
                raise InputError(
                    f".correlations(): {word}= does not work here, because each column "
                    "is a measurement. Choose one group with where=. ts.combine() puts "
                    "the tables of several groups below each other."
                )
        question = self._question("correlations", what, _CORRELATIONS, options)
        return Result(_correlations.make, question, _correlations.look_of(self._look))

    def counts(self, *what: Any, **options: Any) -> Result:
        """Count subjects with events: ``.counts(adae, {"AEDECOD": "Term"})``.

        Takes all parameters of `ts.counts`.
        """
        if isinstance(options.get("total"), Mapping):  # a column, and no more groups
            options["totals"] = options.pop("total")
        return self._ask("counts", _counts.make, what, _COUNTS, options)

    def over_time(self, *what: Any, **options: Any) -> Result:
        """Summarize values at each visit: ``.over_time(advs, "AVAL", time="AVISIT")``.

        Takes all parameters of `ts.over_time`.
        """
        return self._ask("over_time", _over_time.make, what, _OVER_TIME, options)

    def crosstab(self, *what: Any, **options: Any) -> Result:
        """Cross-tabulate two categories, such as a laboratory shift.

        For example ``.crosstab(adlb, rows="BNRIND", columns="ANRIND")``. Takes all
        parameters of `ts.crosstab`. ``total=True`` adds the sums.
        """
        if len(what) > 1 or (what and not is_frame(what[0])):
            raise InputError(
                ".crosstab(): write the columns with their words, "
                'rows="before", columns="after".'
            )
        options["totals"] = options.pop("total", False)
        return self._ask("crosstab", _crosstab.make, what, _CROSSTAB, options)

    def survival(self, *what: Any, **options: Any) -> Result:
        """Summarize the time to an event with the Kaplan-Meier method.

        For example ``.survival(adtte, time="AVAL", event={"CNSR": 0})``. Takes all
        parameters of `ts.survival`.
        """
        if len(what) > 1 or (what and not is_frame(what[0])):
            raise InputError(
                ".survival(): write the columns with their words, "
                'time="months", event={"died": 1}.'
            )
        question = self._question("survival", what, _SURVIVAL, options, "time")
        look = _survival.look_of(self._look, options.get("across"))
        return Result(_survival.make, question, look)

    def model(self, *what: Any, **options: Any) -> _model.ModelResult:
        """Fit a regression model: ``.model(kind="logistic", event=...)``.

        If the outcome is in another data frame, pass it first:
        ``.model(adtte, kind="cox", time="AVAL", ...)``. Columns of the subjects, such
        as age and sex, are joined automatically. Takes all parameters of `ts.model`.
        """
        if len(what) > 1 or (what and not is_frame(what[0])):
            raise InputError(
                ".model(): write the columns with their words, "
                'predictors=["age", "sex"].'
            )
        for word in ("by", "pool", "total", "within", "out_of"):
            if options.get(word) is not None:
                raise InputError(
                    f".model(): {word}= does not fit a model. What is compared stands "
                    "in predictors=, and where= says which rows."
                )
        id = options.pop("id", None)
        question = self._question("model", what, _model.WORDS, options, "predictors")
        return _model.of_subjects(question, id, self._look)

    @property
    def plot(self) -> SubjectPlots:
        """Figures of these subjects: ``safety.plot.waterfall(adtr, "PCHG")``."""
        from .plot._subjects import SubjectPlots

        return SubjectPlots(self)

    def plot_theme(self, theme: Theme) -> Self:
        """Give all figures of the study one look.

        Args:
            theme: The look, written once with ``ts.plot.Theme()``: fonts, colors of
                the groups, border, grid. What a figure itself says lies on top, and
                ``.theme(...)`` of a figure takes its place.

        Returns:
            The same subjects. Their figures, and the figures of their tables, have
            this look.

        Raises:
            InputError: This is not a ``ts.plot.Theme``.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"id": [1, 2, 3], "age": [54, 61, 47]})
            >>> look = ts.plot.Theme().font("Arial", fontsize=8).border()
            >>> study = ts.subject_data(people, id="id").plot_theme(look)
            >>> plot = study.plot.boxplot("age")
        """
        from .plot import Theme

        if not isinstance(theme, Theme):
            raise InputError(
                "plot_theme(): there are no ready-made themes. Write your own, for "
                "example study.plot_theme(ts.plot.Theme().font(fontsize=8))."
            )
        return self._add(Step("theme", theme))

    def __repr__(self) -> str:
        people = self._people
        parts = [f"{people.count} subject{'s' * (people.count != 1)}"]
        if people.by:
            groups = ", ".join(f"{g.key} (N = {g.count})" for g in people.groups)
            parts.append(f"by {' and '.join(people.by)}: {groups}")
        return "\n".join(parts)


def subject_data(
    data: IntoDataFrame,
    *,
    id: str,
    by: str | Sequence[str] | None = None,
    where: Mapping[str, Any] | None = None,
    levels: Mapping[str, Any] | None = None,
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
    weights: str | None = None,
    strata: str | None = None,
    clusters: str | None = None,
) -> SubjectData:
    """Define the subjects of a study once, for all of its tables and figures.

    The result has a method for each table, such as ``.summary()`` and ``.counts()``,
    which knows the subjects, the groups and N. Tables of events and visits are joined
    through ``id``.

    Args:
        data: Data frame with one row for each subject, such as ``adsl``. It must
            contain every subject of the study, also those without an event or a visit,
            because N and the percentages are based on it. Two rows for the same subject
            raise an error.
        id: Column that identifies the subject, for example ``id="USUBJID"``. The other
            data frames are joined on this column.
        by: Column that defines the groups, for example the treatment. Each of its
            values becomes a column of the table, with N in the heading.
        where: Selects the subjects, for example the safety population, with
            ``where={"SAFFL": "Y"}``. Only these subjects count in N, and only their
            events and visits are used.
        levels: Order and names of the values of a column, for the groups and for every
            other column of the subjects. For example
            ``{"TRT01A": ["Placebo", "Low Dose", "High Dose"]}``.
        pool: Adds a column that combines groups, for example ``pool={"Any dose": ["Low
            Dose", "High Dose"]}``. The key is the heading of the new column. The
            original groups stay in the table. To replace them, use ``levels``.
        total: Adds a column with all subjects at the right.
            - ``True``: with the heading "Total".
            - A string: with your own heading, ``total="All patients"``.
            - ``False``: no such column.
        labels: Labels for your columns, for example ``labels={"AGE": "Age (years)"}``.
            They apply to all tables, also to columns of events and visits. Names that a
            table does not use are ignored. A label in the call of a table takes
            precedence.
        weights: Column with the survey weight of each row, that is, how many people it
            represents, for example ``weights="stands_for"``. The results then estimate
            the whole population.
        strata: Column with the survey strata: the parts of the population that were
            sampled separately. Used together with ``weights``. It affects intervals and
            p-values, not the estimates.
        clusters: Column with the primary sampling units of a survey, such as schools or
            towns. Used together with ``weights``. People of one cluster are often
            alike, so the intervals usually become wider.

    Returns:
        A `SubjectData` object with the methods ``.summary()``,
        ``.correlations()``, ``.counts()``, ``.over_time()``, ``.crosstab()``,
        ``.survival()``, ``.model()`` and ``.plot``. Steps such as ``.stats()`` apply to
        all tables that you make from it.

    Raises:
        InputError: A column does not exist, a subject has two rows, or a group in
            ``pool`` is unknown.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"id": [1, 2, 3], "arm": ["A", "A", "B"], "age": [61, 70, 58]}
        ... )
        >>> effects = pd.DataFrame({"id": [1, 1, 3], "effect": ["Rash"] * 3})
        >>> subjects = ts.subject_data(people, id="id", by="arm")
        >>> subjects.counts(effects, {"effect": "Effect"}).cell("Rash", "A")
        '1 (50.0)'
    """
    options = {
        "id": id, "by": by, "where": where, "levels": levels, "pool": pool,
        "total": total, "labels": labels, "survey": (weights, strata, clusters),
    }  # fmt: skip
    return SubjectData(Data(data, labels), options, Look())
