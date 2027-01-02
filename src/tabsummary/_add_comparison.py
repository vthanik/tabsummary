"""The columns of ``.add_comparison()``: treatments against each other.

`_compare.py` calculates. This file says who is compared with whom, in which rows, and
where the numbers stand.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from itertools import combinations
from typing import Any

import numpy as np

from . import _compare
from ._add_model import _few as few_whole
from ._adjust import (
    Way,
    columns_of,
    first_ten,
    listed,
    without,
    without_stratum,
)
from ._arrange import (
    ACROSS,
    WHOLE,
    WORDS,
    Arranged,
    Beside,
    Body,
    ColumnStep,
    Line,
    Pairs,
    Part,
    RowStep,
    Side,
)
from ._arrange import VARIABLES as BESIDE
from ._arrange import Asked as Places
from ._board import NO_VALUE, Board, Column, Have
from ._cells import Cut, Records
from ._compare import (
    CORRECTIONS,
    MEASURES,
    NO_TEST,
    Measure,
    Pair,
    Plan,
    Source,
    Tested,
)
from ._compared import Question, question_of
from ._comparison_notes import EVERYBODY, FEW, Notes, Spot, of_counts, without_p
from ._comparison_words import (
    EXAMPLE,
    INSIDE_STRATA,
    METHODS,
    OF_MEANS,
    PAIRED_TESTS,
    STEP,
    Asked,
    Effect,
    Tests,
    kinds_of_test,
    read_tests,
    read_words,
)
from ._data import text_of
from ._errors import InputError, nearest
from ._explain import Behind
from ._groups import JOINED, SINGLE, many
from ._interaction import beside, interaction, outside
from ._paired import Paired
from ._text_classes import check_text, is_text, used_as_classes
from ._words import Pattern, ci, read
from .stat._answer import AS_NUMBER, Answer

ROW, VARIABLE = "row", "variable"
TREATMENTS, ROWS, TABLE = "treatments", "rows", "table"
"""``across=``: the p-values that are corrected together."""
P, INTERACTION = "p-value", "interaction p-value"
OF_INTERACTION = ("difference", "mean ratio", "odds ratio", "hazard ratio")
RISK = "risk ratio"
MEDIANS = "Medians: not compared."
ALL_OF = {
    "numbers": "numeric variables", "table": "percentages", "share": "percentages",
    "survival": "times to an event", "rate": "rates",
}  # fmt: skip
"""What the rows hold, in a note on many of them."""


# ---- what the user asks for


@dataclass(frozen=True)
class Comparison(ColumnStep):
    """``.add_comparison()``."""

    asked: Asked
    treatment: str
    """The variable whose values are compared."""
    to: tuple[str, ...] = ()
    """The references."""
    groups: tuple[str, ...] | None = None
    tests: Tests = ()
    covariates: tuple[str, ...] = ()
    strata: tuple[str, ...] = ()
    p_adjust: str | None = None
    each: str | None = None
    across: str = TREATMENTS
    inside: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    """The treatments that each class holds, ``{"Any dose": ("Low", "High")}``."""

    def start(self, table: Arranged) -> Beside:
        return _Comparison(table, self)

    @property
    def paired(self) -> dict[str, str]:
        """The test of treatments that share subjects, for each kind of row."""
        said = self.tests.values() if isinstance(self.tests, Mapping) else self.tests
        found = [x for x in said if isinstance(x, str) and x in PAIRED_TESTS]
        return {PAIRED_TESTS[x]: x for x in found}

    def pairs(self, names: Iterable[str]) -> list[tuple[str, str]]:
        """Who of these is compared with whom. Each pair stands once.

        A class is not compared with its own part, if it has another reference.
        """
        names, out = [*names], dict[tuple[str, str], None]()
        for to in self.to:
            for one in names:
                wanted = self.groups is None or one in self.groups
                inside = self.inside.get(one, ())
                wanted = wanted and not (to in inside and {*self.to} - {*inside})
                if wanted and one != to and to in names and (to, one) not in out:
                    out[one, to] = None
        return [*out]


def read_comparison(
    words: Sequence[Any], records: Records, places: Places, row_groups: Sequence[str],
    by: Sequence[str], said: Mapping[str, Any],
) -> Comparison:  # fmt: skip
    """Check all words of the step."""
    _check_across(said["across"])
    strata = _names(said["strata"], "strata=", records)
    covariates = _names(said["covariates"], "covariates=", records)
    for name in dict.fromkeys(c for term in covariates for c in columns_of(term)):
        if name not in records.levels and is_text(records, name, "covariates="):
            check_text(records, name, "covariates=")
    asked = read_words(words, bool(strata))
    to, groups = _references(said["reference"]), _group_names(said["groups"])
    treatment = _treatment(records, places, row_groups, by, to)
    labels = _labels(records, treatment, places)
    cuts = records.cuts(treatment, "columns=")
    for one in to:
        _check_label(one, labels, "reference=:")
    if groups is not None:
        for one in groups:
            if labels.get(one) != JOINED:
                _check_label(one, labels, "groups=:")
        joined = [g for g in groups if labels[g] == JOINED]
        _check_joined(joined, to, asked, cuts)
        alone = len(to) < 2 and len({*groups} - {*to}) < (1 if to else 2)
        if alone or not groups:
            raise InputError(
                f"{STEP}: groups= names who is compared, and one treatment alone has "
                'nobody beside it. Write reference="Placebo" too, or two treatments.'
            )
    step = Comparison(
        asked, treatment, to, groups, read_tests(said["tests"]), covariates, strata,
        said["p_adjust"], said["each"], said["across"],
        {k: one.parts for k, one in cuts.items() if one.kind == JOINED},
    )  # fmt: skip
    _check_to(step, labels)
    _check_model(step)
    _check_p(step)
    _check_several(step, labels)
    if asked.interaction and not places.subgroups:
        raise InputError(
            f'{STEP}: an "interaction p-value" asks whether the subgroups differ, and '
            'the table has none. Write subgroups=["sex"] in table().'
        )
    return step


def _references(said: Any) -> tuple[str, ...]:
    """``reference="Placebo"`` is the same as ``reference=["Placebo"]``."""
    names = (said,) if isinstance(said, str) else () if said is None else said
    if not isinstance(names, list | tuple) or not all(
        isinstance(one, str) for one in names
    ):
        raise InputError(
            f"{STEP}: reference= is the treatment to compare with, written as text: "
            f'reference="Placebo", or a list of several, not {said!r}.'
        )
    if said is not None and not names:
        raise InputError(
            f'{STEP}: reference= is an empty list. Write reference="Placebo".'
        )
    if twice := [one for one in names if names.count(one) > 1]:
        raise InputError(f"{STEP}: reference= names {twice[0]!r} twice. Write it once.")
    return tuple(names)


def _group_names(said: Any) -> tuple[str, ...] | None:
    """The treatments of ``groups=``."""
    if said is None or isinstance(said, str):
        return None if said is None else (said,)
    if isinstance(said, Iterable) and not isinstance(said, Mapping):
        names = tuple(said)
        if all(isinstance(one, str) for one in names):
            return names
    raise InputError(
        f"{STEP}: groups= names treatments as text, "
        f'groups=["Low Dose", "High Dose"], not {said!r}.'
    )


def _names(said: Any, word: str, records: Records) -> tuple[str, ...]:
    if said is None:
        return ()
    names = [said] if isinstance(said, str) else said
    if isinstance(names, Mapping) or not isinstance(names, Sequence):
        raise InputError(
            f"{word}: write the name of a variable or a list, not {said!r}."
        )
    for name in names:
        for one in columns_of(name) if isinstance(name, str) else [name]:
            records.need(one, word)
            file = records.data if one in records.data.names else records.table
            if not (file.codes(one, word)[0] >= 0).any():
                raise InputError(
                    f"{word}: {one} has no values. Leave it out, or write another "
                    "variable."
                )
    return tuple(names)


def _treatment(
    records: Records, places: Places, row_groups: Sequence[str], by: Sequence[str],
    to: Sequence[str],
) -> str:  # fmt: skip
    """The variable with the treatments. They must stand beside each other."""
    if BESIDE in places.columns:
        raise InputError(
            f"{STEP}: with variables_in_columns=True the numeric variables stand "
            "beside each other, and no place is left for a comparison. Put the "
            "treatment into columns=."
        )
    own = [n for n in places.columns if n not in WORDS and records.of_subject(n)]
    mine = [name for name in by if name in own]
    elsewhere = {
        "pages=": places.pages, "row_groups=": row_groups,
        "subgroups=": places.subgroups,
    }  # fmt: skip
    for word, names in elsewhere.items():
        for name in names:
            if not mine and (name in by or (not own and records.of_subject(name))):
                raise InputError(
                    f"{STEP}: {name} stands in {word} and a comparison needs the "
                    "treatments beside each other. Move the treatment to the columns: "
                    f'columns="{name}".'
                )
    found = mine or own
    beside = [n for n in places.columns if n not in WORDS]
    if not found and beside and not records.crossover:
        raise InputError(
            f"{STEP}: a subject has records with several values of {beside[0]}, so "
            "these columns do not hold different subjects. Put the treatment into "
            "columns=. If this is the treatment of a crossover trial, write "
            f'subject_data(..., by="{beside[0]}", crossover=True), and here a paired '
            'test, such as tests="paired t test".'
        )
    if not found:
        raise InputError(
            f"{STEP}: no treatments stand beside each other in this table. Write the "
            'column with the treatment in table(columns="treatment").'
        )
    holds = (n for n in found if {*to} <= {*records.cuts(n, "columns=")})
    return next(holds, found[0])


def _labels(records: Records, name: str, places: Places) -> dict[str, str]:
    """The headings of the treatments, and what each one is."""
    out = {k: cut.kind for k, cut in records.cuts(name, "columns=").items()}
    if places.whose_total == name and places.total is not None:
        out[places.total] = "total"
    return out


def _check_label(said: Any, labels: Mapping[str, str], word: str) -> None:
    single = [name for name, kind in labels.items() if kind == SINGLE]
    if said in single:
        return
    if said in labels:
        raise InputError(
            f"{word} {said!r} holds the subjects of other columns, so it takes no part "
            f"in a comparison. Compare {listed(map(repr, single))}."
        )
    raise InputError(
        f"{word} there is no treatment {said!r}. "
        + nearest(said, single, "The treatments are")
    )


def _check_joined(
    joined: Sequence[str], to: Sequence[str], asked: Asked, cuts: Mapping[str, Cut]
) -> None:
    """A class that holds other ones can only stand against the reference."""
    if joined and not to:
        inside = {part for name in joined for part in cuts[name].parts}
        outside = [k for k, cut in cuts.items() if cut.kind == SINGLE]
        outside = [k for k in outside if k not in inside]
        raise InputError(
            f"{STEP}: groups= names {joined[0]!r}, which holds the subjects of other "
            "columns"
            + (f'. Write what to compare it with: reference="{outside[0]}".' if outside
               else ", and no treatment is outside of it. Leave it out.")
        )  # fmt: skip
    if joined and asked.adjusted:
        raise InputError(
            f'{STEP}: an "adjusted mean" comes from one model with all treatments, '
            f"and {joined[0]!r} holds the subjects of other columns. Leave it out of "
            'groups=, or leave "adjusted mean" out.'
        )


def _check_to(step: Comparison, labels: Mapping[str, str]) -> None:
    """An effect needs to know what is subtracted."""
    asked, single = step.asked, [k for k, kind in labels.items() if kind == SINGLE]
    if len(single) < 2:
        raise InputError(
            f"{STEP}: {step.treatment} has only one treatment in this table, "
            f"{listed(map(repr, single))}. A comparison needs two."
        )
    if step.to:
        return
    first = next((one.said for one in asked.effects), None)
    first = first or (INTERACTION if asked.interaction else None)
    if first is not None:
        raise InputError(
            f"{STEP}: {first!r} needs reference=, the treatment to compare with: "
            f'reference="{single[0]}".'
        )
    if step.p_adjust is not None and step.across == TREATMENTS:
        raise InputError(
            f"{STEP}: p_adjust= is for several treatments that are compared with "
            f'one. Write reference="{single[0]}". To correct for the number of rows '
            'write across="rows".'
        )


def _check_several(step: Comparison, labels: Mapping[str, str]) -> None:
    """One p-value needs no correction, and a note must not claim one."""
    single = [k for k, kind in labels.items() if kind == SINGLE]
    pairs = step.pairs([*single, *(g for g in step.groups or () if g not in single)])
    if step.across != TREATMENTS or step.p_adjust is None:
        return
    if step.p_adjust == "dunnett" and len(step.to) > 1:
        raise InputError(
            f'{STEP}: p_adjust="dunnett" compares all treatments with one '
            f'reference, and reference= names {len(step.to)}. Write p_adjust="holm", '
            f'or reference="{step.to[0]}".'
        )
    if len(pairs) == 1:
        raise InputError(
            f"{STEP}: p_adjust= corrects the p-values of one row for the number of "
            f"treatments, and here only {pairs[0][0]!r} is compared with "
            f"{pairs[0][1]!r}. "
            "Leave p_adjust= out. To correct for the number of rows write "
            'across="rows".'
        )


def _check_model(step: Comparison) -> None:
    names = [c for term in step.covariates for c in columns_of(term)]
    if step.treatment in (*names, *step.strata):
        raise InputError(
            f"{STEP}: {step.treatment} is the treatment itself. Leave it out of "
            "covariates= and strata=."
        )
    if both := {*names} & {*step.strata}:
        raise InputError(f"{STEP}: {min(both)} is in strata= and in covariates=.")
    way = "covariates=" if names else "strata="
    if step.asked.adjusted and not (names or step.strata):
        raise InputError(
            f'{STEP}: an "adjusted mean" needs a model. Write the variables to adjust '
            'for: covariates=["baseline"].'
        )
    for effect in step.asked.effects:
        if effect.method is None or not (names or step.strata):
            continue
        if names or effect.method in ("welch", "pooled"):
            raise InputError(
                f"{STEP}: with {way} the interval comes from the model, so "
                f'{effect.method!r} says nothing. Write "{effect.text}".'
            )
    if step.paired and (names or step.strata):
        raise InputError(
            f"{STEP}: the {next(iter(step.paired.values()))} compares inside each "
            f"subject, and knows no {way}. Leave {way} out."
        )


def _check_across(said: Any) -> None:
    if said not in (TREATMENTS, ROWS, TABLE):
        raise InputError(
            f'{STEP}: across= is "treatments" to correct for the treatments in a row, '
            f'"rows" for the rows of each treatment, or "table" for all p-values of '
            f"the table, not {said!r}."
        )


def _check_p(step: Comparison) -> None:
    if step.each not in (None, ROW, VARIABLE):
        raise InputError(
            f'{STEP}: each= is "row" for a p-value in each row, or "variable" for one '
            f"p-value for all values of a variable, not {step.each!r}."
        )
    if step.p_adjust is not None and step.p_adjust not in CORRECTIONS:
        raise InputError(
            f"{STEP}: there is no p_adjust={step.p_adjust!r}. "
            + nearest(step.p_adjust, CORRECTIONS, "Write one of")
        )
    if step.across != TREATMENTS and step.p_adjust in (None, "dunnett"):
        why = "says which p-values are corrected, and p_adjust= how"
        if step.p_adjust:
            why = 'does not go with "dunnett", which compares the means of one row'
        raise InputError(
            f'{STEP}: across="{step.across}" {why}. Write p_adjust="holm", '
            f'across="{step.across}".'
        )
    if step.asked.p:
        return
    said = {
        "tests=": bool(step.tests) and not step.paired,
        "each=": step.each is not None, "p_adjust=": step.p_adjust is not None,
    }  # fmt: skip
    for word, used in said.items():
        if used:
            raise InputError(
                f'{STEP}: {word} is for p-values, and none is asked for. Add "p-value".'
            )


# ---- one table


@dataclass(frozen=True)
class Among:
    """Treatments that stand beside each other, for example those of the women."""

    above: Pairs
    """The other variables of the data and their values here."""
    everybody: tuple[Side, ...]
    """All treatments, without the classes that hold several of them."""
    sides: tuple[Side, ...]
    """Those that ``groups=`` and ``reference=`` name."""
    pairs: tuple[tuple[Side, Side], ...]

    @property
    def whom(self) -> tuple[str, ...]:
        """Whom the only p-value compares, if these are not all treatments.

        ``("High", "against Placebo")``, or ``("Low and High",)`` without
        ``reference=``.
        """
        sides = self.pairs[0] if self.pairs else self.sides
        every = {side.key for side in self.everybody}
        if len(self.pairs) > 1 or {side.key for side in sides} == every:
            return ()
        names = [side.names[0] for side in sides]
        return (names[0], f"against {names[1]}") if self.pairs else (listed(names),)


@dataclass
class Thing:
    """What one p-value is about: the rows of a numeric variable, or one value."""

    source: Source
    lines: list[Line]
    around: list[Line]
    """The list that holds the rows. More of them can stand behind."""
    heading: Line | None = None
    """The line above, if it belongs to these rows alone."""
    adjusted: list[Line] = field(default_factory=list)

    def add_adjusted(self) -> None:
        """Put the adjusted means behind the other statistics."""
        at = [i + 1 for i, x in enumerate(self.around) if x is self.lines[-1]]
        place = at[0] if at else len(self.around)
        self.around[place:place] = self.adjusted

    @property
    def names(self) -> tuple[str, ...]:
        """The statistics of all its rows."""
        return tuple(dict.fromkeys(n for one in self.lines for n in one.source.names))

    def line_of(self, measure: str, time: str | None = None) -> Line | None:
        """The row where this effect stands."""
        kind = self.source.kind
        if kind == "numbers":
            beside = MEASURES[kind][measure].beside
            own = (one for one in self.lines if beside in one.source.names)
            return next(own, None)
        if kind == "survival":
            word = _compare.SHOWS.get(measure)
            for one in self.lines:
                if word in one.source.names and time in (None, one.source.level):
                    return one
            return self.lines[0]
        shown = (one for one in self.lines if "percent" in one.source.names)
        return next(shown, self.lines[0])


def _same(source: Source) -> tuple[Any, ...]:
    """The same for all rows of one thing, such as a percentage and its interval."""
    level = None if source.kind == "survival" else source.level
    return source.kind, source.column, level, source.label


def _things(lines: list[Line], above: Line | None = None) -> Iterator[Thing]:
    """What can be compared among these rows, in their order."""
    own = None if above is None or above.source is None else _same(above.source)
    found: dict[Any, Thing] = {}
    for one in lines:
        if one.unseen is not None:
            yield Thing(one.unseen.source, [one.unseen], lines, one)
        if one.source is not None and (key := _same(one.source)) != own:
            if key not in found:
                found[key] = Thing(one.source, [], lines)
            found[key].lines.append(one)
    if above is not None and above.source is None and len(found) == 1:
        next(iter(found.values())).heading = above
    yield from found.values()
    for one in lines:
        yield from _things(one.below, one)


def _values(heading: Line) -> list[Line]:
    """The rows of the values below a heading, without ``Missing``."""
    return [one for one in heading.below if one.source and one.source.kind == "share"]


def _joined(things: Sequence[Thing], lines: list[Line]) -> list[Thing]:
    """All rows of a survival step are about one thing."""
    out: list[Thing] = []
    first: Thing | None = None
    for one in things:
        if one.source.kind != "survival":
            out.append(one)
        elif first is None:
            whole = len(lines) == 1 and lines[0].source is None
            around = lines[0].below if whole else lines
            first = Thing(one.source, [*one.lines], around)
            out.append(first)
        else:
            first.lines += one.lines
    return out


TOO_LARGE = "too large for these counts"
"""So an exact method of ``ts.stat`` ends that would take too long."""
ADVICE = re.compile(
    r"""\s*((Use (method=)?|method=)["'][^.]*|Name another one in reference=|"""
    r"""Write the window of time[^.]*|"""
    r"""Leave one( of them)? out)\."""
)
"""For the person who writes the program. A reader of the table cannot follow it."""


@contextmanager
def _in_our_words() -> Iterator[None]:
    """A hint of ``ts.stat`` names its own word. Here the method stands in the text."""
    try:
        yield
    except InputError as error:
        text = re.sub(
            r'Use method="([\w -]+)"', r'Write "(\1 ci)" behind the name', str(error)
        )
        raise InputError(text) from error


@dataclass(frozen=True)
class Here:
    """One row group or subgroup of the table, for the treatments of one heading."""

    body: Body
    scope: Pairs
    among: Among
    ask: Question
    way: Way

    @property
    def board(self) -> Board:
        return self.body.board

    @property
    def columns(self) -> dict[Pairs, str]:
        """The column of the table where each treatment stands."""
        both = zip(self.board.columns, self.body.leaves, strict=True)
        return {leaf.splits: c.key for c, leaf in both if not leaf.is_whole}

    @property
    def is_part(self) -> bool:
        """Is it a page, a row group or a subgroup? It can be too small to answer."""
        return bool(self.scope)


@dataclass
class Attempt:
    """An answer for one part of the table."""

    failed: bool = False


class _Comparison(Beside):
    """What stands beside the rows of one table."""

    def __init__(self, table: Arranged, step: Comparison) -> None:
        self.table, self.step, self.asked = table, step, step.asked
        if step.asked.adjusted and table.across:
            raise InputError(
                f'{STEP}: an "adjusted mean" is a row, and with stats_in_columns=True '
                "each statistic has a column. Leave one of them out."
            )
        self.below = not table.asked.subgroups and not table.across
        """Does the comparison of two curves stand below their rows?"""
        self.kinds = self._kinds()
        """The kinds of all rows, the same on every page and in every part."""
        self._check_each_row()
        self.made: list[tuple[Board, list[Among]]] = []
        """The pages."""
        self.measures: dict[str, dict[str, Measure]] = {}
        """What each effect is, in the rows of all pages."""
        self.has: set[str] = set()
        """The kinds of p-values that some row has."""
        self.shown: set[str] = set()
        """The statistics of all rows."""
        self.done: set[str] = set()
        """The words that did something."""
        self.refused: dict[str, str] = {}
        """Effects that no row has, and why."""
        self.failed: dict[Any, InputError] = {}
        """What had no answer in a part of the table, and why."""
        self.answered: set[Any] = set()
        """What had an answer in one part at least."""
        self.shares_subjects = False
        self.left_out: dict[str, None] = {}
        """Covariates that have rows of their own."""
        self.most = 0
        """The number of p-values on the page that has the most."""
        self.alone: set[str | None] = set()
        """Variables with one value in the rows: yes against all others, never alone."""

    def _kinds(self) -> set[str]:
        """``"table"`` only if one test looks at all values of a variable."""
        found: set[str] = set()
        for step in self.table.steps:
            whole = self._is_whole(step)
            found |= step.kinds if whole else step.kinds - {"table"}
        return found

    # ---- who with whom

    def page(self, board: Board, page: Pairs) -> None:
        self.among = self._among(page)
        self.board = board
        self.made.append((board, self.among))
        self.used: dict[tuple[str, str], dict[tuple[str, str], str]] = {}
        """The rows of each test and each adjustment, the kind of their place, and what
        they hold: ``"numbers"``."""
        self.has_p: dict[Spot, bool] = {}
        """Is the p-value of this cell known?"""
        self.by_counts: dict[Spot, bool] = {}
        """For "chi-square or fisher": has the cell an expected count below 5?"""
        self.named: dict[str, list[str]] = {}
        """The rows of a variable that ``tests=`` names."""
        self.tested: list[tuple[Line, str, Here, Thing, Tested]] = []
        """The p-values of the page, and where they stand."""
        self.notes = Notes(board)
        self.few: dict[str, dict[str, None]] = {}
        """Rows with small counts, and the row groups and subgroups where it is so."""
        self.how: dict[str, dict[str, None]] = {}
        """The tests of the interaction with each kind of subgroups."""
        self.found: dict[Pairs, list[tuple[Thing, Here]]] = {}

    def _among(self, page: Pairs) -> list[Among]:
        table, step = self.table, self.step
        own: dict[Pairs, dict[str, Side]] = {}
        for leaf in table.leaves:
            splits = leaf.splits
            label = dict(splits).get(step.treatment)
            if leaf.is_whole or label is None:
                continue
            cut = table.cut(table.first, step.treatment, label)
            above = tuple(p for p in splits if p[0] != step.treatment)
            asked = cut.kind == JOINED and label in (step.groups or ())
            if not (cut.kind == SINGLE or asked) or label in own.get(above, {}):
                continue
            names = (label, *(value for _, value in above))
            group = table.first.group(
                names, cut.kind, table.who(page + table.subjects_only(splits))
            )
            own.setdefault(above, {})[label] = Side(
                names, cut.kind, group.members, (), splits
            )
        return [self._pairs(above, sides) for above, sides in own.items()]

    def _pairs(self, above: Pairs, own: dict[str, Side]) -> Among:
        step = self.step
        wanted = step.groups or tuple(own)
        sides = [side for label, side in own.items() if label in {*wanted, *step.to}]
        pairs = [(own[one], own[to]) for one, to in step.pairs(own)]
        self._check_apart(pairs or [*combinations(sides, 2)])
        everybody = (*(side for side in own.values() if side.kind == SINGLE),)
        return Among(above, everybody, (*sides,), (*pairs,))

    def _check_apart(self, pairs: Sequence[tuple[Side, Side]]) -> None:
        both = next((p for p in pairs if (p[0].members & p[1].members).any()), None)
        if both is None:
            return
        self.shares_subjects = True
        g, ref = (side.names[0] for side in both)
        if both[0].kind == JOINED:
            raise InputError(
                f"{STEP}: {g!r} holds subjects of {ref!r} too, so the two cannot be "
                f"compared. Leave {g!r} out of groups=."
            )
        if not self.step.paired:
            raise InputError(
                f"{STEP}: {g!r} and {ref!r} share subjects, as in a crossover, so "
                "they need a paired test. Write "
                'tests="paired t test" for means, "signed rank" for their ranks, or '
                '"mcnemar" for percentages.'
            )
        if not self.step.to:
            raise InputError(
                f"{STEP}: a paired test compares two treatments. Write "
                f'reference="{ref}".'
            )

    # ---- the rows

    def _per_variable(self, name: str | None) -> bool:
        """One p-value for all values of a variable?"""
        if name is None:
            return False
        if self.step.each is not None:
            return self.step.each == VARIABLE
        if self._ordered_test(name):
            return True
        return self.table.is_subject(name) and not self.step.paired

    def _ordered_test(self, name: str) -> str | None:
        """The test of this variable, if it compares all categories in their order."""
        said = self.step.tests
        if isinstance(said, Mapping):
            own = [said[x] for x in (name, self._label(name)) if x in said][:1]
        else:  # "wilcoxon" is for the numbers of this table, if it has some
            numbers = any("numbers" in one.kinds for one in self.table.steps)
            own = [x for x in said if not (numbers and "numbers" in _kinds_of(x))]
        return next((x for x in own if x in _compare.ORDERED), None)

    def _check_each_row(self) -> None:
        """A single category has no order."""
        if self.step.each != ROW:
            return
        for step in self.table.steps:
            test = self._ordered_test(step.variables[0]) if step.by_value else None
            if test is not None:
                name = step.variables[0]
                raise InputError(
                    f"{STEP}: the test {test!r} compares all categories of {name} in "
                    f'their order, and each="row" tests each category alone. Leave '
                    f'each= out: .add_comparison("p-value", tests={{"{name}": '
                    f'"{test}"}}). {_for_each_row()}'
                )

    def needs_heading(self, part: Part) -> bool:
        return self.asked.p and any(map(self._is_whole, part.steps))

    def _is_whole(self, step: RowStep) -> bool:
        """Does one test look at all values of the variable of this step?"""
        return step.by_value and self._per_variable(step.variables[0])

    def rows(
        self, body: Body, scope: Pairs, made: Sequence[tuple[RowStep, list[Line]]]
    ) -> None:
        found = []
        for step, lines in made:
            self._check_base(step)
            found += _joined([*_things(lines)], lines)
        self.shown |= {name for one in found for name in one.names}
        self.alone = {
            one.source.column for one in found
            if one.source.kind == "table" and not one.source.hides
            and len(_values(one.lines[0])) < 2
        }  # fmt: skip
        kept = self.found.setdefault(scope, [])
        look = body.board.look
        for thing in found:
            if self._is_covariate(thing):
                continue
            for among in self.among:
                here = self._here(body, scope, among)
                kept.append((thing, here))
                with _in_our_words():
                    self._compare(here, thing)
                    self._note_strata(here, thing)
            thing.add_adjusted()
        body.board.look = look

    def _check_base(self, step: RowStep) -> None:
        """Row percentages add up over the treatments, so they have no difference."""
        if not self.asked.effects or step.denominator != ACROSS:
            return
        among = next(iter(self.among), None)
        if among is None or self.step.treatment in dict(
            self.table.row_total(among.everybody[0].splits)
        ):
            return
        raise InputError(
            f"{STEP}: with denominator={ACROSS} the percentages of a row add up over "
            "the treatments, so a difference of them says nothing. Write "
            f'denominator={WHOLE}, or only "p-value".'
        )

    def _here(self, body: Body, scope: Pairs, among: Among) -> Here:
        step, ask = self.step, question_of(body)
        way = Way(step.strata, step.covariates)
        for name, _ in (*scope, *among.above):
            way = without(way, name)  # inside the women, sex explains nothing
        people = replace(ask.people, by=(step.treatment,))
        about = (id(step), scope, among.above)
        joined = [side for side in among.sides if side.kind == JOINED]
        groups = (*among.everybody, *joined)
        ask = replace(ask, people=people, groups=groups, about=about)
        return Here(body, scope, among, ask, way)

    def _is_covariate(self, thing: Thing) -> bool:
        """The weight before the therapy is no result of the therapy."""
        s = thing.source
        if s.column is None or s.column not in self.step.covariates:
            return False
        self.left_out[s.label] = None
        name = s.label.strip() or s.column
        self.board.note(f"{name}: not compared, because it is a covariate.")
        return True

    def _compare(self, here: Here, thing: Thing) -> None:
        """One thing, for the treatments of one heading."""
        self._add_adjusted(here, thing)
        if thing.source.kind == "survival" and self.below:
            self._add_below(here, thing)
            return
        homes: dict[str, Line] = {}
        for effect in self.asked.effects:
            if (name := self._measure(effect, thing, here)) is None:
                continue
            home = thing.line_of(name, effect.time)
            if home is None:
                continue
            for g, ref in here.among.pairs:
                row = home
                if thing.adjusted and name == "difference":
                    row = thing.adjusted[0]
                cell = self._effect(here, thing, home, effect, name, g, ref)
                self._write(row, self._key(effect, g, ref), cell, here, thing, (g, ref))
                homes.setdefault(g.key, row)
                own = self.measures.setdefault(effect.said, {})
                own[name] = MEASURES[thing.source.kind][name]
        if not homes and not self.asked.p and thing.source.kind == "share":
            if self.refused and here.way.adjust and "percent" in thing.names:
                here.board.note(
                    f"{_compare._name(here.ask, thing.source)}: not compared. With "
                    "covariates a percentage has an odds ratio only."
                )
        for one in self._tested(here, thing):
            self.has.add(P)
            home = homes.get(one.group.key) if one.group else None
            key = self._key(P, one.group, one.ref, here.among)
            self._write_p(home or self._home_of_p(thing), key, here, thing, one)

    def _note_strata(self, here: Here, thing: Thing) -> None:
        """Who has no stratum: the same subjects for all effects of a thing."""
        spots, self.notes.recent = self.notes.recent, []
        if not spots or not here.way.strata or here.way.adjust:
            return
        among = here.among
        groups = [g for pair in among.pairs for g in pair] or among.sides
        groups = [*{g.key: g for g in groups}.values()]
        ask: Any = here.ask
        notes = without_stratum(ask, thing.source, groups, here.way.strata)
        for spot in spots:
            self.notes.add(spot, notes)
        self.notes.recent = []

    def _write(
        self, row: Line, key: str, cell: Callable[[], str], here: Here, thing: Thing,
        sides: Sequence[Side],
    ) -> None:  # fmt: skip
        start = len(here.board.numbers)
        here.board.look = thing.lines[0].look or here.board.look
        row.cells[key] = cell()
        row.numbers[key] = start, len(here.board.numbers)
        row.why[key] = lambda: _behind(here, thing, sides)

    # ---- effects

    def _measure(self, effect: Effect, thing: Thing, here: Here) -> str | None:
        """The effect that this row can have."""
        kind, names = thing.source.kind, thing.names
        if kind not in MEASURES or (effect.generic and kind == "survival"):
            return None
        name = effect.name
        if effect.generic and kind == "rate":
            name = "rate difference"
        elif effect.generic and kind == "numbers" and "mean" not in names:
            name = "median difference" if "median" in names else name
        if name not in MEASURES[kind]:
            return None
        if kind == "share" and here.way.adjust and name != "odds ratio":
            self.refused[effect.said] = (
                f"{STEP}: covariates= gives an odds ratio for percentages, not a "
                f'{name}. Write "odds ratio (ci)", or use strata= instead of '
                "covariates=."
            )
            return None
        if name == "standardized difference" and (here.way.strata or here.way.adjust):
            raise InputError(
                f"{STEP}: a standardized difference is not adjusted, so it does not "
                "fit to strata= or covariates=. Give it a step of its own: "
                '.add_comparison("standardized difference", '
                f'reference="{self.step.to[0]}").'
            )
        if name == "median difference" and kind == "numbers":
            if here.way.strata or here.way.adjust or self.step.paired:
                if not effect.generic:
                    raise InputError(
                        f"{STEP}: medians cannot be compared with strata=, "
                        "covariates= or inside each subject. Compare the means, "
                        '"difference (ci)", or test the ranks: "p-value", '
                        'tests="wilcoxon", strata=["site"].'
                    )
                here.board.note(MEDIANS)
                self.done.add(effect.said)
                return None
        return name

    def _plan(self, effect: Effect, name: str, kind: str, here: Here) -> Plan:
        plan = Plan(replace(here.way, confidence=effect.level))
        if effect.method is None:
            return plan
        fits = (INSIDE_STRATA if plan.way.strata else METHODS).get(name, ())
        if effect.method in fits and (kind != "numbers" or name == "median difference"):
            plan = replace(plan, method={name: effect.method})
        elif kind == "numbers" and effect.method in OF_MEANS:
            plan = replace(plan, equal_variances=effect.method == "pooled")
        elif not (self.step.paired and kind == "share"):
            return plan
        self.done.add(f"method of {effect.said}")
        return plan

    def _source(self, source: Source, effect: Effect | None) -> Source:
        """With the comparison inside the subjects, if they have both treatments."""
        if not self.step.paired:
            return source
        kind = "table" if source.kind == "share" else source.kind
        test = self._paired_test(source, kind)
        if test is None:
            said = {"numbers": '"paired t test" or "signed rank"'}
            raise InputError(
                f"{STEP}: the treatments share subjects, and {source.label} has no "
                f"paired test. Add {said.get(kind, chr(34) + 'mcnemar' + chr(34))} to "
                'tests=, for example tests=["paired t test", "mcnemar"].'
            )
        self.done.add(f"test {test}")
        method = None if effect is None else effect.method
        return replace(source, paired=Paired(source, test, method))

    def _paired_test(self, source: Source, kind: str) -> str | None:
        if isinstance(self.step.tests, Mapping):
            said = self._of_column(self.step.tests, source)
            return said if said in PAIRED_TESTS else None
        return self.step.paired.get(kind)

    def _effect(
        self, here: Here, thing: Thing, home: Line, effect: Effect, name: str,
        g: Side, ref: Side,
    ) -> Callable[[], str]:  # fmt: skip
        """Makes the cell, and remembers what it is for the heading."""
        self.done.add(effect.said)
        plan = self._plan(effect, name, thing.source.kind, here)

        def cell() -> str:
            source = self._source(home.source, effect)
            if effect.time:
                source = replace(source, level=effect.time)
            at = float(effect.time) if effect.time else None
            pair = Pair(here.ask, source, g, ref, plan, at)
            measure, text = MEASURES[source.kind][name], ""
            before = [*here.board.notes]
            here.board.notes[:] = []  # the same note can come from many cells
            with self._in_part(here, effect.said, source) as part:
                text = _compare._effect(
                    here.board, pair, measure, effect.cell, effect.called(name)
                )
            new = [ADVICE.sub("", note) for note in here.board.notes]
            here.board.notes[:] = before
            if part.failed:
                return self._no_value(here.board)
            level = ci(effect.level) if "ci" in effect.text else "SE"
            self.notes.add(self._spot(here, source, (g, ref), level), new)
            return text

        return cell

    def _spot(
        self, here: Here, source: Source, sides: Sequence[Any], column: str = ""
    ) -> Spot:
        label, asked = here.body.records.label, self.table.asked.subgroups
        scope = (*here.scope, *here.among.above)
        inside = [label(name) for name, _ in scope if name in asked]
        return Spot(
            ", ".join(f"{label(name)}: {value}" for name, value in scope),
            f"subgroups of {listed(inside)}" if inside else EVERYBODY,
            (_compare._name(here.ask, source), source.level or ""),
            " with ".join(one.key for one in sides), column,
        )  # fmt: skip

    @contextmanager
    def _in_part(self, here: Here, what: str, source: Source) -> Iterator[Attempt]:
        """A part of the table can be too small for a model: then it has no answer.

        If all parts are, the words are wrong, and `check` stops.
        """
        part, key = Attempt(), (what, source.kind, source.column)
        try:
            yield part
        except InputError as error:
            if TOO_LARGE in str(error):  # not too small, so no part hides it
                raise InputError(self._too_large(source, str(error))) from None
            if not here.is_part:
                raise
            part.failed = True
            self.failed.setdefault(key, error)
        else:
            self.answered.add(key)

    def _too_large(self, source: Source, said: str) -> str:
        """Name the row, and the test as ``tests=`` has it."""
        name, tests = _compare._row_name(self.table.asked, source), self.step.tests
        keys = (source.column, source.label, source.level)
        key = next((k for k in keys if k in tests), source.column or source.label)
        said = said.replace(TOO_LARGE, f"too large for the counts of {name}")
        write = f'Write tests={{"{key}": "chi-square"}}'
        return f"{STEP}: {said.replace('Use chi_square() instead', write)}"

    @staticmethod
    def _no_value(board: Board) -> str:
        board.unknown.add(NO_VALUE)
        return NO_VALUE

    def _check_one_value(self, thing: Thing, here: Here, test: Any) -> None:
        """One test for all values needs one value of each subject.

        For numbers ``.add_summary()`` has checked it.
        """
        if thing.source.kind != "table":
            return
        ordered = test in _compare.ORDERED
        for side in here.among.sides:
            units = thing.source.units([side])
            count = len(units.subject) - len({*units.subject.tolist()})
            if count and ordered:
                raise InputError(
                    f"{STEP}: the test {test!r} needs one value for each subject, and "
                    f"{thing.source.label} has several. Choose one with per_subject= "
                    f"in table(). {_for_each_row()}"
                )
            if count:
                raise InputError(
                    f"{STEP}: one test of all rows needs one value for each subject, "
                    f'and {thing.source.label} has several. Write each="row": then '
                    "each row has its own p-value."
                )
        found = [thing.source.outside(side) for side in here.among.sides]
        if left := sum(count for count, _ in found):
            name = next(name for count, name in found if count)
            raise InputError(
                f"{STEP}: {many(left, 'subject')} of {thing.source.label} are "
                f'only in "{name}", which holds other classes too, so the test would '
                "leave them out. Name a class for them in levels="
                + ("." if ordered else ', or write each="row".')
            )

    def _add_adjusted(self, here: Here, thing: Thing) -> None:
        """The rows ``Adjusted mean (SE)`` below the statistics of a variable."""
        patterns = self.asked.adjusted
        if not patterns or thing.source.kind != "numbers":
            return
        home = thing.line_of("difference")
        if home is None or not here.among.sides:
            return
        self.done.add("adjusted mean")
        if not thing.adjusted:
            section, name = here.body.section, thing.source.column
            thing.adjusted = [
                Line(p.label(), line=f"{section}|{name}|adjusted mean {i}",
                     look=home.look)
                for i, p in enumerate(patterns)
            ]  # fmt: skip
            single = thing.heading is None and len(thing.lines) == 1
            if single and here.body.headed:
                thing.around = home.below
        at = here.columns
        for line, pattern in zip(thing.adjusted, patterns, strict=True):
            level = pattern.level or 0.95
            for side, mean in self._means(here, home.source, level):
                cell = self._adjusted_cell(here, home.source, pattern, side, mean)
                self._write(line, at[side.splits], cell, here, thing, [side])

    @staticmethod
    def _adjusted_cell(
        here: Here, source: Source, pattern: Pattern, side: Side, mean: Any
    ) -> Callable[[], str]:
        """``mean``: the mean of the model and the name of the model, or None."""
        one, name = mean or (None, "")
        values = {
            "mean": one and one.estimate, "se": one and one.std_error,
            "mean ci": one and (one.conf_low, one.conf_high),
        }  # fmt: skip
        have = Have(
            values, places=source.places, confidence=pattern.level or 0.95,
            methods=dict.fromkeys(values, name),
        )  # fmt: skip
        return lambda: here.board.write(
            pattern,
            have,
            kind="adjusted mean",
            column=source.column,
            within=source.within,
            group=side.key,
        )

    def _means(
        self, here: Here, source: Source, level: float
    ) -> Iterator[tuple[Side, Any]]:
        """The adjusted mean of each treatment, all of them from one model."""
        sides = here.among.everybody
        ref = here.among.pairs[0][1] if here.among.pairs else sides[0]
        other = here.among.pairs[0][0] if here.among.pairs else sides[-1]
        plan = Plan(replace(here.way, confidence=level))
        pair = Pair(here.ask, source, other, ref, plan)
        found: dict[str, Any] = {}
        if len(pair.inside()) > 1:
            with self._in_part(here, "adjusted mean", source):
                model = pair.fitted()
                own = model.adjusted_means(self.step.treatment)
                name = _compare._model_name(pair)
                found = {str(one.level): (one, name) for one in own}
        for side in sides:
            yield side, found.get(side.key)

    # ---- p-values

    def _tested(self, here: Here, thing: Thing) -> list[Tested]:
        """One p-value for the thing, or one for each treatment."""
        kind, name = thing.source.kind, thing.source.column
        per_variable = self._per_variable(name) and name not in self.alone
        if not self.asked.p or (kind == "table" and not per_variable):
            return []
        if kind == "share" and per_variable:
            return []  # the heading has it
        source = thing.source.named(thing.names)
        asked = self._test_of(source)
        if asked is False:
            return []
        self._check_one_value(thing, here, asked)
        among, plan, done = here.among, self._plan_of_p(here, thing), []
        for pair in among.pairs or [None]:
            groups = among.sides if pair is None else pair
            answer = self._test(here, thing, source, groups, pair, asked, plan)
            if answer is None:
                return []
            g, ref = pair or (None, None)
            done.append(Tested(source, g, ref, answer))
        self.done.add(P)
        if self.step.across == TREATMENTS:  # else _correct_page() does it
            _compare._correct(here.ask, done, self.step.p_adjust, plan)
        return done

    def _write_p(
        self, row: Line, key: str, here: Here, thing: Thing, one: Tested
    ) -> None:
        self._write_cell_of_p(row, key, here, thing, one)
        self._remember(here, one)
        self.tested.append((row, key, here, thing, one))

    def _write_cell_of_p(
        self, row: Line, key: str, here: Here, thing: Thing, one: Tested
    ) -> None:
        sides = [x for x in (one.group, one.ref) if isinstance(x, Side)]
        cell = self._cell_of_p(here, one)
        self._write(row, key, cell, here, thing, sides or here.among.sides)

    def _correct_page(self, board: Board) -> None:
        """``across="rows"`` or ``"table"``: when all p-values of the page are known."""
        correct = self.step.p_adjust
        assert correct is not None
        tested = [x for x in self.tested if not x[-1].source.above]
        families: dict[Any, list[Tested]] = {}
        for _, key, *_, one in tested:
            # A column has one comparison, or several below each other.
            pair = (key, *(g and g.key for g in (one.group, one.ref)))
            families.setdefault(pair if self.step.across == ROWS else None, []).append(
                one
            )
        for family in families.values():
            self.most = max(self.most, len(family))
            _compare._correct(None, family, correct, Plan(Way()))
        look = board.look
        for row, key, here, thing, one in tested:
            start, end = row.numbers[key]
            self._write_cell_of_p(row, key, here, thing, one)
            board.numbers[start:end] = [board.numbers.pop()]
            row.numbers[key] = start, end
        board.look = look
        known = {
            sum(one.value is not None and one.value == one.value for one in family)
            for family in families.values()
        }
        if max(known, default=0) < 2:
            return
        many = f"the {known.pop()} p-values" if len(known) == 1 else "the p-values"
        place = f"this {'page' if self.table.asked.pages else 'table'}"
        if len(families) > 1:
            place = f"each comparison in {place}"
        above = dict.fromkeys(
            one.source.level for *_, one in self.tested if one.source.above
        )
        others = ["Intervals"] * any("ci" in e.text for e in self.asked.effects)
        others += ["Interaction p-values"] * (INTERACTION in self.has)
        board.note(
            f"p-values are adjusted for multiple testing across {many} of {place} "
            f"({_compare.name_of_correction(correct)})."
            + "".join(f" {one} are not adjusted." for one in others)
            + "".join(f" The p-value of {x} is not adjusted." for x in above)
        )

    @staticmethod
    def _home_of_p(thing: Thing) -> Line:
        if thing.heading is not None:
            return thing.heading
        if thing.adjusted:
            return thing.adjusted[0]
        for name in ("difference", "median difference", "mean ratio"):
            if thing.source.kind == "numbers" and (home := thing.line_of(name)):
                return home
        own = thing.line_of("risk ratio") if thing.source.kind == "share" else None
        return own or thing.lines[0]

    def _plan_of_p(self, here: Here, thing: Thing) -> Plan:
        """The test belongs to the effects that this row shows."""
        shown: list[str] = []
        method: dict[str, str] = {}
        pooled = False
        for effect in self.asked.effects:
            if (name := self._measure(effect, thing, here)) is None:
                continue
            shown.append(name)
            if thing.source.kind == "numbers":
                pooled |= effect.method == "pooled"
                if name == "median difference":
                    method = {name: effect.method} if effect.method else {}
            elif effect.method == "exact by likelihood":
                method = {name: effect.method}  # only its p-value differs from "exact"
        return Plan(here.way, method, pooled, tuple(shown))

    def _test(
        self, here: Here, thing: Thing, source: Source, groups: Sequence[Side],
        pair: tuple[Side, Side] | None, asked: Any, plan: Plan,
    ) -> Answer | None:  # fmt: skip
        if source.kind == "rate" and pair is None:
            raise InputError(
                f"{STEP}: a p-value of rates needs reference=, the treatment to "
                "compare with."
            )
        if self.step.paired:
            source, asked = self._source(source, None), None
        ref = None if pair is None else pair[1]
        found = Answer("test", p_value=math.nan, method=NO_TEST)
        with self._in_part(here, P, source):
            return _compare._test(here.ask, source, groups, ref, asked, plan)
        return found

    def _test_of(self, source: Source) -> Any:
        """The test that ``tests=`` names for this row, or None for the usual one."""
        kind = "table" if source.kind == "share" else source.kind
        tests = self.step.tests
        if isinstance(tests, Mapping):
            return self._of_column(tests, source)
        for one in tests:
            if callable(one):
                self.done.add(f"test {_test_name(one)}")
                return one
            if one in PAIRED_TESTS or not _compare.fits(source.kind, one):
                continue
            kinds = kinds_of_test(one)
            if {*kinds[: kinds.index(kind)]} & self.kinds:
                continue  # "wilcoxon" is for the numbers of this table
            self.done.add(f"test {one}")
            return one
        return None

    def _of_column(self, tests: Mapping[str, Any], source: Source) -> Any:
        for name in (source.column, source.label, source.level):
            if name is None or name not in tests:
                continue
            self.done.add(f"test of {name}")
            one = tests[name]
            if isinstance(one, str) and one not in PAIRED_TESTS:
                if not _compare.fits(source.kind, one):
                    known = _fitting({source.kind})
                    raise InputError(
                        f"{STEP}: the test {one!r} does not fit {name}{_why(one)}. "
                        f"What fits: {', '.join(map(repr, known))}."
                        + _of_all_rows(source, one)
                    )
            return one
        return None

    def _cell_of_p(self, here: Here, one: Tested) -> Callable[[], str]:
        source, method = one.source, one.answer.method or ""
        if one.corrected is not None and self.step.p_adjust:
            method += f", {_compare.name_of_correction(self.step.p_adjust)}"
        if _compare._few(one.answer):
            method += ", small expected counts"

        def cell() -> str:
            return here.board.write(
                read("p"), Have({"p": one.value}, methods={"p": method}),
                kind="p-value", column=source.column,
                level=source.level, within=source.within,
                group=one.group.key if one.group else "",
                versus=one.ref.key if one.ref else None,
            )  # fmt: skip

        return cell

    def _remember(self, here: Here, one: Tested) -> None:
        """For the notes, and the columns."""
        name = _compare._name(here.ask, one.source)
        way = "" if one.answer.method == NO_TEST else here.way.text(self._label)
        level, tests = one.source.level, self.step.tests
        sides = [x for x in (one.group, one.ref) if x is not None]
        spot, new = self._spot(here, one.source, sides), []
        by_name = isinstance(tests, Mapping) and name not in tests
        if by_name and level is not None and level in tests:
            self.named.setdefault(name, []).append(level)
            name = level
        if one.source.hides and one.answer.method != NO_TEST:
            here.board.note(f"The p-value of {name} uses all its values.")
        self.has_p[spot] = one.value is not None and one.value == one.value
        if one.answer.method != NO_TEST:
            method = one.answer.method or ""
            if (small := one.answer.more.get("small")) is not None:
                method, self.by_counts[spot] = _compare.EITHER, small
            used = self.used.setdefault((method, way or ""), {})
            used[name, spot.kind] = one.source.kind
        if _compare._few(one.answer):
            self.few.setdefault(level or name, {})[spot.where] = None
        elif one.answer.note:
            new = one.answer.note.split("\n")
        self.notes.add(spot, new)

    # ---- below the rows

    def _add_below(self, here: Here, thing: Thing) -> None:
        """Two curves: a hazard ratio stands in the column of the treatment."""
        at = here.columns
        rows: dict[tuple[str, str], Line] = {}
        """By the reference and the text of the row."""
        section = here.body.section

        def row(ref: Any, label: str, kind: str) -> Line:
            to = ref.names[0] if ref else ""
            if (to, label) not in rows:
                line = [section, *[to] * (len(self.step.to) > 1), label]
                rows[to, label] = Line(label, kind=kind, line="|".join(line))
            return rows[to, label]

        for effect in self.asked.effects:
            if (name := self._measure(effect, thing, here)) is None:
                continue
            for g, ref in here.among.pairs:
                label = _compare._capital(effect.called(name))
                if inside := _in_brackets(effect):
                    label += f" ({inside})"
                cell = self._effect(here, thing, thing.lines[0], effect, name, g, ref)
                own = row(ref, label, "effect")
                self._write(own, at[g.splits], cell, here, thing, (g, ref))
        among = here.among
        several = len(among.sides) > 2 and not among.pairs
        for one in self._tested(here, thing):
            side = one.group if isinstance(one.group, Side) else among.sides[-1]
            own = row(one.ref, "p-value, all groups" if several else P, "p")
            self._write_p(own, at[side.splits], here, thing, one)
        special = "".join(f", {text[:1].lower()}{text[1:]}" for text in self._title())
        for (to, _), new in rows.items():
            around = thing.around
            if to:
                text = f"Compared with {to}{special}"
                head = next((x for x in around if x.label == text), None)
                if head is None:
                    head = Line(text, kind="heading")
                    around.append(head)
                around = head.below
            else:
                new.label += special
            _join(around, new)

    # ---- does the effect depend on a subgroup?

    def subgroup(self, body: Body, scope: Pairs, name: str, heading: Line) -> None:
        if not self.asked.interaction:
            return
        things = [pair for pair in self.found[scope] if pair[0].source.kind != "table"]
        if not things and self._without_rows:
            return
        if len({id(thing) for thing, _ in things}) != 1:
            raise InputError(
                f'{STEP}: an "interaction p-value" stands beside the name of the '
                "subgroup, so the table needs one row in each of them, and this one "
                f"has {len({id(thing) for thing, _ in things})}. Make a table with one "
                "row."
            )
        cuts = body.records.cuts(name, "subgroups=")
        labels = {label: cut.kind for label, cut in cuts.items()}
        for thing, here in things:
            parts = {
                label: part.source
                for label, kind in labels.items()
                for part, there in self.found.get((*scope, (name, label)), ())
                if kind == SINGLE and there.among is here.among
            }
            for g, ref in here.among.pairs:
                with _in_our_words():
                    self._add_interaction(here, thing, name, parts, heading, g, ref)

    def _add_interaction(
        self, here: Here, thing: Thing, name: str, parts: Mapping[str, Source],
        heading: Line, g: Side, ref: Side,
    ) -> None:  # fmt: skip
        measure = next(
            (m for e in self.asked.effects if (m := self._measure(e, thing, here))),
            next(iter(MEASURES[thing.source.kind])),
        )
        self._check_interaction(thing.source, measure)
        ask = replace(here.ask, about=(here.ask.about, "with", name))
        said = (ask, thing.source, g, ref, here.way, name)
        answer = interaction(*said, [*parts.values()], measure)
        self.done.add(INTERACTION)
        self.has.add(INTERACTION)
        how = answer.method or ""
        way = beside(ask, here.way, name).text(self._label)
        whole = thing.source.kind != "share" or measure == "odds ratio"
        text = f"{how}, {way}" if way and whole else how
        self.how.setdefault(self._label(name), {})[text] = None
        out = [
            f"{self._label(name)} {label} ({why})"
            for label, why in outside(*said, parts, measure).items()
        ]
        if out:
            here.board.note(f"Excluded from the interaction test: {listed(out)}.")

        def cell() -> str:
            return here.board.write(
                read("p"), Have({"p": answer.p_value}, methods={"p": how}),
                kind="interaction", column=name, group=g.key,
                versus=ref.key,
            )  # fmt: skip

        self._write(
            heading, self._key(INTERACTION, g, ref), cell, here, thing, (g, ref)
        )

    @staticmethod
    def _check_interaction(source: Source, measure: str) -> None:
        if measure in OF_INTERACTION or (source.kind, measure) == ("share", RISK):
            return
        instead = 'or leave "interaction p-value" out'
        if source.kind == "numbers":
            instead = (
                f"and this row compares the {measure.removesuffix(' difference')} of "
                f"{source.column}. Show its mean, "
                f'.add_summary("{source.column}", stats="mean"), {instead}'
            )
        elif source.kind == "survival":
            ratio = 'Write "hazard ratio (ci)"'
            instead = f"and not from the {measure}. {ratio}, {instead}"
        else:
            instead = f"and not from the {measure}. Leave it out"
        raise InputError(
            f'{STEP}: an "interaction p-value" comes from a model of the means, the '
            f"odds or the hazard, {instead}."
        )

    # ---- the columns and the notes

    def columns(self) -> None:
        for board, every in self.made:
            for among in every:
                new = [*self._new_columns(among)]
                place, spanners = self._place(board, among)
                for i, column in enumerate(new):
                    column.spanners = spanners
                    self._check_heading(board, column)
                    board.columns.insert(place + i, column)

    def notes_of(self, board: Board) -> None:
        self.notes.finish()
        self._note_numbers(board)
        self._add_notes(board)

    def _note_numbers(self, board: Board) -> None:
        """A site can be a number, and a model takes it as one."""
        board.notes[:] = [one for one in board.notes if AS_NUMBER not in one]
        for name in dict.fromkeys(
            c for term in self.step.covariates for c in columns_of(term)
        ):
            records = self._records(name)
            if name in records.levels:
                continue
            if is_text(records, name, "covariates="):
                if note := used_as_classes(records, name):
                    board.note(note)
            elif few_whole(records, name):
                board.note(
                    f"{self._label(name)} is used as a number. For classes name it in "
                    "levels=."
                )

    def _new_columns(self, among: Among) -> Iterator[Column]:
        pairs = among.pairs
        for g, ref in pairs:
            alone = True
            for effect in self.asked.effects:
                if not (names := self.measures.get(effect.said)):
                    continue
                key = self._key(effect, g, ref)
                signs = {m.sign for m in names.values()}
                sign = signs.pop() if len(signs) == 1 else "against"
                whom = f"{g.names[0]}\n{sign} {ref.names[0]}"
                label = self._label_of_effect(effect, whom, names)
                yield Column(
                    key, label, group=g, role="effect", ref=ref, said=(effect.said,),
                    whom=whom,
                )  # fmt: skip
                alone = False
            for word in (P, INTERACTION):
                if word not in self.has:
                    continue
                label, whom = "Interaction\np-value" if word == INTERACTION else P, ""
                hides = alone or word == INTERACTION or len(self.step.to) > 1
                if among.whom or (hides and len(pairs) > 1):
                    whom = f"{g.names[0]}\nagainst {ref.names[0]}"
                    label = f"{whom}\n{label}"
                yield Column(
                    self._key(word, g, ref, among),
                    label,
                    role="p",
                    about=f"{g.key} against {ref.key}",
                    said=(word,),
                    whom=whom,
                )
        if not pairs and P in self.has:
            whom = "\n".join(among.whom)
            label = "\n".join([*among.whom, P])
            key = self._key(P, None, None, among)
            yield Column(key, label, role="p", said=(P,), whom=whom)

    def _label_of_effect(
        self, effect: Effect, whom: str, names: Mapping[str, Measure]
    ) -> str:
        """The treatments, the interval, and the name of the effect if it is needed."""
        first = next(iter(names.values()))
        signs = {m.sign for m in names.values()}
        own = first.sign == "/" or first.name == "standardized difference"
        own = (own and len(signs) == 1) or len(self.asked.effects) > 1
        name = f"{_compare._capital(effect.called(first.name))}\n" if own else ""
        label = f"{name}{whom}"
        around = _in_brackets(effect)
        return f"{label}\n({around})" if around else label

    def _place(self, board: Board, among: Among) -> tuple[int, tuple[str, ...]]:
        """Behind the last column of these treatments, or at the end."""
        dims, treatment = self.table.asked.columns, self.step.treatment
        at = dims.index(treatment)
        behind = [name for name in dims[at + 1 :] if name not in WORDS]
        title = self._title()
        if behind or not among.above:
            above = tuple(label for _, label in among.above)
            return len(board.columns), (*title, *above)
        keys = [
            leaf.key for leaf in self.table.leaves
            if {*among.above} <= {*leaf.splits}
        ]  # fmt: skip
        last = max(i for i, c in enumerate(board.columns) if c.key in keys)
        above = board.columns[last].spanners[:at]
        while last + 1 < len(board.columns) and (
            board.columns[last + 1].role in ("effect", "p")
        ):
            last += 1
        return last + 1, (*above, *title)

    def _key(
        self, what: Effect | str, g: Any, ref: Any, among: Among | None = None
    ) -> str:
        """Two comparisons can ask for the same, one of them adjusted for age."""
        return " | ".join([_key(what, g, ref, among), *self._title()])

    def _title(self) -> tuple[str, ...]:
        """Several comparisons stand beside each other: say what is special here."""
        if sum(isinstance(one, _Comparison) for one in self.table.beside) < 2:
            return ()
        text = Way(self.step.strata, self.step.covariates).text(self._label)
        return (_compare._capital(text),) if text else ()

    def _records(self, name: str) -> Records:
        return next(p.records for p in self.table.parts if p.records.has(name))

    def _label(self, name: str) -> str:
        return self._records(name).label(name).strip() or name

    @staticmethod
    def _check_heading(board: Board, column: Column) -> None:
        for one in board.columns:
            if one.role in ("effect", "p") and column.role == one.role:
                if (one.label, one.spanners, one.about) == (
                    column.label, column.spanners, column.about
                ):  # fmt: skip
                    label = column.label.replace("\n", " ")
                    raise InputError(
                        f"{STEP}: two columns would have the label {label!r}. "
                        "Leave one of them out."
                    )

    def _add_notes(self, board: Board) -> None:
        """Name the test of each kind of row."""
        used = {key: names for key, names in self.used.items() if key[0]}
        whom = dict.fromkeys(" ".join(one.whom) for one in self.among)
        which = ", ".join(filter(None, ["p-value", *(whom if len(whom) == 1 else ())]))
        for (method, way), at in used.items():
            others = [own for key, own in used.items() if key != (method, way)]
            place, what = self._about(at, others)
            how = f", {way}" if way else ""
            if "stratified by" in how:
                method = method.removeprefix("stratified ")
            if method == _compare.EITHER:
                rows = "the other percentages"
                if what and any({*own.values()} & {"share", "table"} for own in others):
                    rows = f"the other rows of {what.removeprefix(' for ')}"
                text = of_counts(self.by_counts, what, rows)
                board.note(f"{which}{place}: {text}.")
                continue
            text = _compare.name_in_note(method)
            tails = ", twice the smaller tail" * (method == "Exact Poisson test")
            board.note(f"{which}{place}: {text}{what}{how}{tails}.")
        if lost := without_p(self.has_p):
            board.note(lost)
        exact = any(method == "Exact Poisson test" for method, _ in used)
        if exact and any(
            " (ci)" in e.text and not (e.method or "").startswith("exact")
            for e in self.asked.effects
        ):
            board.note(
                "The test of the rates is exact but the interval is not; near p = 0.05 "
                "they may disagree."
            )
        places = {one.where for one in self.notes.spots}
        few = [
            label
            if {*at} == places
            else f"{label} ({first_ten(one or EVERYBODY for one in at)})"
            for label, at in self.few.items()
        ]
        if few:
            named = [few, *(at for at in self.few.values() if {*at} != places)]
            long = any(len(one) > 10 for one in named)
            rest = " table.numbers names all of them." if long else ""
            board.note(
                f"{first_ten(few)}: more than 20% of the cells have an expected count "
                f"below 5; an exact test may be more appropriate.{rest}"
            )
        if self.step.across != TREATMENTS:
            self._correct_page(board)
        elif self.step.p_adjust is not None and used:
            several = len(self.step.to) > 1 and len(self.among[0].pairs)
            board.note(_compare._correction_note(self.step.p_adjust, several))
        if INTERACTION in self.has:
            both = ", based on the two compared groups"
            both = both if len(self.among[0].everybody) > 2 else ""
            alike = len({text for own in self.how.values() for text in own}) < 2
            for name, own in self.how.items():
                which = "" if alike else f", {name}"
                for text in own:
                    board.note(f"Interaction p-value{which}: {text}{both}.")

    def _about(
        self, at: Mapping[tuple[str, str], str],
        others: Sequence[Mapping[tuple[str, str], str]],
    ) -> tuple[str, str]:  # fmt: skip
        """Where a test was made, and in which rows, if there are other tests."""
        kinds = [*dict.fromkeys(kind for _, kind in at)]
        elsewhere = {kind for other in others for _, kind in other} - {*kinds}
        place = f", {kinds[0]}" if len(kinds) == 1 and elsewhere else ""
        names = dict.fromkeys(name for name, _ in at)
        if not any(kind in kinds for other in others for _, kind in other):
            return place, ""
        own = {ALL_OF[what] for what in at.values()}
        rest = {ALL_OF[what] for other in others for what in other.values()}
        if len(names) > FEW and len(own) == 1 and not own & rest:
            return place, f" for all {own.pop()}"
        shown = [
            f"the other rows of {name}" if name in self.named else name
            for name in names
        ]  # fmt: skip
        return place, f" for {listed(shown)}"

    # ---- did every word do something?

    @property
    def _without_rows(self) -> list[RowStep]:
        """The steps that print nothing: ``at_least=`` left no row, or no data."""
        return [x for x in self.table.steps if id(x) not in self.table.has_rows]

    def _waits_for(self, name: str) -> bool:
        """Is this a variable of a step without rows, or one of its values?"""
        for step in self._without_rows:
            for own in step.variables:
                values = self._records(own).codes(own)[1]
                if name in (own, self._label(own), *map(text_of, values)):
                    return True
            if name == step.label:
                return True
        return False

    def check(self) -> None:
        step = self.step
        # A word for a row that is not there today is right, and prints nothing.
        absent = {kind for one in self._without_rows for kind in one.kinds}
        for what, error in self.failed.items():
            if what not in self.answered:
                with _in_our_words():
                    raise error
        for effect in self.asked.effects:
            if effect.said not in self.done:
                if any(_can_have(kind, effect) for kind in absent):
                    continue
                why = self.refused.get(effect.said)
                raise InputError(why or self._fits_nowhere(effect))
            if effect.method and f"method of {effect.said}" not in self.done:
                raise InputError(
                    f"{STEP}: {effect.method!r} in {effect.said!r} does not fit the "
                    f'rows of this table. Write "{effect.text}".'
                )
        adjusted = self.asked.adjusted and "numbers" not in absent
        if adjusted and "adjusted mean" not in self.done:
            raise InputError(
                f"{STEP}: there is an adjusted mean only for a mean, and this table "
                'shows no mean. Write .add_summary(..., stats="mean (sd)").'
            )
        if step.each and not any(one.by_value for one in self.table.steps):
            raise InputError(
                f"{STEP}: each= chooses between a p-value for each value of a variable "
                "and one for all its values, and this table has no rows of values, as "
                'add_count("sex") gives them. Leave each= out.'
            )
        if step.across != TREATMENTS and self.most == 1 and not absent:
            what = "all p-values of the table"
            what = "the p-values of all rows" if step.across == ROWS else what
            raise InputError(
                f'{STEP}: p_adjust= with across="{step.across}" corrects {what} '
                "together, and this table has a single one. Leave both out."
            )
        if self.asked.p and P not in self.done and not absent:
            raise InputError(f"{STEP}: no row of this table can be tested. {_ROWS}")
        if isinstance(step.tests, Mapping):
            for name in step.tests:
                if f"test of {name}" not in self.done and not self._waits_for(name):
                    raise InputError(
                        f"{STEP}: tests= names {name!r}, and no row of this table "
                        "belongs to it. Write a variable of .add_count() or "
                        ".add_summary(), or the text of a row."
                    )
            return
        for one in step.tests:
            if (callable(one) and absent) or {*_kinds_of(one)} & absent:
                continue
            if f"test {_test_name(one)}" not in self.done:
                known = _fitting(self.kinds)
                raise InputError(
                    f"{STEP}: the test {_test_name(one)!r} fits no row of this table"
                    f"{_why(one)}. What fits: {', '.join(map(repr, known))}. Write for "
                    f'example tests="{known[0]}", or leave tests= out.'
                )
        if step.paired and not self.shares_subjects:
            raise InputError(
                f"{STEP}: {next(iter(step.paired.values()))!r} needs two values of "
                "each subject, and here each subject has one treatment only. Leave "
                "tests= out."
            )

    def _fits_nowhere(self, effect: Effect) -> str:
        known = [m for k in MEASURES if k in self.kinds for m in MEASURES[k]]
        if not known:
            return f"{STEP}: no row of this table can be compared. {_ROWS}"
        fitting = MEASURES["numbers"].get(effect.name)
        if "numbers" in self.kinds and fitting is not None and fitting.beside:
            if fitting.beside not in self.shown:
                return (
                    f"{STEP}: {effect.said!r} stands beside the {fitting.beside}, and "
                    "this table does not show it. Add it to stats= of .add_summary()."
                )
        if self.left_out:
            return (
                f"{STEP}: {effect.said!r} has no row. {listed(self.left_out)} is a "
                "covariate, so it is not compared itself. Add the outcome with "
                ".add_summary(), or take it out of covariates=."
            )
        fits = ", ".join(map(repr, dict.fromkeys(known)))
        return f"{STEP}: {effect.said!r} does not fit this table. What fits: {fits}."


_ROWS = "Add subjects with .add_count(), or numbers with .add_summary()."
_NEEDS = {
    "numbers": "numbers, as .add_summary() gives them",
    "table": "counts, as .add_count() gives them",
    "survival": "times to an event, as .add_survival() gives them",
    "rate": "rates, as .add_rate() gives them",
}
"""What a test looks at, for each kind of row."""


def _in_brackets(effect: Effect) -> str:
    """What stands behind the estimate: ``"95% CI"``, ``"SE"``, ``"SE, 95% CI"``."""
    known = {"estimate ci": ci(effect.level), "se": "SE"}
    names = (slot.name.removesuffix(" low").removesuffix(" high")
             for slot in effect.cell.slots)  # fmt: skip
    return ", ".join(dict.fromkeys(known[name] for name in names if name in known))


def _test_name(one: Any) -> str:
    return _compare._own_name(one) if callable(one) else str(one)


def _fitting(kinds: Iterable[str]) -> list[str]:
    """The tests for these rows, without the one that needs ``reference=``."""
    tests = dict.fromkeys(t for own in _compare.TESTS.values() for t in own)
    return [t for t in tests if t != "wald"
            and any(_compare.fits(kind, t) for kind in kinds)]  # fmt: skip


def _of_all_rows(source: Source, test: Any) -> str:
    """A test of ordered categories needs all values of a variable, and not one row."""
    if None in (source.column, source.level) or test not in _compare.ORDERED:
        return ""
    return (
        f" To compare all categories of {source.column} in their order, name the "
        f'variable: tests={{"{source.column}": "{test}"}}.'
    )


def _for_each_row() -> str:
    known = [x for x in _compare.TESTS["table"] if _compare.fits("share", x)]
    return f"Tests of a single row are {listed(map(repr, known))}."


def _kinds_of(test: Any) -> list[str]:
    return [] if callable(test) else kinds_of_test(test)


def _can_have(kind: str, effect: Effect) -> bool:
    """Can rows of this kind show the effect?"""
    if effect.generic and kind == "rate":
        return True
    return effect.name in MEASURES.get(kind, ())


def _why(test: Any) -> str:
    if test in _compare.ORDERED:
        numbers = "numbers or " * ("numbers" in _kinds_of(test))
        return f", because it needs {numbers}ordered categories"
    kinds = {k for k, tests in _compare.TESTS.items() if test in tests}
    return f", because it needs {_NEEDS[min(kinds)]}" if kinds else ""


def _join(lines: list[Line], new: Line) -> None:
    """Add a row, or its cells to the row of the other treatments."""
    old = next((one for one in lines if one.label == new.label), None)
    if old is None:
        lines.append(new)
        return
    if {*old.cells} & {*new.cells}:
        raise InputError(
            f"{STEP}: two rows would have the name {new.label!r}. Leave one of them "
            "out."
        )
    old.cells |= new.cells
    old.numbers |= new.numbers
    old.why |= new.why


def _key(what: Effect | str, g: Any, ref: Any, among: Among | None = None) -> str:
    """The name of a column, also for ``.explain()``: ``"Drug minus Placebo"``."""
    if g is None or ref is None:
        above = [label for _, label in among.above] if among else []
        return " | ".join([*above, str(what)])
    if isinstance(what, str):
        return f"{g.key} against {ref.key} | {what}"
    sign = what.sign if what.sign != "/" else "against"
    own = "" if what.said == "difference (ci)" else f" | {what.said}"
    return f"{g.key} {sign} {ref.key}{own}"


def _behind(here: Here, thing: Thing, sides: Sequence[Side]) -> Behind:
    """For ``.explain()``."""
    body = here.body
    keys = [side.key for side in sides]
    who = f"{keys[0]} with {keys[1]}" if len(keys) == 2 else listed(keys)
    s, label = thing.source, body.records.label
    whole = s.level is None or s.column is None
    row = (str(s.label), "") if whole else (label(s.column or ""), str(s.level))
    where = body.where_in_words(here.scope, None, row).removesuffix(": ")
    word = "Compares" if len(keys) > 1 else "A model gives the mean of"
    text = f"{word} {who}"
    rows = [body.chosen(here.scope + side.splits, None).rows for side in sides]
    lines = [f"{text}: {where}."]
    if s.kind == "table":  # a mean names its subjects by n
        used = sum(len({*s.units([side]).subject.tolist()}) for side in sides)
        every = sum(int(np.count_nonzero(side.members)) for side in sides)
        if used < every:
            lines.append(f"Tests {used} of {every} subjects: the others have no value.")
    if way := here.way.text(label):
        lines.append(f"{_compare._capital(way)}.")
    return Behind(tuple(lines), body.records, np.unique(np.concatenate(rows)))


__all__ = ["EXAMPLE", "Comparison", "read_comparison"]
