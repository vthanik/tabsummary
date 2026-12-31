"""The steps of the chain that say how a table looks: ``.stats()``, ``.precision()``.

A dictionary is always the data of the user: a column, or a column and one of its
values. A word before ``=`` is always a statistic. The last step wins, and it
changes only what it names.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, Self

from ._errors import OTHER_NAMES, InputError, nearest, one_of, warn
from ._print import Places, is_precision
from ._stars import LIMITS
from ._words import (
    BOTH_WAYS,
    CENTRE,
    COUNTED,
    CUMULATIVE,
    MEASURED,
    NAMES,
    SAME,
    SHARE,
    SPREAD,
    STARS,
    SUMS,
    WHOLE,
    Pattern,
    Slot,
    is_statistic,
    kind_of,
    read_all,
)

NUMBERS = ("n", "mean (sd)", "median", "min, max")
"""The rows of a column of numbers, if nothing is written."""
CATEGORIES = "n (%)"

PERCENT = ".1f"
"""A percent, if nobody says otherwise. Then 100 has no decimals: "86 (100)"."""

DEFAULTS = {
    "share": SHARE,
    "cv": ".1f",
    "ratio": ".2f",
    "p": ".3f",
    "time": ".1f",
    CENTRE: CENTRE,
    SPREAD: SPREAD,
    SAME: SAME,
}


ERRORS = {SHARE: ".2f", "ratio": ".3f"}
"""A standard error on the scale of a percent, or of a number without a unit: one
decimal more than the estimate has."""


class Context(Protocol):
    """The rows of the data behind one printed row."""

    def holds(self, column: str, value: Any) -> bool:
        """Do all of them have this value?"""


def _without_sign(precision: Any) -> Any:
    """``".1%"`` and ``"xx.x%"`` without the sign."""
    if not isinstance(precision, str) or not precision.endswith("%"):
        return precision
    return precision[:-1] + "f" * precision.startswith(".")


@dataclass(frozen=True, slots=True)
class Step:
    """One ``.stats()`` or ``.precision()``."""

    kind: str
    what: Any

    @property
    def word(self) -> str:
        """The step that the user wrote."""
        own = ("headings", "blank lines", "texts", "show n", "show fit")
        if self.kind in (*own, "abbreviations"):
            return f".{self.kind.replace(' ', '_')}()"
        if self.kind == "decimal mark":
            return ".texts()"
        return ".precision()" if self.kind.startswith(("prec", "data")) else ".stats()"


EFFECTS = {n for n in NAMES if n == "estimate" or n.endswith(("difference", "ratio"))}
"""What ``.compare()`` adds, or a model shows."""

_HAS_EFFECTS = (-1, ())
"""In ``Look.used``: the table shows at least one effect."""

_GENERAL = {
    "numbers": "columns of numbers",
    "categories": "categories",
    "precision of all": "measured numbers",
    "percent ci": "interval of a percent for percent_ci=",
    "rate ci": "interval of a rate for rate_ci=",
}
"""Steps for the whole table, and what they need."""

_FOR_PAIRS = 'For the correlations write, for example, .precision(r=".3f").'


Path = tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Found:
    """What a dictionary says about a row."""

    value: Any
    path: Path
    """The words that led to it: ``("PARAMCD", "K")``."""
    direct: bool
    """Is it said for the column itself, and not for a value of another one?"""


@dataclass(frozen=True, slots=True)
class Look:
    """What all steps together say."""

    steps: tuple[Step, ...] = ()
    defaults: Mapping[str, Any] = field(default_factory=dict)
    used: set[tuple[int, Path]] = field(default_factory=set, compare=False)
    """Which parts of which steps made a cell. The rest did nothing."""

    @property
    def decimal_mark(self) -> str | None:
        """What the last ``.texts(decimal_mark=)`` says."""
        marks = [step.what for step in self.steps if step.kind == "decimal mark"]
        return marks[-1] if marks else None

    @property
    def theme(self) -> Any:
        """The last ``.plot_theme()`` of the study: only its figures use it."""
        return next((s.what for s in self.steps[::-1] if s.kind == "theme"), None)

    def _look_up(self, i: int, column: str | None, context: Context) -> Found | None:
        found = _find(self.steps[i].what, column, context)
        if found is not None:
            self.used.add((i, found.path))
        return found

    def patterns(
        self, kind: str, column: str | None, context: Context, all_counts: bool = False
    ) -> tuple[Pattern, ...] | None:
        """The cells of a row: ``kind`` is ``"numbers"`` or ``"categories"``.

        ``all_counts``: the whole table holds only counts, so ``.stats("n")`` can mean
        nothing else.
        """
        base = {"numbers": NUMBERS, "categories": CATEGORIES} | dict(self.defaults)
        before = "percent" if kind == "categories" else "mean"
        out = read_all(base[kind], before)
        for i, step in enumerate(self.steps):
            if step.kind == kind or (
                all_counts and step.kind == "numbers" and _counts_only(step.what)
            ):
                self.used.add((i, ()))
                out = read_all(step.what, before)
            elif step.kind == "stats by column":
                if found := self._look_up(i, column, context):
                    out = read_all(found.value, before)
        return out  # type: ignore[no-any-return]

    def names_column(self, column: str) -> bool:
        """Does a ``.stats({...})`` name this column itself?"""
        steps = (s.what for s in self.steps if s.kind == "stats by column")
        return any(
            len(path) % 2 and path[-1] == column
            for what in steps
            for path, _ in _paths(what)
        )

    def paths(self) -> Iterator[tuple[int, str, Path]]:
        """Every end of every dictionary.

        With the number of its step and the word that the user wrote.
        """
        for i, step in enumerate(self.steps):
            if step.kind != "precision" and isinstance(step.what, Mapping):
                for path, _ in _paths(step.what):
                    yield i, step.word, path

    def did_nothing(self, first: int) -> Iterator[str]:
        """What the steps from ``first`` on did not change, in words."""
        of_pairs = self.defaults.get("numbers") == "r"
        general = {
            i: step
            for i, step in enumerate(self.steps)
            if i >= first and step.kind in _GENERAL
        }
        if general and not any((i, ()) in self.used for i in general):
            step = next(iter(general.values()))
            yield f"{step.word}: this table has no {_GENERAL[step.kind]}, so this " + (
                f"step changes nothing. {_FOR_PAIRS}"
                if of_pairs
                else "step changes nothing."
            )
        for i, step in enumerate(self.steps):
            if step.kind != "precision" or i < first:
                continue
            for name in step.what:
                # .compare() and .p_values() can still add these.
                later = {"p", "ci"} | (set() if _HAS_EFFECTS in self.used else EFFECTS)
                if (i, (name,)) in self.used or name in later:
                    continue
                yield (
                    f".precision(): the table does not show {name!r} here, so this "
                    "changes nothing. Name a statistic of the table, and write "
                    ".precision() after the step that adds it."
                )
        for i, word, path in self.paths():
            if i < first or (i, path) in self.used:
                continue
            said = "...}"
            for name in reversed(path):
                said = f"{{{name!r}: {said}" + "}" * (said != "...}")
            if of_pairs and word == ".precision()":
                why = f"a correlation belongs to two columns. {_FOR_PAIRS[:-1]}"
            elif len(path) % 2:
                why = f"the table does not show {path[-1]}"
            else:
                why = f"no row stands for this value alone. Write within={path[-2]!r}"
            yield f"{word}: {said} changes nothing, because {why}."

    def precision(
        self,
        slot: Slot,
        column: str | None,
        context: Context,
        kind: str | None = None,
        measure: str | None = None,
    ) -> str:
        """``".1f"``, ``"data+1"``, or one of the words of `DEFAULTS`.

        ``kind``: what an effect is like, because a difference of percents prints as
        a percent, and a difference of means as a mean. ``measure``: its name,
        ``"risk ratio"``.
        """
        if slot.precision is not None:
            return slot.precision
        effect = kind_of(slot.name) == "effect"
        if slot.name == "se" and kind in ERRORS:
            return self._error(kind, column, context)
        if effect or slot.base in EFFECTS:
            self.used.add(_HAS_EFFECTS)
        kind = kind if effect and kind else kind_of(slot.name)
        name = measure if effect and measure else slot.base
        words = [name]  # from the general word to the special one
        beside, own = None, False  # what stands in the columns that are compared
        if name.endswith("ratio"):
            words = ["ratio", name]
        elif effect:
            beside = {SHARE: "percent", CENTRE: "mean"}.get(kind)
            if name in ("median difference", "q1 difference", "q3 difference"):
                beside = name.split()[0]
            words = ["difference", name]
        elif kind == SHARE:
            words = ["percent", name]
        words += [slot.base] + (["ci"] if slot.name != slot.base else [])
        out = DEFAULTS.get(kind, CENTRE)
        for i, step in enumerate(self.steps):
            if step.kind == "precision":
                if beside in step.what and not own:
                    # A difference of percents is in points, so without the sign.
                    out = _without_sign(step.what[beside])
                said = [w for w in (beside, *words) if w and w in step.what]
                self.used.update((i, (w,)) for w in said)
                for word in words:
                    own = own or word in step.what
                    out = step.what.get(word, out)
            elif step.kind == "precision of all" and kind in MEASURED:
                self.used.add((i, ()))
                out = step.what
            elif step.kind == "precision by column" and kind in (*MEASURED, SHARE):
                found = self._look_up(i, column, context)
                if found and (kind != SHARE or found.direct):
                    out = found.value
        return out

    def _error(self, kind: str, column: str | None, context: Context) -> str:
        """The precision of the standard error of a percent, or of a ratio."""
        out: str = ERRORS[kind]
        for i, step in enumerate(self.steps):
            if step.kind == "precision":
                self.used.update({(i, ("se",))} if "se" in step.what else ())
                out = step.what.get("se", out)
            elif step.kind == "precision by column" and kind == SHARE:
                found = self._look_up(i, column, context)
                out = found.value if found and found.direct else out
        return str(_without_sign(out))

    def said_places(self, column: str | None, context: Context) -> Any:
        """The decimals of the data, if the user said them. A name is a column."""
        out = None
        for i, step in enumerate(self.steps):
            if step.kind == "data":
                if isinstance(step.what, Mapping):
                    found = self._look_up(i, column, context)
                    out = found.value if found else out
                else:
                    out = step.what
        return out

    @property
    def zero(self) -> str | None:
        return self._last("zero")

    @property
    def no_value(self) -> str:
        found = self._last("no value")
        return "NE" if found is None else found

    @property
    def said_no_value(self) -> bool:
        """Did the user choose the text for it?"""
        return self._last("no value") is not None

    @property
    def date_style(self) -> str | None:
        return self._last("date style")

    @property
    def percent_ci(self) -> str:
        """The interval of a percent, as ``ts.stat.proportion`` calls it."""
        for i, step in enumerate(self.steps):
            if step.kind == "percent ci":
                self.used.add((i, ()))
        return self._last("percent ci") or "wilson"

    @property
    def rate_ci(self) -> str:
        """The interval of a rate, as ``ts.stat.rate`` calls it."""
        for i, step in enumerate(self.steps):
            if step.kind == "rate ci":
                self.used.add((i, ()))
        return self._last("rate ci") or "exact"

    @property
    def headings(self) -> tuple[str, tuple[str | None, ...]]:
        """How the headings of the rows stand, and the names of their columns."""
        found: Any = self._last("headings")
        return found[:2] if found else ("row", ())

    @property
    def heading_levels(self) -> int | None:
        """How many levels have a column of their own. ``None``: all."""
        found: Any = self._last("headings")
        return found[3] if found else None

    @property
    def groups_in_rows(self) -> int | None:
        """The place of the last ``.headings()``, if it said ``groups="rows"``."""
        for i in reversed(range(len(self.steps))):
            if self.steps[i].kind == "headings":
                return i if self.steps[i].what[2] == "rows" else None
        return None

    @property
    def blank_lines(self) -> str | int | bool:
        """Which blocks have an empty line between them.

        A column, ``True`` for the outer blocks, ``False`` for none, or the number of
        rows of ``every=``.
        """
        found: Any = self._last("blank lines")
        return False if found is None else found

    def _last(self, kind: str) -> str | None:
        return next((s.what for s in reversed(self.steps) if s.kind == kind), None)

    def cells(self) -> dict[Path, tuple[Pattern, ...]]:
        """The cells that still count, by where they were said."""
        out: dict[Path, tuple[Pattern, ...]] = {}
        for step in self.steps:
            if step.kind in ("numbers", "categories"):
                own = step.kind == "categories"
                out = {k: v for k, v in out.items() if _is_counted(v) != own}
                out[()] = read_all(step.what, "percent" if own else "mean")
            elif step.kind == "stats by column":
                out |= {p: read_all(w) or () for p, w in _paths(step.what)}
        return out


def _counts_only(what: Any) -> bool:
    """Can all of it stand in a table of counts?"""
    found = read_all(what, "percent")
    slots = [slot for p in found for slot in p.slots]
    return bool(slots) and all(slot.base in COUNTED for slot in slots)


def _find(
    what: Mapping[str, Any], column: str | None, context: Context, path: Path = ()
) -> Found | None:
    """What a dictionary says for this column, in these rows."""
    out = None
    for name, inner in what.items():
        here = (*path, str(name))
        if not isinstance(inner, Mapping):
            out = Found(inner, here, True) if name == column else out
            continue
        for value, own in inner.items():
            if not context.holds(name, value):
                continue
            deeper = (*here, str(value))
            if isinstance(own, Mapping):
                out = _find(own, column, context, deeper) or out
            else:
                out = Found(own, deeper, False)
    return out


def _paths(what: Any, path: Path = ()) -> Iterator[tuple[Path, Any]]:
    """Every end of a dictionary: ``("PARAMCD", "K"), "mean"``."""
    if not isinstance(what, Mapping):
        yield path, what
        return
    for word, inner in what.items():
        yield from _paths(inner, (*path, str(word)))


def _is_counted(cells: Iterable[Pattern]) -> bool:
    """Is this a cell of categories? ``n`` alone can be both, and counts as one."""
    return all(s.base in COUNTED for p in cells for s in p.slots) and not any(
        p.call for p in cells
    )


HEADINGS = ("row", "column", "repeat")


class Steps:
    """The methods that change a table. Each returns a new table."""

    _look: Look
    _all_counts = False
    """Does the whole table hold only counts? Then ``.stats("n (%)")`` is clear."""
    _has_p = False
    """Is there a p-value that a cell of ``.stats()`` can use?"""

    def _with_look(self, look: Look) -> Self:
        raise NotImplementedError

    def _add(self, *steps: Step) -> Self:
        look = Look((*self._look.steps, *steps), self._look.defaults)
        return self._with_look(look)

    def stats(
        self,
        rows: str
        | Callable[..., Any]
        | Sequence[Any]
        | Mapping[str, Any]
        | None = None,
        *,
        categories: str | Sequence[str] | Mapping[str, Any] | None = None,
        zero: str | None = None,
        no_value: str | None = None,
        percent_ci: str | None = None,
        rate_ci: str | None = None,
    ) -> Self:
        """Set the statistics in the cells and their format.

        Write a cell as it should read. ``"Average (SD): mean (sd)"`` also sets the
        label of the row, and ``"{mean:.1f} ({sd:.2f})"`` the number of decimals.

        Args:
            rows: Cells of a numeric column, written as they should read:
                ``"mean (sd)"`` prints ``75.2 (8.59)``. Default: ``n``, ``mean (sd)``,
                ``median`` and ``min, max``.
            categories: Cells of a category, such as sex, of the rows of ``flags``, and
                of ``ts.counts``.
            zero: Text of a cell with a count of 0, printed as written, for example
                ``zero="0 (0.0)"`` or ``zero="-"``. Default: ``0``.
            no_value: Text for a statistic that cannot be calculated, such as the SD of
                one subject, for example ``no_value="-"``. Default: ``NE`` (not
                estimable), with a note that explains it. ``no_value=""`` leaves the
                cell empty.
            percent_ci: Method for the confidence interval of a percent. It has an
                effect only if a cell shows the interval, for example with
                ``categories="% (ci)"``. A note names the method. One of ``"wilson"``,
                ``"exact"``, ``"wald"``, ``"jeffreys"``, ``"agresti-coull"``,
                ``"mid-p"``, ``"blaker"``, ``"wilson corrected"`` or
                ``"wald corrected"``.
            rate_ci: Method for the confidence interval of a rate in ``ts.counts``. A
                note names the method. One of ``"exact"`` (default), ``"byar"``,
                ``"normal"`` or ``"log"``, the normal approximation on the log scale.

        Raises:
            InputError: A statistic does not exist, or does not apply to categories or
                to numbers.
        """
        steps: list[Step] = []
        if not self._has_p:
            for _, one in (*_paths(rows), *_paths(categories)):
                if any(p.has(("stars",)) for p in read_all(one) or ()):
                    raise InputError(
                        f".stats(): {STARS} needs a p-value, and only ts.model() has "
                        "one here. Write .p_values(stars=True)."
                    )
        if rows is not None:
            steps.append(self._rows_step(rows))
        if categories is not None:
            for one in read_all(categories, "percent"):
                _only_counts(one)
            if any(path and _is_counted(c) for path, c in self._look.cells().items()):
                warn(_REPLACED.format(".stats()"))
            steps.append(Step("categories", categories))
        for kind, text in (("zero", zero), ("no value", no_value)):
            if text is not None:
                if not isinstance(text, str):
                    raise InputError(f".stats(): {text!r} must be a text.")
                steps.append(Step(kind, text))
        if percent_ci is not None:
            from .stat.shares import SHARE_INTERVALS

            one_of(percent_ci, SHARE_INTERVALS, ".stats(): percent_ci")
            steps.append(Step("percent ci", percent_ci))
        if rate_ci is not None:
            from .stat.rates import RATE_INTERVALS

            one_of(rate_ci, RATE_INTERVALS, ".stats(): rate_ci")
            steps.append(Step("rate ci", rate_ci))
        if not steps:
            raise InputError(
                ".stats(): say what stands in the cells, for example "
                '.stats("mean (sd)") or .stats(categories="n/N (%)").'
            )
        return self._add(*steps)

    def headings(
        self,
        display: Literal["row", "column", "repeat"] = "column",
        *,
        names: Sequence[str | None] | None = None,
        groups: Literal["columns", "rows"] = "columns",
        levels: int | None = None,
    ) -> Self:
        """Set where the labels of parameters, visits and classes are placed.

        Args:
            display: Position of the labels of tests, visits and classes. One of
                ``"row"``, ``"column"`` or ``"repeat"``.
            names: Headings of these columns, from left to right:
                ``["Parameter", "Visit", "Statistic"]``. Default: the labels of your
                columns. ``None`` for a column leaves it out. ``"row"`` has only one
                column of labels: ``.headings("row", names=["Characteristic"])``.
            groups: Position of the groups of ``by``.
                - ``"columns"``: beside each other.
                - ``"rows"``: below each other, with the statistics, the comparison and
                  the p-value of a group in one row. Needs ``across="stats"``.
            levels: Number of outer levels that get a column of their own. The levels
                below them stay in one column, with their indentation. Default: every
                level has its own column.

        Raises:
            InputError: ``display`` is not one of these, ``levels`` is not a whole
                number above 0, or the number of ``names`` does not match the number of
                columns.
        """
        one_of(display, HEADINGS, ".headings(): display")
        one_of(groups, ("columns", "rows"), ".headings(): groups")
        if isinstance(names, str) or not all(
            n is None or isinstance(n, str) for n in names or ()
        ):
            raise InputError(
                '.headings(): names= is a list of texts, ["Parameter", "Visit"].'
            )
        if names and display == "row" and len(names) > 1:
            raise InputError(
                '.headings(): "row" has only one column of labels, so names= takes one '
                f'heading, [{names[0]!r}]. For {len(names)} columns write "column" or '
                '"repeat".'
            )
        if levels is not None and (
            not isinstance(levels, int) or isinstance(levels, bool) or levels < 1
        ):
            raise InputError(
                f".headings(): {levels!r} is not a number of levels. Write levels=1 "
                "for a column with the outer labels only."
            )
        if levels and display == "row":
            raise InputError(
                '.headings(): levels= counts columns, and "row" has only one. Write '
                f'.headings("column", levels={levels}).'
            )
        what = (display, tuple(names or ()), groups, levels)
        return self._add(Step("headings", what))

    def blank_lines(
        self, after: str | bool = True, *, every: int | None = None
    ) -> Self:
        """Add empty rows between blocks of the table, or after a number of rows.

        Args:
            after: Column of your data, for example ``"AVISIT"``: an empty row is added
                after each of its blocks, and after each block around them. ``True``:
                after each outer block, whatever its column. ``False``: no empty rows.
                This is how every table starts.
            every: Number of rows: ``every=5`` adds an empty row after every 5 rows, and
                ``every=1`` between all rows. The count starts again in each block, and
                an empty row stands between two blocks. Headings do not count.

        Raises:
            InputError: The column makes no blocks in this table, ``every`` is not a
                whole number from 1, or a column stands together with ``every``.
        """
        if every is not None:
            if isinstance(every, bool) or not isinstance(every, int) or every < 1:
                word = f" For a column write .blank_lines({every!r})."
                raise InputError(
                    f".blank_lines(): every={every!r} is not a number of rows from 1."
                    + word * isinstance(every, str)
                )
            if after is not True:
                raise InputError(
                    f".blank_lines(): write after={after!r} or every={every}, not both."
                )
            return self._add(Step("blank lines", every))
        if not isinstance(after, str | bool):
            rows = isinstance(after, int) and after > 0
            instead = f"every {after} rows write every={after}" if rows else (
                "no empty rows write False"
            )
            raise InputError(
                f".blank_lines(): after={after!r} is not a column. For {instead}."
            )
        if isinstance(after, str) and (known := self._block_columns()) is not None:
            self._check_block(after, known)
        return self._add(Step("blank lines", after))

    def _block_columns(self) -> dict[str, int] | None:
        """How many levels each column closes. ``None``: not known before the table."""
        return None

    def _check_block(self, after: str, known: Mapping[str, int]) -> None:
        if after in known:
            return
        names = sorted(known, key=known.__getitem__)
        raise InputError(
            f".blank_lines(): {after!r} makes no block in this table. "
            + nearest(after, names, "Blocks are of")
            + (" " if names else "")
            + "For the outer blocks write .blank_lines(), for a number of rows every=."
        )

    def show_n(self, show: bool | str = True) -> Self:
        """Show or hide the numbers of subjects in the headings.

        They print by default, as ``N = 86`` below the name of each group.

        Args:
            show: ``False`` hides them. A string is the text to print, with ``{n}`` in
                place of the number: ``"(N={n})"``. ``True`` prints ``N = {n}`` again.

        Raises:
            InputError: The string has no ``{n}``.
        """
        from ._texts import counted

        return self._add(Step("show n", counted(show)))

    def texts(
        self,
        texts: Mapping[str, str | None] | None = None,
        *,
        decimal_mark: Literal[".", ","] | None = None,
    ) -> Self:
        """Replace texts of the table: labels, headings and notes.

        Use it as the last step, because it needs the final texts. After
        `ts.subject_data`, it applies to all tables and figures, and texts that one of
        them does not contain are ignored.

        Args:
            texts: Dictionary with the text to replace and the new text:
                ``{"Mean (SD)": "Average (SD)"}``. ``{n}`` in the new text of a group is
                its number of subjects: ``{"Placebo": "Placebo (N = {n})"}``.
            decimal_mark: ``","`` prints 12,5 in place of 12.5, and "1,2; 3,4" for an
                interval. This changes the numbers of the table, not texts from your
                data. Write the texts to replace as they then print, with a comma.

        Raises:
            InputError: The table does not contain the text.
        """
        from ._texts import check

        steps = []
        if decimal_mark is not None:
            one_of(decimal_mark, (".", ","), "decimal_mark")
            steps = [Step("decimal mark", decimal_mark)]
        if texts or not (steps or texts == {}):
            steps.append(Step("texts", tuple(check(texts, ".texts()").items())))
        return self._add(*steps)

    def abbreviations(self, meanings: Mapping[str, str | None] | bool = True) -> Self:
        """Explain abbreviations in the last footnote.

        Without this method, a table explains only what stands in place of a value:
        ``Abbreviation: NE, not estimable.`` ``.abbreviations()`` also explains the
        statistics, such as CI and SD, as many journals ask.

        Args:
            meanings: Dictionary with each abbreviation and its meaning:
                ``{"AE": "adverse event"}``. Without a dictionary, the package
                explains its own statistics. ``None`` as the meaning leaves one out,
                ``False`` removes the footnote. After `ts.subject_data`, a table
                explains only those that it contains.

        Raises:
            InputError: The table does not contain the abbreviation.
        """
        from ._abbreviations import check

        said = check(meanings)
        what = tuple(said.items()) if isinstance(said, dict) else said
        return self._add(Step("abbreviations", what))

    def _rows_step(self, rows: Any) -> Step:
        if isinstance(rows, Mapping):
            for _, one in _ends(rows, ".stats()"):
                read_all(one)
            return Step("stats by column", dict(rows))
        read = read_all(rows)
        used = {s.name for p in read for s in p.slots}
        shares = {"percent", "events", "percent ci", "percent of sum"}
        shares |= {*CUMULATIVE, *BOTH_WAYS}
        if self._all_counts and _counts_only(rows):
            return Step("categories", rows)
        plain = "numbers" not in self._look.defaults
        if plain and used & shares and used <= shares | {"n", "N"}:
            raise InputError(
                f".stats(): {rows!r} is a cell for categories. "
                f"Write .stats(categories={rows!r})."
            )
        cells = self._look.cells().items()
        if any(path and not _is_counted(one) for path, one in cells):
            warn(_REPLACED.format(".stats()"))
        return Step("numbers", rows)

    def precision(
        self,
        what: str | Mapping[str, Any] | None = None,
        *,
        data: int | str | Mapping[str, Any] | None = None,
        date: str | None = None,
        **statistics: str,
    ) -> Self:
        """Set the number of decimals.

        Use ``".1f"`` for one decimal, ``".0%"`` for a percent sign, ``".3g"`` for three
        significant figures, and ``"data+1"`` for one decimal more than the data have.

        Args:
            what: Precision for many statistics at once, in one of the formats above.
                - One format, for example ``".1f"``: for all measured statistics of the
                  table, such as means, SDs and medians. Counts, percentages, ratios and
                  p-values do not change.
                - A dictionary with the precision of each column, for example
                  ``{"WEIGHTBL": ".2f"}``. For a category, it applies to the
                  percentages.
                - A nested dictionary for one value of a column, such as one laboratory
                  test: ``{"PARAMCD": {"K": ".2f"}}``.
            data: Number of decimals in the data. The mean is then shown with one more,
                the SD with two more, and minimum and maximum with the same number. By
                default, it is detected from the values. Set it if that is not possible,
                for example after a conversion of units.
            date: How a date is written, with the codes of Python: ``"%d %b %Y"`` gives
                17 Jan 2024. Default: ``"%Y-%m-%d"``, which gives 2024-01-17.
            **statistics: Precision of single statistics, passed by name:
                ``.precision(mean=".2f", sd=".3f")``. Statistics that you do not name
                keep their precision. In a name with a space or a hyphen, use ``_``:
                ``geometric_mean``.

        Raises:
            InputError: The precision or the statistic does not exist, or it does not
                apply, such as decimals for a count.
        """
        named = {k.replace("_", " "): v for k, v in statistics.items()}
        spelled = {"%": "percent", "event free": "event-free", "follow up": "follow-up"}
        named = {spelled.get(k, k): v for k, v in named.items()}
        for name in named:
            if not is_statistic(name):
                near = nearest(name, NAMES, "Some are")
                # AGE is a column: "Did you mean 'range'?" would not help
                far = near.startswith("Did") and name[0] != near.split("'")[1][0]
                near = "" if far and name not in OTHER_NAMES else near
                raise InputError(
                    f".precision(): {name!r} is not a statistic. For a column of your "
                    f"data write {{{name!r}: ...}}. {near}".rstrip()
                )
        if isinstance(what, Mapping) and named:
            raise InputError(
                ".precision(): write two steps, one for the statistics and one for "
                "your data."
            )
        ends = _ends(what, ".precision()") if what is not None else []
        for text in [*named.values(), *(text for _, text in ends)]:
            _check_precision(text)
        for name, text in named.items():
            _check_fits(name, text)
        self._check_written_digits(set(named), [path for path, _ in ends])
        general = isinstance(what, str) or any(
            n == "ci" or kind_of(n) in MEASURED for n in named
        )
        if general and any(s.kind == "precision by column" for s in self._look.steps):
            warn(_REPLACED.format(".precision()"))
        steps = []
        if data is not None:
            _check_data(data)
            steps.append(Step("data", data))
        if date is not None:
            steps.append(Step("date style", _check_date_style(date)))
        if isinstance(what, Mapping):
            steps.append(Step("precision by column", dict(what)))
        elif what is not None:
            steps.append(Step("precision of all", what))
        if named:
            steps.append(Step("precision", named))
        if not steps:
            raise InputError(
                ".precision(): say how exact, for example .precision(sd='data+1') "
                "or .precision({'weight': '.2f'})."
            )
        return self._add(*steps)

    def _check_written_digits(self, names: set[str], paths: Iterable[Path]) -> None:
        """Digits in braces are final. Do not ignore a later step in silence."""
        cells = self._look.cells()
        for one in (p for many in cells.values() for p in many):
            for slot in one.slots:
                said = {slot.base} | ({"ci"} if slot.name != slot.base else set())
                if slot.precision and said & names:
                    _stop_at_digits(one, slot)
        for path in paths:
            own = cells.get(path, cells.get((), ()))
            measured = [
                (p, s) for p in own for s in p.slots if kind_of(s.name) in MEASURED
            ]
            if measured and all(slot.precision for _, slot in measured):
                _stop_at_digits(*measured[0])

    def pipe(self, function: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Pass the table to a function: ``.pipe(house_style)``.

        ``table.pipe(f)`` is the same as ``f(table)``, but can be part of a chain of
        methods.

        Args:
            function: Function that receives the table as its first argument.
                ``.pipe()`` returns what the function returns.
            *args: Positional arguments, passed after the table:
                ``.pipe(show, "n", "median")`` is ``show(table, "n", "median")``.
            **kwargs: Keyword arguments: ``.pipe(decimals, mean=2)`` is
                ``decimals(table, mean=2)``.

        Returns:
            The return value of the function.
        """
        return function(self, *args, **kwargs)


