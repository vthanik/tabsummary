"""``ts.subject_data``: say once who the subjects are and how they are grouped."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import TYPE_CHECKING, Any, Self

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from ._ask import Ask, ask
from ._cells import Records, _said
from ._data import Data
from ._errors import InputError, nearest, need_dictionary
from ._groups import Level, People, levels_of, values_by_level
from ._table import (
    LABELS,
    LEVELS,
    Table,
    known_words,
    person_column,
    study_table,
)

if TYPE_CHECKING:
    from .plot._subjects import SubjectPlots

_GROUPS = ("by", "levels", "total")


def _values(table: Data, name: str, level: Level) -> list[Any]:
    """The values of the data that this level stands for."""
    values = table.codes(name)[1]
    return [value for value, hit in zip(values, level.hits, strict=False) if hit]


class SubjectData:
    """The subjects of a study, for its tables and figures: see `ts.subject_data`."""

    _plot_theme: Any = None
    """What ``.plot_theme()`` says, for all figures."""

    def __init__(self, data: Data, options: Mapping[str, Any]) -> None:
        self._data, self._options = data, dict(options)
        # A value that nobody has stops here.
        data.strict = {k: _said(v) for k, v in (options.get("levels") or {}).items()}
        self._people = self._groups_of({}, None)
        data.strict = None
        self._check_rows()
        self._known: dict[str, Any] = {}
        """For one page of several: the categories of all subjects."""

    def _check_rows(self) -> None:
        """One row for each subject, in a crossover also for each treatment."""
        people = self._people
        if not self._options.get("crossover"):
            people.check_one_row()
            return
        if not people.by:
            raise InputError(
                "crossover=True: name the treatment with by=, because each subject has "
                "one row for each treatment."
            )
        codes = [people.subject, *(people.table.codes(name)[0] for name in people.by)]
        if len(np.unique(np.stack(codes), axis=1).T) < people.table.count:
            raise InputError(
                "crossover=True: the data must have one row for each subject and "
                f"{' and '.join(people.by)}, but some have more."
            )

    @known_words
    def table(
        self,
        data: IntoDataFrame | None = None,
        *,
        where: Mapping[str, Any] | None = None,
        columns: str | Sequence[str] | bool | None = None,
        sections: str | Sequence[str] | None = None,
        subgroups: str | Sequence[str] | None = None,
        pages: str | Sequence[str] | None = None,
        total: bool | str = False,
        percent_of: str = "N",
        per_subject: Mapping[str, Any] | None = None,
        levels: Mapping[str, Any] | None = None,
        labels: Mapping[str, str] | None = None,
    ) -> Table:
        """Start a table of these subjects. The steps behind it add the rows.

        Without ``columns``, the treatment of ``by`` stands beside each other. All words
        are explained at `ts.table`.

        Args:
            data: Records such as adverse events or visits, joined through ``id``.
                Without it, the table is about the subject data themselves.
            where: Uses only these records. To count other subjects in N, write
                ``where`` in `ts.subject_data`.
            columns: Columns beside each other, the outer one first.
            sections: Columns with a heading for each value above its rows.
            subgroups: Columns of the subjects whose values repeat the rows.
            pages: Columns with a page for each value, or for each combination.
            total: Adds a column with all subjects: ``True``, or its heading.
            percent_of: What 100 % is.
            per_subject: Chooses one value for each subject.
            levels: Order, names and classes of the values of a column.
            labels: Texts for your columns.

        Returns:
            A `Table`. Add rows with ``.add_count()`` and ``.add_summary()``.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"id": [1, 2, 3], "arm": ["A", "A", "B"]})
            >>> events = pd.DataFrame({"id": [1, 1, 3], "term": ["Rash"] * 3})
            >>> study = ts.subject_data(people, id="id", by="arm")
            >>> study.table(events).add_count("term")
            ───────────────────────
                     A         B
                   (N=2)     (N=1)
            term   n (%)     n (%)
            ───────────────────────
            Rash  1 (50.0)  1 (100)
            ───────────────────────
        """
        if data is not None:
            self._need_id("table")
        words = {
            "where": where, "columns": columns, "sections": sections,
            "subgroups": subgroups, "pages": pages, "total": total,
            "percent_of": percent_of, "per_subject": per_subject,
        }  # fmt: skip
        return study_table(self, data, words, levels, labels)

    @property
    def n(self) -> int:
        """The number of subjects, for a title: ``f"Placebo (N = {placebo.n})"``.

        One number for all subjects, also with ``by``.
        """
        return self._people.count

    def __counts__(self, columns: Mapping[str, Any]) -> int:
        """N for a heading of a finished table: ``tr.Report(...)`` with ``n=safety``.

        ``columns``: the heading, with the name ``"by"``, and the values of the page.
        """
        own, people = self._options, self._people
        records = Records(
            people, None, levels=own["levels"], labels=own["labels"],
            crossover=bool(own.get("crossover")),
        )  # fmt: skip
        who = np.ones(people.table.count, bool)
        for name, value in columns.items():
            if name == "by" and not people.by:
                raise InputError(
                    "the subject data have no by=, so nobody knows the treatments."
                )
            who &= records.who(people.by[0] if name == "by" else name, value)
        return records.persons(who)

    def _part(self, where: Mapping[str, Any]) -> SubjectData:
        """These subjects, with the groups and categories of all subjects."""
        table, options = self._people.table, self._options
        known = {
            name: values_by_level(table, name)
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
        )
        new._plot_theme = self._plot_theme
        new._known = {**self._known, **known}
        return new

    def _groups_of(
        self, own: Mapping[str, Any], where: Any, data: Data | None = None
    ) -> People:
        said = {k: own.get(k, self._options[k]) for k in _GROUPS}
        people = People(
            data or self._data, id=self._options["id"], where=self._options["where"],
            also=where, **said,
        )  # fmt: skip
        people.before = getattr(self, "_people", None)
        if people.table is not self._data:  # a value of another subject is no mistake
            people.table.other = self._data
        return people

    def _question(self, name: str, data: Any, said: Mapping[str, Any]) -> Ask:
        """The data, the subjects and the groups of a figure.

        ``said``: the words of the call, without those that say nothing.
        """
        options = dict(said)
        where, id = options.pop("where", None), options.pop("id", None)
        own = {k: options.pop(k) for k in _GROUPS if k in options}
        if not own.get("levels", True):  # None and {} say nothing new
            del own["levels"]
        levels = own.get("levels")
        if levels is not None and not isinstance(levels, Mapping):
            raise InputError('levels=: write {"sex": ["female", "male"]}.')
        if levels:
            own["levels"] = {**(self._options["levels"] or {}), **levels}
        if data is None and self._known:  # a page prints the categories of all
            own["levels"] = {
                **self._known, **(self._options["levels"] or {}), **(levels or {}),
            }  # fmt: skip
        labels = options.pop("labels", None)
        if data is None:
            if id is not None:
                raise InputError(
                    f"{name}(): id= names the subject in another data frame. Give that "
                    f"data frame first, {name}(data, ...), or leave id= out."
                )
            people = self._people
            if own or where or labels:
                base = Data(self._data, {**self._data.labels, **(labels or {})})
                people = self._groups_of(own, where, base)
            table = people.table
        else:
            self._need_id(name)
            table = Data(data)
            table.labels = {
                **self._data.labels, **table.labels,
                **(self._options["labels"] or {}), **(labels or {}),
            }  # fmt: skip
            self._check_names(table, id, own, where)
            table.other = self._data
            table = table.chosen(where)
            people = self._groups_of(own, None) if own else self._people
            people = people.named(labels) if labels else people
        return ask(name, table, people, id=id, levels=levels, **options)

    def _need_id(self, name: str) -> None:
        """Records of another data frame need a subject."""
        if self._people.id is None:
            raise InputError(
                f'{name}(): the subject data have id="row", so nobody knows whose '
                "records these are. Name the column with the subject in "
                'ts.subject_data(), id="id". Both data frames must have it.'
            )

    def _check_names(
        self, table: Data, id: Any, own: Mapping[str, Any], where: Any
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
            if name in table.names and name not in self._data.names:
                raise InputError(
                    f"by=: {name!r} is only in this table. The groups come from the "
                    "table of the subjects, so that subjects without a row here count "
                    f"too. Name a column of that table, or add {name!r} to it, with "
                    "one value for each subject. If a subject had several, as in a "
                    "crossover study, give ts.subject_data() one row for each subject "
                    f"and {name!r}, with crossover=True."
                )
        for name in where if isinstance(where, Mapping) else ():
            if name in self._data.names and name not in table.names:
                raise InputError(
                    f"where=: {name!r} is a column of the subjects, and this where= "
                    "picks rows of the other table. To pick subjects, write it in "
                    f"ts.subject_data(..., where={{{name!r}: {where[name]!r}}})."
                )

    @property
    def plot(self) -> SubjectPlots:
        """Figures of these subjects: ``safety.plot.waterfall(adtr, "PCHG")``."""
        from .plot._subjects import SubjectPlots

        return SubjectPlots(self)

    def plot_theme(self, theme: Any) -> Self:
        """Give all figures of the study one look.

        Args:
            theme: As in ``.theme(...)`` of a figure: ``"clinical"``, ``"journal"`` or
                a theme of your own. What a figure itself says lies on top, and its own
                ``.theme(...)`` takes the place of this one.

        Returns:
            The same subjects. Their figures, and the figures of their tables, have
            this look.

        Raises:
            InputError: There is no such theme.

        Examples:
            >>> import pandas as pd, tabsummary as ts
            >>> people = pd.DataFrame({"id": [1, 2, 3], "age": [54, 61, 47]})
            >>> study = ts.subject_data(people, id="id").plot_theme("journal")
            >>> plot = study.plot.boxplot("age")
        """
        from .plot._theme import says_of

        # A wrong theme is an error here, not in each figure.
        says_of(theme, "plot_theme()")
        new = object.__new__(type(self))
        new.__dict__.update(self.__dict__)
        new._plot_theme = theme
        return new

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
    labels: Mapping[str, str] | None = None,
    crossover: bool = False,
) -> SubjectData:
    """Define the subjects of a study once, for all of its tables and figures.

    ``.table()`` starts a table and ``.plot`` a figure. Both know the subjects, the
    groups and N. Data frames of events and visits are joined through ``id``.

    Args:
        data: Data frame with one row for each subject, such as ``adsl``. It must
            contain every subject of the study, also those without an event or a visit,
            because N and the percentages are based on it. Two rows for the same subject
            raise an error.
        id: Column that identifies the subject, for example ``id="USUBJID"``. The other
            data frames are joined on this column. ``"row"`` if each row is one person
            and there is no other data frame.
        by: Column that defines the groups, for example the treatment. Each of its
            values becomes a column of the table, with N in the heading.
        where: Selects the subjects, for example the safety population, with
            ``where={"SAFFL": "Y"}``. Only these subjects count in N, and only their
            events and visits are used.
        levels: Order and names of the values of a column, for the groups and for every
            other column of the subjects. For example
            ``{"TRT01A": ["Placebo", "Low Dose", "High Dose"]}``. The name of another
            column sorts by it: ``{"TRT01A": "TRT01AN"}``. A class of several values can
            stand beside them:
            ``{"DOSE": {"Low": "Low", "High": "High", "Any": ["Low", "High"]}}``.
        labels: Labels for your columns, for example ``labels={"AGE": "Age (years)"}``.
            They apply to all tables, also to columns of events and visits. Names that a
            table does not use are ignored. A label in the call of a table takes
            precedence.
        crossover: ``True`` if a subject gets several treatments. Then the data have one
            row for each subject and treatment, and a subject counts in each of them.

    Returns:
        A `SubjectData` object with ``.table()``, ``.plot`` and ``.n``.

    Raises:
        InputError: A column does not exist, or a subject has two rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"id": [1, 2, 3], "arm": ["A", "A", "B"], "age": [61, 70, 58]}
        ... )
        >>> effects = pd.DataFrame({"id": [1, 1, 3], "effect": ["Rash"] * 3})
        >>> subjects = ts.subject_data(people, id="id", by="arm")
        >>> subjects.table(effects).add_count("effect")
        ─────────────────────────
                   A         B
                 (N=2)     (N=1)
        effect   n (%)     n (%)
        ─────────────────────────
        Rash    1 (50.0)  1 (100)
        ─────────────────────────
    """
    need_dictionary(levels, "levels=", LEVELS)
    need_dictionary(labels, "labels=", LABELS)
    table = Data(data, labels)
    options = {
        "id": person_column(table, id), "by": by, "where": where, "levels": levels,
        "total": False, "labels": labels, "crossover": crossover,
    }  # fmt: skip
    return SubjectData(table, options)