_REPLACED = (
    "{}: this general step comes after one for single columns and replaces it. "
    "Write the general rule first, then the exception."
)


def _ends(what: Any, word: str) -> list[tuple[Path, Any]]:
    out = [*_paths(what)]
    if not out or (isinstance(what, Mapping) and _is_hollow(what)):
        raise InputError(f"{word}: the dictionary {what!r} says nothing.")
    return out


def _is_hollow(what: Mapping[Any, Any]) -> bool:
    """Is there an empty dictionary inside?"""
    inner = [v for v in what.values() if isinstance(v, Mapping)]
    return not what or any(map(_is_hollow, inner))


def _stop_at_digits(cell: Pattern, slot: Slot) -> None:
    raise InputError(
        f".precision(): {slot.base} is fixed at {slot.precision} "
        f"in .stats({cell.text!r}). Change it there."
    )


def _only_counts(pattern: Pattern) -> None:
    if pattern.call is not None:
        raise InputError(
            ".stats(categories=): your user-defined function gets numbers, and "
            "categories "
            "have none."
        )
    for slot in pattern.slots:
        if slot.base not in (*COUNTED, *SUMS):
            raise InputError(
                f".stats(categories=): {slot.base!r} needs numbers, and categories "
                "have none. Use n, N, %, cumulative n, cumulative %, events, ci."
            )


def star_limits(stars: Any) -> tuple[float, ...]:
    """The limits of ``stars=``, the largest first. Empty: no stars."""
    if stars is None or isinstance(stars, bool):
        return LIMITS if stars else ()
    many = [*stars] if isinstance(stars, Iterable) else []
    fine = all(isinstance(x, int | float) and 0 < x < 1 for x in many)
    if not many or not fine or len({*many}) < len(many):
        raise InputError(
            f"stars={stars!r} is not clear. Write stars=True, or a list of your limits "
            "between 0 and 1: stars=[0.05, 0.01, 0.001]."
        )
    return tuple(sorted(map(float, many), reverse=True))


def _check_fits(name: str, text: str) -> None:
    """Precisions that would do nothing, or nothing that makes sense."""
    if name == "stars":
        raise InputError(
            ".precision(): stars have no decimals. For other limits write "
            ".p_values(stars=[0.05, 0.01, 0.001])."
        )
    kind = CENTRE if name == "ci" else kind_of(name)
    if kind == WHOLE:
        raise InputError(f".precision(): {name} is a whole number and has no decimals.")
    if kind not in (SHARE, "cv", "effect") and name != "ci":
        check_percent(name, text)
    if text.startswith("data") and kind not in (CENTRE, SPREAD, SAME, "effect"):
        raise InputError(
            f".precision(): {name} does not come from the decimals of your data. "
            "Write for example '.1f'."
        )


def check_percent(name: str, text: str) -> None:
    """The sign is for percents. A mean of 75.2% would be wrong."""
    if text.endswith("%"):
        raise InputError(
            f".precision(): {name} is no percent, so {text!r} does not fit. "
            f"Write {_without_sign(text)!r}."
        )


def _check_precision(text: Any) -> None:
    if is_precision(text):
        return
    if isinstance(text, int) and not isinstance(text, bool):
        raise InputError(
            f".precision(): {text} is not a precision. Write '.{text}f' for {text} "
            f"decimals in the table, or data={text} if your data have {text} decimals."
        )
    raise InputError(
        f".precision(): {text!r} is not a precision. "
        "Write for example '.1f', '.0%', '.3g' or 'data+1'."
    )


def _check_date_style(text: Any) -> str:
    if not isinstance(text, str) or not re.search(r"%[A-Za-z]", text):
        raise InputError(
            f".precision(date=): {text!r} is not the style of a date. "
            "Write for example '%d %b %Y' for 17 Jan 2024."
        )
    return text


def _check_data(data: Any) -> None:
    for _, one in _ends(data, ".precision(data=)"):
        ok = isinstance(one, int) and not isinstance(one, bool) and 0 <= one <= 12
        if not ok and not (isinstance(one, str) and data is one):
            raise InputError(
                f".precision(data=): {one!r} is not a number of decimals. "
                "Write a number from 0 to 12, or the name of a column that holds it."
            )


def default_places(precision: str, own: Places) -> int | None:
    """Decimals of the three default words, ``None`` for a written precision."""
    return {CENTRE: own.centre, SPREAD: own.spread, SAME: own.same}.get(precision)
