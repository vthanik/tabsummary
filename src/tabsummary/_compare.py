"""``.compare()`` and ``.p_values()``.

A question puts a `Source` on every row that can be compared: the numbers, or the
counts, of each group. Here a comparison is chosen by what the source is.
"""

from __future__ import annotations

import inspect
import math
import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import chain, combinations, count
from typing import TYPE_CHECKING, Any

import numpy as np

from ._adjust import (
    Mmrm,
    Way,
    columns_of,
    fit,
    left_out,
    listed,
    units_of,
    without_stratum,
)
from ._board import RAISED, Board, Column, Have, Row
from ._data import Mask, text_of
from ._errors import InputError, nearest, one_of
from ._groups import JOINED, SINGLE, Group, Level
from ._print import Places
from ._weights import Weighted
from ._words import STARS, Pattern, _split_label, ci, read, read_all
from .stat._answer import AS_NUMBER, Answer

if TYPE_CHECKING:
    from .stat._fit import Fit

NAN = math.nan
NO_TEST = "not estimable"
"""The method of a test that cannot be made."""


@dataclass(frozen=True)
class Visits:
    """For a table over time: what a model over all visits needs."""

    time: str
    """The column with the visit."""
    label: str
    """The visit of this row, as it prints."""
    levels: tuple[Level, ...]
    """All visits of the table, in their order."""
    rows: Mask
    """The rows of the data of this block, all visits together."""


@dataclass(frozen=True)
class Source:
    """What stands behind a row, for each group."""

    kind: str
    """``"numbers"``: an array. ``"share"``: (count, out of). ``"table"``: a count for
    each level. ``"survival"``: (time, event)."""
    of: Callable[[Group], Any]
    column: str | None = None
    level: str | None = None
    within: str = ""
    behind: Any = None
    places: Places = field(default_factory=lambda: Places(0, 1))
    middle: Places | None = None
    """Of ``"survival"``: the decimals of a median."""
    names: tuple[str, ...] = ()
    """The statistics of the row. A difference of means stands beside the mean."""
    rows: Callable[[Group], Mask] | None = None
    """The rows of the data, for strata and models."""
    hit: Mask | None = None
    levels: tuple[Mask, ...] = ()
    cross: Callable[[], list[list[int]]] | None = None
    """Of `ts.crosstab` without groups: its counts, without sums and empty values."""
    visits: Visits | None = None
    """Only in a table over time. `ts.over_time` fills it, the MMRM reads it."""
    label: str = ""
    """How the thing prints, if it is not the label of the column."""
    time: Any = None
    """Of ``"survival"``: the time of every row, in the unit that prints."""
    units: Any = None
    """In a subgroup: gives the `Units` of these groups, see ``_subgroups.py``."""
    weighted: Weighted | None = None
    """In a survey: what stands behind the row, see ``_weights.py``."""

    def named(self, names: Sequence[str]) -> Source:
        """The same source, on the row of these statistics."""
        return replace(self, names=tuple(names))


Pairs = list[tuple[Group, Group]]


@dataclass
class Plan:
    """One ``.compare()``: who with whom, and how."""

    pairs: Pairs
    way: Way
    place: str
    texts: list[str | None]
    of: tuple[str, ...] | None = None
    method: Any = None
    """One text, or a dictionary by the name of a measure or a test."""
    more: dict[str, Any] = field(default_factory=dict)
    """Other words of the statistics, such as ``ties="breslow"``."""
    used: set[str] = field(default_factory=set)
    """The words of ``more`` and ``method`` that did something."""
    heard: Mapping[str, Any] = field(default_factory=dict)
    """In ``.p_values()``: the ``more`` of the comparison. A test that knows such a
    word follows it, so that p-value and interval belong together."""
    heard_method: Any = None
    """In ``.p_values()``: the ``method`` of the comparison."""
    refused: list[InputError] = field(default_factory=list)
    for_model: tuple[str, ...] = ()
    """``use`` and ``weights``, if they were said: only a model can follow them."""
    title: str = ""
    """Of its part of the table, if there are several."""
    adjusted: tuple[Pattern, ...] = ()
    """The rows of ``"adjusted mean (ci)"``. Empty: the usual one."""
    p_of: Callable[..., tuple[float | None, str]] | None = None
    """For ``{stars}``: the p-value of an effect, and its test."""
    homes: dict[tuple[Any, ...], Row] = field(default_factory=dict)
    """The row where the effect of a thing stands, for its p-value."""

    @property
    def modelled(self) -> bool:
        return bool(self.way.adjust) or self.way.model is not None


@dataclass(frozen=True)
class Pair:
    """Two groups on one row, for one measure."""

    ask: Any
    source: Source
    g: Group
    ref: Group
    plan: Plan
    at: float | None = None
    """The 90 of ``"difference at 90"``."""

    @property
    def way(self) -> Way:
        return self.plan.way

    def call(self, function: Effect, *args: Any, name: str = "", **own: Any) -> Answer:
        return _call(function, self.plan, name, *args, **own)

    def fitted(self, logs: bool = False) -> Fit:
        """The model of this row: all original groups in it, or only these two."""
        return fit(self.ask, self.source, self.inside(), self.ref, self.way, logs)

    def inside(self) -> list[Group]:
        """The groups of the model that have values here."""
        if self.source.rows is None:
            return self.asked()
        return [g for g in self.asked() if self._has_rows(g)]

    @property
    def possible(self) -> bool:
        """A model needs both groups. At one visit a group can be without values."""
        here = {g.key for g in self.inside()}
        return {self.g.key, self.ref.key} <= here

    def asked(self) -> list[Group]:
        """The groups of the model, also those without values."""
        groups = [self.g, self.ref]
        if self.way.everybody:
            groups += [
                one
                for one in self.ask.groups
                if one.kind == SINGLE
                and one.names[1:] == self.g.names[1:]
                and not any(_overlap(one, g) for g in (self.g, self.ref))
            ]
        order = [g.key for g in self.ask.groups]
        return sorted(groups, key=lambda g: order.index(g.key))

    def _has_rows(self, g: Group) -> bool:
        if self.source.units is not None:
            return len(self.source.units([g]).y) > 0
        if self.way.model is not None or self.source.kind == "share":
            return bool(g.members.any())
        assert self.source.rows is not None
        return bool(self.source.rows(g).any())

    def modelled(self, logs: bool = False) -> Answer:
        """The effect from the model."""
        if not self.possible:
            return Answer("", NAN)
        found = self.fitted(logs)
        source, by = self.source, self.ask.people.by[0]
        if self.g.key not in found_levels(found, by):
            return Answer("", NAN, method=_model_name(found, self))
        rows = found.compare_means(by, reference=self.ref.key)
        visit = None if self.way.model is None else source.visits
        for row in rows:
            here = dict(row.at).get(visit.time) if visit else None
            if row.level == self.g.key and here == (visit.label if visit else None):
                name = _model_name(found, self)
                return Answer(
                    row.measure, row.estimate, row.std_error, row.conf_low,
                    row.conf_high, self.way.confidence, name, row.statistic, row.df,
                    p_value=row.p_value, method=name,
                )  # fmt: skip
        return Answer("", NAN)

    def tables(self) -> tuple[list[list[int]], list[list[int]]]:
        """Events and subjects of both groups in each stratum."""
        units, stratum, count = units_of(
            self.ask, self.source, [self.g, self.ref]
        ).strata(self.way.strata)
        found = units.counts(stratum, count, 2)
        return found[:, :, 1].tolist(), found.sum(axis=2).tolist()


def found_levels(found: Fit, column: str) -> set[Any]:
    return {one.level for one in found.levels if one.column == column}


def _model_name(found: Fit, pair: Pair) -> str:
    """The name of the model, for a note."""
    kind = pair.source.kind
    if pair.way.model is not None:
        from .stat.mmrm import covariance_name

        shape = f"{covariance_name(pair.way.model.covariance)} covariance"
        error = {"kenward-roger": "Kenward-Roger", "satterthwaite": "Satterthwaite"}
        df = error.get(pair.way.model.df, pair.way.model.df)
        return f"mixed model for repeated measures ({shape}, {df})"
    return {
        "numbers": "analysis of covariance" if pair.way.adjust else "linear model",
        "share": "logistic model",
        "survival": "Cox model",
    }.get(kind, found.kind)


Effect = Callable[..., Answer]


@dataclass(frozen=True)
class Measure:
    """One way to compare two groups."""

    name: str
    kind: str
    """How it prints: ``"share"``, ``"centre"`` or ``"ratio"``."""
    make: Callable[[Pair], Answer]
    beside: str = ""
    """The statistic of the row where it stands."""
    scale: float = 1.0
    sign: str = "minus"
    what: str = ""
    """What it is, for the note."""


# ---- effects


OPTIONS = {
    "correction", "equal_variances", "equal_within", "gamma", "higher_is_better",
    "not_worse_by", "rho", "scores", "test", "ties", "window",
}  # fmt: skip
"""What a table passes on. A function of ``ts.stat`` knows more words, such as
``paired``, that mean something else or nothing for the groups of a table."""


def _call(function: Effect, plan: Plan, name: str, *args: Any, **own: Any) -> Answer:
    """Call a statistic with the words that it knows."""
    known = inspect.signature(function).parameters
    for word, value in {**plan.heard, **plan.more}.items():
        if word in known and word in OPTIONS:
            plan.used.add(word)
            own[word] = value
    method = plan.method
    if isinstance(method, Mapping):
        method = method.get(name)
        if method is not None:
            plan.used.add(f"method {name}")
            return function(*args, method=method, **own)
    if method is not None and "method" in known:
        try:
            out = function(*args, method=method, **own)
        except InputError as error:  # a method of another row of the table
            plan.refused.append(error)
        else:
            plan.used.add("method")
            return out
    return function(*args, **own)


def _means(pair: Pair) -> Answer:
    from .stat.numbers import margin_of_mean, t_test

    if pair.plan.modelled or pair.way.strata:
        limits = _margins_of_means(pair.plan)
        out = pair.modelled()
        return out if limits is None else margin_of_mean(out, limits)
    a, b = pair.source.of(pair.g), pair.source.of(pair.ref)
    if len(a) < 2 or len(b) < 2:
        return Answer("difference", NAN)
    return pair.call(t_test, a, b, name="difference", confidence=pair.way.confidence)


def _margins_of_means(plan: Plan) -> tuple[float, float] | None:
    """The margins for a difference that a model gives."""
    from .stat.shares import _margins

    said = {**plan.heard, **plan.more}
    words = {w: said.get(w) for w in (*MARGINS, "higher_is_better")}
    plan.used |= {w for w, value in words.items() if value is not None}
    return _margins(**words, shares=False)


def _medians(pair: Pair) -> Answer:
    from .stat.ranks import hodges_lehmann

    a, b = pair.source.of(pair.g), pair.source.of(pair.ref)
    if len(a) < 2 or len(b) < 2:
        return Answer("median difference", NAN)
    return pair.call(
        hodges_lehmann, a, b, name="median difference", confidence=pair.way.confidence
    )


def _standardized(pair: Pair) -> Answer:
    from .stat.numbers import standardized_difference, standardized_difference_shares

    if pair.plan.modelled or pair.way.strata:
        raise InputError(
            ".compare(): a standardized difference knows no strata= and no adjust=."
        )
    a, b = pair.source.of(pair.g), pair.source.of(pair.ref)
    name = "standardized difference"
    if pair.source.kind == "share":
        a, b = ([one[0], one[1] - one[0]] for one in (a, b))
        return pair.call(
            standardized_difference_shares, a, b, name=name,
            confidence=pair.way.confidence,
        )  # fmt: skip
    if len(a) < 2 or len(b) < 2:
        return Answer(name, NAN)
    return pair.call(
        standardized_difference, a, b, name=name, confidence=pair.way.confidence
    )


def _mean_ratio(pair: Pair) -> Answer:
    from .stat.numbers import geometric_mean_ratio

    if pair.plan.modelled or pair.way.strata:
        out = pair.modelled(logs=True)
        if not out.method:
            return Answer("mean ratio", NAN)
        back = {
            k: None if v is None else float(np.exp(v))
            for k, v in (
                ("estimate", out.estimate), ("conf_low", out.conf_low),
                ("conf_high", out.conf_high),
            )
        }  # fmt: skip
        name = f"{out.method} on the log scale"
        return out.with_(**back, std_error=None, conf_method=name, method=name)
    a, b = pair.source.of(pair.g), pair.source.of(pair.ref)
    if len(a) < 2 or len(b) < 2:
        return Answer("mean ratio", NAN)
    return pair.call(
        geometric_mean_ratio, a, b, name="mean ratio", confidence=pair.way.confidence
    )


def _of_shares(name: str, plain: str, inside: str) -> Callable[[Pair], Answer]:
    def effect(pair: Pair) -> Answer:
        from .stat import shares, strata

        more: dict[str, Any] = {"name": name, "confidence": pair.way.confidence}
        if pair.plan.modelled:
            return pair.modelled()
        a, b = pair.source.of(pair.g), pair.source.of(pair.ref)
        if not (a[1] and b[1]):
            return Answer(name, NAN)
        if pair.way.strata:
            return pair.call(getattr(strata, inside), *pair.tables(), **more)
        function = getattr(shares, plain)
        return pair.call(function, [a[0], b[0]], [a[1], b[1]], **more)

    return effect


def _hazard_ratio(pair: Pair) -> Answer:
    from .stat.survival import hazard_ratio

    if pair.plan.modelled:
        pair.plan.used.add("ties")
        return pair.modelled()
    time, event, group, strata = _both_curves(pair)
    if not (group == 1).any() or not (group == 0).any():
        return Answer("hazard ratio", NAN)
    return pair.call(
        hazard_ratio, time, event, group, name="hazard ratio",
        strata=strata, confidence=pair.way.confidence, ties=pair.way.ties,
    )  # fmt: skip


def _both_curves(pair: Pair) -> tuple[Any, Any, Any, Any]:
    """Time, event, 1 for the group and 0 for the reference, and the stratum."""
    units, stratum, _ = units_of(pair.ask, pair.source, [pair.g, pair.ref]).strata(
        pair.way.strata
    )
    group = (units.group == 0).astype(int)
    time = pair.source.time[units.rows]
    return time, units.y, group, stratum if pair.way.strata else None


def _at_time(name: str, plain: str, **own: Any) -> Callable[[Pair], Answer]:
    def effect(pair: Pair) -> Answer:
        from .stat import survival

        time, event, group, _ = _both_curves(pair)
        if not (group == 1).any() or not (group == 0).any():
            return Answer(name, NAN)
        return pair.call(
            getattr(survival, plain), time, event, group, pair.at, name=name,
            reference=0, confidence=pair.way.confidence, **own,
        )  # fmt: skip

    return effect


def _of_quantiles(name: str, p: float) -> Callable[[Pair], Answer]:
    def effect(pair: Pair) -> Answer:
        from .stat.survival import survival_quantile_difference

        time, event, group, _ = _both_curves(pair)
        if not (group == 1).any() or not (group == 0).any():
            return Answer(name, NAN)
        return pair.call(
            survival_quantile_difference, time, event, group, p, name=name,
            reference=0, confidence=pair.way.confidence,
        )  # fmt: skip

    return effect


def _of_rates(plain: str) -> Callable[[Pair], Answer]:
    def effect(pair: Pair) -> Answer:
        from .stat import rates

        a, b = pair.source.of(pair.g), pair.source.of(pair.ref)
        if not (a[1] and b[1]):
            return Answer(plain, NAN)
        return pair.call(
            getattr(rates, plain), [a[0], b[0]], [a[1], b[1]],
            name=plain.replace("_", " "), confidence=pair.way.confidence,
        )  # fmt: skip

    return effect


MEASURES: dict[str, dict[str, Measure]] = {
    kind: {m.name: m for m in many}
    for kind, many in {
        "numbers": [
            Measure("difference", "centre", _means, "mean", what="Difference in means"),
            Measure("median difference", "centre", _medians, "median"),
            Measure("standardized difference", "ratio", _standardized, "mean"),
            Measure(
                "mean ratio", "ratio", _mean_ratio, "geometric mean", sign="/",
                what="Ratio of geometric means",
            ),
        ],
        "share": [
            Measure(
                "difference", "share",
                _of_shares("difference", "risk_difference", "common_risk_difference"),
                scale=100, what="Difference in proportions (percentage points)",
            ),
            Measure(
                "risk ratio", "ratio",
                _of_shares("risk ratio", "risk_ratio", "common_risk_ratio"), sign="/",
            ),
            Measure(
                "odds ratio", "ratio",
                _of_shares("odds ratio", "odds_ratio", "common_odds_ratio"), sign="/",
            ),
            Measure("standardized difference", "ratio", _standardized),
        ],
        "survival": [
            Measure("hazard ratio", "ratio", _hazard_ratio, sign="/"),
            Measure(
                "difference at", "share",
                _at_time("difference at", "survival_difference"), scale=100,
                what="Difference in event-free probabilities (percentage points)",
            ),
            Measure(
                "median difference", "centre", _of_quantiles("median difference", 0.5),
                what="Difference in medians",
            ),
            Measure(
                "q1 difference", "centre", _of_quantiles("q1 difference", 0.25),
                what="Difference in first quartiles",
            ),
            Measure(
                "q3 difference", "centre", _of_quantiles("q3 difference", 0.75),
                what="Difference in third quartiles",
            ),
            Measure(
                "mean time difference to", "centre",
                _at_time("mean time difference to", "rmst"),
                what="Difference in mean times",
            ),
            Measure(
                "mean time ratio to", "ratio",
                _at_time("mean time ratio to", "rmst", measure="ratio"), sign="/",
                what="Ratio of mean times",
            ),
        ],
        "rate": [
            Measure("rate ratio", "ratio", _of_rates("rate_ratio"), sign="/"),
            Measure("rate difference", "ratio", _of_rates("rate_difference")),
        ],
    }.items()
}  # fmt: skip
"""What fits each kind of row. The first one is taken if nothing is written."""
OF_TIMES = ("median difference", "q1 difference", "q3 difference")
"""Of two curves: as many decimals as the medians of the table have."""
ADJUSTED = ("difference", "mean ratio", "odds ratio", "hazard ratio")
"""Measures that a model can give."""


# ---- the steps


def apply(ask: Any, board: Board, after: Sequence[Any]) -> None:
    """Add what the steps ask for."""
    if after and ask.name == "correlations":
        raise InputError(
            f".{after[0].name}(): ts.correlations() tests each pair itself. For its "
            'p-values write .stats(["r", "p"]), and for stars stars=True.'
        )
    if ask.people.weights is not None:
        ask.people.weights.check_steps(after)
    several = sum(step.name == "compare" for step in after) > 1
    waiting: list[Plan] = []
    last: list[Plan] = []
    tested: tuple[Plan, Any] | None = None
    names = [step.name for step in after]
    after = [  # a .p_values() directly before another one is replaced by it
        step
        for i, step in enumerate(after)
        if names[i : i + 2] != ["p_values", "p_values"]
    ]
    for step in after:
        if step.name == "p_values" and step.options["stars"]:
            board.limits = step.options["stars"]
    if "subgroups" in names[:-1]:
        raise InputError(
            ".subgroups() is the last step. Write .p_values() and .compare() before it."
        )
    for i, step in enumerate(after):
        if step.name == "compare":
            plan = read_plan(ask, board, step.options)
            if several:
                text = plan.way.text(lambda c: _label_of(ask, c))
                plan.title = text[:1].upper() + text[1:] if text else "Not adjusted"
            starred = any(STARS in str(text) for text in plan.texts)
            later = [s.options for s in after[i + 1 :] if s.name == "p_values"]
            if starred:
                plan.p_of = _p_of_effects(
                    ask, board, plan, later[0] if later else {"tests": None}
                )
            _compare(ask, board, plan)
            if starred and not later:  # so that the notes name the test
                _p_values(ask, board, {"tests": None}, [plan], show=False)
            waiting.append(plan)
            last = [plan]
        elif step.name == "p_values":
            _p_values(ask, board, step.options, waiting or last)
            if last:
                tests, correct, _, said = _asked_tests(board, step.options)
                if correct is None:
                    tested = _with_own(ask, last[0], said), tests
            waiting = []
        elif step.name == "subgroups":
            from ._subgroups import subgroups

            plans = waiting if len(waiting) > 1 else last
            subgroups(ask, board, plans, step.options, tested)
            return
    ours = {c.key for c in board.columns if c.role != "group"}
    written = [
        text
        for row in board.rows
        for key, text in row.cells.items()
        if key in ours or row.kind in ("effect", "p")
    ]
    board.note_no_value(written)


def _label_of(ask: Any, column: str) -> str:
    for data in (ask.data, ask.people.table):
        if data.label(column) != column:
            return str(data.label(column))
    return column


def read_plan(ask: Any, board: Board, options: Mapping[str, Any]) -> Plan:
    """What the words of ``.compare()`` mean."""
    said = dict(options)
    groups = said.pop("groups", None)
    pairs = pairs_of(ask, said.pop("to", None), groups)
    place = said.pop("place", None)
    kinds = {r.source.kind for r in board.rows if r.source is not None}
    if place is None:
        down = kinds == {"survival"} and ask.options["across"] is None
        place = "below" if down else "beside"
    one_of(place, ("beside", "below"), "place")
    for_model = _for_model(said)
    way, method = _way(ask, said, ".compare()")
    asked = said.pop("measure", None)
    texts = list(asked) if isinstance(asked, list | tuple) else [asked]
    texts, adjusted = _adjusted_cells(texts, way)
    for text in texts:
        label, cell = _split_label(text) if isinstance(text, str) else (None, "")
        if label is not None and not f"{cell} ".startswith(f"{label.lower()} "):
            raise InputError(
                f".compare(): a name of your own, {label!r}, is not possible here. "
                "Leave it out, and change the heading afterwards with .texts()."
            )
    of = said.pop("of", None)
    return Plan(
        pairs, way, place, texts, None if of is None else _names(of, "of="), method,
        {k: v for k, v in said.items() if v is not None}, for_model=for_model,
        adjusted=adjusted,
    )  # fmt: skip


_ADJUSTED = re.compile(r"\badjusted[ _]mean\b", re.IGNORECASE)


def _adjusted_cells(
    texts: list[Any], way: Way
) -> tuple[list[Any], tuple[Pattern, ...]]:
    """Take ``"adjusted mean (ci)"`` out of the measures: it has a row of its own."""
    mine = [t for t in texts if isinstance(t, str) and _ADJUSTED.search(t)]
    if not mine:
        return texts, ()
    if not (way.adjust or way.strata or way.model is not None):
        raise InputError(
            f".compare(): {mine[0]!r} needs a model. Add adjust= with your columns, "
            'for example adjust=["age"].'
        )
    rest = [t for t in texts if t not in mine]
    if not rest:
        raise InputError(
            f".compare(): {mine[0]!r} compares nothing. Write what to compare too: "
            f"[{mine[0]!r}, 'difference (ci)']."
        )
    cells = []
    for text in mine:
        cell = read_all(_ADJUSTED.sub("mean", text), "mean", ".compare()")[0]
        if any(slot.base not in ("mean", "se") for slot in cell.slots):
            raise InputError(
                f".compare(): {text!r} does not work. An adjusted mean has only its se "
                "and ci: 'adjusted mean (se)' or 'adjusted mean (ci)'."
            )
        label = cell.own_label
        if label is None:
            label = cell.label(way.confidence)
            label = f"Adjusted {label[:1].lower()}{label[1:]}"
        cells.append(replace(cell, own_label=label))
    return rest, tuple(cells)


def _for_model(said: Mapping[str, Any]) -> tuple[str, ...]:
    return tuple(k for k in ("use", "weights") if said.get(k) is not None)


def _check_margin(board: Board, plan: Plan, word: str) -> None:
    """0.1 is 10 percentage points in one row, and 0.1 years in the next."""
    if not (said := [name for name in MARGINS if name in plan.more]):
        return
    found = {
        r.source.kind: r.source.column
        for r in board.rows
        if r.source is not None and _wanted(plan, r.source)
    }
    if "numbers" in found and {"share", "table"} & {*found}:
        raise InputError(
            f"{word}: {said[0]}= is one margin, and this table has means and "
            f"percentages. Name the column that it is for: of={found['numbers']!r}."
        )


def _check_model_words(board: Board, plan: Plan, word: str) -> None:
    """``use=`` and ``weights=`` say how a model is made, and do nothing without one."""
    if not plan.for_model:
        return
    means = any(
        r.source is not None and r.source.kind == "numbers" and _wanted(plan, r.source)
        for r in board.rows
    )
    model = plan.modelled or (means and bool(plan.way.strata))
    for name in plan.for_model:
        if not model:
            raise InputError(
                f"{word}: {name}= belongs to a model, and there is none. Add "
                f'adjust=["age"] with your columns, or leave {name}= out.'
            )
        if name == "weights" and not means:
            raise InputError(
                f"{word}: weights= is for adjusted means, and this table compares "
                "none. Leave it out."
            )


USE = ("all groups", "compared groups")


def _way(ask: Any, said: dict[str, Any], word: str) -> tuple[Way, Any]:
    """``strata=``, ``adjust=``, ``method=`` and the like, taken out of ``said``."""
    method, model = said.pop("method", None), said.pop("model", None)
    if isinstance(method, Mmrm) or method == "mmrm":
        method, model = None, method
    if model == "mmrm":
        model = Mmrm()
    if model is not None and not isinstance(model, Mmrm):
        raise InputError(f"{word}: model= can be ts.mmrm(), nothing else.")
    use = said.pop("use", None) or USE[0]
    weights = said.pop("weights", None) or "equal"
    one_of(use, USE, "use")
    one_of(weights, ("equal", "observed"), "weights")
    way = Way(
        _names(said.pop("strata", None), "strata="),
        _names(said.pop("adjust", None), "adjust="),
        model, use == USE[0], weights, said.pop("confidence", None) or ask.confidence,
        ties=said.get("ties") or "efron",
    )  # fmt: skip
    known = {*ask.data.names, *ask.people.table.names}
    for name in [*way.strata, *(c for a in way.adjust for c in columns_of(a))]:
        if name not in known:
            table = ask.data if name in ask.data.names else ask.people.table
            table.need(name, "strata=" if name in way.strata else "adjust=")
    if both := set(way.strata) & {c for a in way.adjust for c in columns_of(a)}:
        raise InputError(f"{word}: {min(both)} is in strata= and in adjust=.")
    if not 0 < way.confidence < 1:
        raise InputError("confidence= is a proportion between 0 and 1, such as 0.95.")
    if (way.strata or way.adjust or model) and not ask.people.by:
        raise InputError(f"{word} needs groups. Name them with by=.")
    return way, method


def _names(names: Any, word: str) -> tuple[str, ...]:
    if names is None:
        return ()
    if isinstance(names, Mapping):
        raise InputError(f"{word} write a list of columns: {[*names] or ['age']}.")
    return (names,) if isinstance(names, str) else tuple(map(str, names))


ALL = "all pairs"


def _need_two(ask: Any, single: Sequence[Group], word: str) -> None:
    if len(single) > 1:
        return
    if ask.people.by and single:
        what = f"{ask.people.by[0]} has only one, {single[0].key!r}."
    elif isinstance(ask.options.get("rows"), str):  # a crosstab
        what = "Name them with by=. To test the rows against the columns: .p_values()."
    else:
        what = "Name them with by=."
    raise InputError(f"{word} needs at least two groups. {what}")


def pairs_of(ask: Any, to: str | None, only: Sequence[str] | None) -> Pairs:
    """Who is compared with whom. With two headings the other one stays the same."""
    single = [g for g in ask.groups if g.kind == SINGLE]
    usable = [g for g in ask.groups if g.kind in (SINGLE, JOINED)]
    _need_two(ask, single, ".compare()")
    if to == ALL:
        out = [
            (g, ref)
            for i, ref in enumerate(single)
            for g in single[i + 1 :]
            if g.names[1:] == ref.names[1:]
        ]
    else:
        at, refs = _references(ask, to, single)
        out = [
            (g, ref)
            for ref in refs
            for g in usable
            if g.key != ref.key
            and all(
                a == b
                for i, (a, b) in enumerate(zip(g.names, ref.names, strict=True))
                if i != at
            )
        ]
        out.sort(key=lambda p: [g.key for g in ask.groups].index(p[0].key))
    if only is not None:
        names = [only] if isinstance(only, str) else [*only]
        inside = {k.key for pair in out for k in pair}
        found = [g for g in ask.groups if g.key in inside]
        known = {n: None for g in found for n in (g.key, *g.names)}
        for name in names:
            if name not in known:
                raise InputError(
                    f"groups=: {name!r} is not compared here. "
                    + nearest(name, known, "The groups are")
                )
        out = [(g, r) for g, r in out if {g.key, *g.names} & {*names}]
        if not out:
            who = f"compared with {names[0]!r}" if names else "compared"
            raise InputError(f"groups=: name a group that is {who}.")
    fine = [(g, ref) for g, ref in out if not _overlap(g, ref)]
    if not fine:
        name = to if to is not None else single[0].key
        raise InputError(
            f".compare(): no group can be compared with {name!r}, because the "
            "same subjects are in both."
        )
    return fine


def _references(
    ask: Any, to: str | None, single: list[Group]
) -> tuple[int, list[Group]]:
    """The place of the heading that differs, and the groups to compare with."""
    if to is None:
        to = single[0].names[0]
    for at in range(len(single[0].names)):
        found = [g for g in ask.groups if g.names[at] == to and g.kind != "total"]
        if found:
            return at, found
    return 0, [ask.people.group(to, ".compare()")]


def _overlap(a: Group, b: Group) -> bool:
    """Nobody may be on both sides."""
    return bool((a.members & b.members).any())


def _compare(ask: Any, board: Board, plan: Plan) -> None:
    _check_margin(board, plan, ".compare()")
    if names := [*dict.fromkeys(n for row in board.rows for n in row.others)]:
        _each_value(ask, board, plan, names)
    else:
        homes = _adjusted_rows(ask, board, plan)
        (_below if plan.place == "below" else _beside)(ask, board, plan, homes)
    check_used(plan, ".compare()")
    _check_model_words(board, plan, ".compare()")


def _each_value(ask: Any, board: Board, plan: Plan, names: Sequence[str]) -> None:
    """``across="values"``: one column for the value, and one for its change."""
    if plan.place == "below":
        raise InputError(
            '.compare(): with across="values" the comparison stands beside the values. '
            'Leave place="below" out.'
        )
    if lost := [name for name in plan.of or () if name not in names]:
        raise InputError(
            f"of=: the table has no column {lost[0]!r}. "
            + nearest(lost[0], names, "The columns are")
        )
    chosen = [name for name in names if plan.of is None or name in plan.of]
    for name in chosen:
        for row in board.rows:
            row.source = row.others.get(name)
        before = {c.key for c in board.columns}
        _beside(ask, board, replace(plan, of=(name,)), {})
        label = next(r.source.label for r in board.rows if r.source is not None)
        for column in board.columns:
            if column.key not in before:
                column.label = f"{label}\n{column.label}"
    if len(chosen) > 1:  # .p_values() needs one of them
        for row in board.rows:
            row.source = None


def check_used(plan: Plan, word: str) -> None:
    """A word that did nothing is a mistake, and nobody would see it."""
    for name in plan.more:
        if name not in plan.used:
            known = OPTIONS
            words = [w for w in (*known, *_WORDS) if w != name]
            hint = "" if name in known else nearest(name, words)
            text = f"{word}: {name}= does not fit this comparison. {hint}"
            raise InputError(text.rstrip())
    if isinstance(plan.method, Mapping):
        for name in plan.method:
            if f"method {name}" not in plan.used:
                raise InputError(
                    f"{word}: method= names {name!r}, which is not in this table."
                )
    elif plan.method is not None and "method" not in plan.used:
        if plan.refused:
            raise plan.refused[0]
        raise InputError(f"{word}: method={plan.method!r} does not fit this table.")


_INTERNAL = {
    "x", "y", "events", "out_of", "time", "event", "group", "treated", "strata",
    "reference", "confidence", "until", "at", "measure", "covariates", "tables",
    "table", "groups", "p", "x_strata", "y_strata", "person_time",
}  # fmt: skip
_WORDS = ("strata", "adjust", "model", "use", "weights", "of", "place", "groups")


def _statistics() -> list[Callable[..., Any]]:
    from .stat import ranks, shares, strata, survival
    from .stat.numbers import geometric_mean_ratio, t_test

    return [
        t_test, geometric_mean_ratio, ranks.wilcoxon, ranks.hodges_lehmann,
        shares.risk_difference, shares.chi_square, strata.common_risk_difference,
        strata.cmh, survival.hazard_ratio, survival.log_rank,
        survival.survival_quantile_difference,
    ]  # fmt: skip


Homes = dict[int, Row]
"""By the id of a row: the row where its effect stands."""


def _adjusted_rows(ask: Any, board: Board, plan: Plan) -> Homes:
    """``Adjusted mean (SE)`` below the statistics of a column, if a model gives it."""
    out: Homes = {}
    usual = plan.modelled and any(_may_be_mean(t) for t in plan.texts)
    if not usual and not plan.adjusted:
        return out
    patterns = plan.adjusted or read_all("Adjusted mean (SE): mean (se)")
    in_columns = ask.options.get("across") == "stats"
    beside = {c.group.key if in_columns and c.group else c.key for c in board.columns}
    seen: set[tuple[Any, ...]] = set()
    for row in list(board.rows):
        source: Source | None = row.source
        if source is None or source.kind != "numbers" or "mean" not in source.names:
            continue
        if row.kind == "heading" or not _wanted(plan, source):
            continue
        if _thing(source) in seen:
            continue
        seen.add(_thing(source))
        cells: dict[str, list[str]] = {}
        for g, ref in plan.pairs:
            pair = Pair(ask, source, g, ref, plan)
            if not pair.possible:
                continue
            found = pair.fitted()
            by = ask.people.by[0]
            visit = source.visits if plan.way.model is not None else None
            for one in found.adjusted_means(by):
                here = dict(one.at).get(visit.time) if visit else None
                key = str(one.level)
                if here != (visit.label if visit else None) or key not in beside:
                    continue
                if key in cells:
                    if not plan.way.everybody:
                        board.note(
                            f"Adjusted mean of {key}: estimated in the first "
                            f"comparison that includes {key}."
                        )
                    continue
                have = Have(
                    {
                        "mean": one.estimate,
                        "se": one.std_error,
                        "mean ci": (one.conf_low, one.conf_high),
                    },
                    places=source.places,
                    methods=dict.fromkeys(
                        ("mean", "se", "mean ci"), _model_name(found, pair)
                    ),
                    confidence=plan.way.confidence,
                )
                cells[key] = [
                    board.write(
                        pattern, have, source.behind, table="adjusted means",
                        column=source.column, within=source.within, group=key,
                    )
                    for pattern in patterns
                ]  # fmt: skip
        if not cells:
            continue
        if in_columns:
            for key, texts in cells.items():
                for pattern, text in zip(patterns, texts, strict=True):
                    row.cells[_adjusted_column(board, key, pattern.label())] = text
            out[id(row)] = row
            continue
        deep = row.indent + (not _under_heading(board.rows, row))
        new = []
        for i, pattern in enumerate(patterns):
            own = {key: texts[i] for key, texts in cells.items()}
            new.append(Row(pattern.label(), own, deep, "value", row.block))
            if row.line:
                new[-1].line = f"{row.block}|adjusted mean" + f" {i}" * (i > 0)
        put_after(board, _end_of(board, row), new)
        out[id(row)] = new[0]
    if out and not in_columns:
        board.unfold()
    elif not out and plan.adjusted:
        raise InputError(
            ".compare(): there is an adjusted mean only for a mean, and this table "
            'shows no mean. Write .stats("mean (sd)") first.'
        )
    return out


def _adjusted_column(board: Board, group: str, label: str) -> str:
    """The column behind the statistics of this group."""
    key = f"{group} | {label}"
    if all(c.key != key for c in board.columns):
        last = max(
            i
            for i, c in enumerate(board.columns)
            if c.role == "group" and c.group is not None and c.group.key == group
        )
        new = replace(board.columns[last], key=key, label=label, align="")
        board.columns.insert(last + 1, new)
    return key


def _may_be_mean(text: str | None) -> bool:
    return text is None or text.lower().startswith("difference")


def _under_heading(rows: Sequence[Row], row: Row) -> bool:
    """Does a heading that belongs to this row alone stand above it?

    The heading of a visit holds several columns if the table has several.
    """
    mine = [r for r in rows if r.block == row.block]
    heads = [r for r in mine if r.kind == "heading"]
    if row.source is None:
        return bool(heads)
    thing = _thing(row.source)
    if any(r.source is not None and _thing(r.source) == thing for r in heads):
        return True
    others = {_thing(r.source) for r in mine if r.source is not None}
    return bool(heads) and others == {thing}


def _wanted(plan: Plan, source: Source) -> bool:
    return plan.of is None or source.column in plan.of


# ---- beside


def _beside(ask: Any, board: Board, plan: Plan, homes: Homes) -> None:
    for g, ref in plan.pairs:
        for text in plan.texts:
            cells: list[tuple[Row, str]] = []
            names: dict[str, Measure] = {}
            seen: set[tuple[Any, ...]] = set()
            for row in board.rows:
                if (what := _told_by(row, text)) in seen:
                    continue  # another row of the same column has it
                found = _effect(ask, board, row, g, ref, text, plan)
                if found is not None:
                    seen.add(what)
                    home = homes.get(id(row)) or _own_row(board, row, text, found[1])
                    cells.append((home, found[0]))
                    plan.homes[_thing(row.source)] = home
                    names[found[1].name] = found[1]
            if not cells:
                raise InputError(_nothing_fits(board, text, plan))
            column = _column(board, g, ref, names, text, plan)
            put_column(board, column)
            for row, cell in cells:
                row.cells[column.key] = cell


def put_column(board: Board, column: Column) -> None:
    """Put a column behind the last one, or behind its own block.

    The block is used if two groups of the same block are compared. A heading would
    are listed twice otherwise.
    """
    g, ref, place = column.group, column.ref, len(board.columns)
    if g and ref and len(g.names) > 1 and g.names[0] == ref.names[0]:
        mine = [i for i, c in enumerate(board.columns) if c.spanners[:1] == g.names[:1]]
        place = max(mine) + 1 if mine else place
    board.columns.insert(place, column)


def _thing(source: Source) -> tuple[Any, ...]:
    return source.column, source.within, source.level


def _told(row: Row) -> tuple[Any, ...]:
    """What a row is about. A percent and a rate of the same line are two things."""
    source: Source | None = row.source
    return () if source is None else (source.kind, *_thing(source))


def _told_by(row: Row, text: str | None) -> tuple[Any, ...]:
    """What a row is about, and the measure that belongs to it."""
    if row.source is None or row.source.kind not in MEASURES:
        return ()
    return *_told(row), _pattern(text, row.source.kind, row.source.names)[1]


SHOWS = {
    "difference at": "event-free",
    "median difference": "median",
    "q1 difference": "q1",
    "q3 difference": "q3",
    "mean time difference to": "mean time",
    "mean time ratio to": "mean time",
}
"""The number of a survival table that a difference belongs to."""


def _own_row(board: Board, row: Row, text: str | None, measure: Measure) -> Row:
    """The row that shows the numbers of this difference: the one of month 6."""
    if row.source.kind != "survival":
        return row
    at = _pattern(text, "survival", ())[2]
    word = SHOWS.get(measure.name, measure.beside)
    mine = [r for r in board.rows if r.block == row.block and word in r.shows]
    for r in mine:
        if r.kind != "heading" and r.moment == at:
            return r
    return next((r for r in mine if r.kind == "heading"), row)


def _nothing_fits(board: Board, text: str | None, plan: Plan) -> str:
    kinds = {r.source.kind for r in board.rows if r.source is not None}
    known = [m for k in kinds for m in MEASURES.get(k, {})]
    if plan.of is not None:
        columns = [r.source.column for r in board.rows if r.source is not None]
        lost = [name for name in plan.of if name not in columns]
        if lost:
            return f"of=: the table has no column {lost[0]!r}. " + nearest(
                lost[0], [c for c in columns if c], "The columns are"
            )
    if not kinds:
        return (
            ".compare(): this table has no rows that can be compared. If several "
            "columns stand beside each other, put them below each other."
        )
    if (plan.way.strata or plan.modelled) and "Medians: not compared." in board.notes:
        return NO_MEDIANS
    if text is None:
        surveys = any(r.source and r.source.weighted for r in board.rows)
        more = " With weights show means or percents." if surveys else ""
        return f".compare(): this table has nothing that can be compared.{more}"
    fitting = MEASURES["numbers"].get(text.lower().partition(" (")[0])
    if "numbers" in kinds and fitting is not None and fitting.beside:
        return (
            f".compare(): {text!r} stands beside the {fitting.beside}, and this table "
            f"does not show it. Show it first: .stats({fitting.beside!r})."
        )
    fits = ", ".join(map(repr, dict.fromkeys(known)))
    return f".compare(): {text!r} does not fit this table. What fits: {fits}."


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _column(
    board: Board, g: Group, ref: Group, names: Mapping[str, Measure],
    text: str | None, plan: Plan,
) -> Column:  # fmt: skip
    first = next(iter(names.values()))
    signs = {m.sign for m in names.values()}
    at = next((i for i in range(len(g.names)) if g.names[i] != ref.names[i]), -1)
    said = first.sign == "/" or first.name == "standardized difference"
    own = f"{_capital(_named(first, text))}\n" if said else ""
    if len(names) > 1 and len(signs) > 1:
        own = ""
    if len(plan.texts) > 1 and not own and text is not None:
        own = f"{_capital(_named(first, text))}\n"
    sign = first.sign if len(signs) == 1 else "against"
    label = f"{own}{g.names[at]}\n{sign} {ref.names[at]}"
    if around := _in_brackets(text, plan):
        label += f"\n({around})"
    key = f"{g.key} {sign} {ref.key}" + (f", {first.name}" if own or text else "")
    if plan.title:
        key += f", {plan.title}"
    taken = {c.key for c in board.columns}
    tries = chain([key], (f"{key} {i}" for i in count(2)))  # endless: never unpack it
    key = next(k for k in tries if k not in taken)
    above = g.names[:-1] if at else ()
    if len(g.names) > 1 and at == 0:
        above = g.names[1:]
    title = (plan.title,) if plan.title else ()
    spanners = (*above, *title) if at else (*title, *above)
    return Column(key, label, spanners, None, g, "effect", ref)


def _named(measure: Measure, text: str | None) -> str:
    """``"difference at 90"``: the name with its time."""
    if measure.name.endswith((" at", " to")) and text is not None:
        found = _TIMED.search(text)
        if found is not None:
            return f"{measure.name} {found[2]}"
    return measure.name


_AROUND = re.compile(r"\b(ci|se)\b", re.IGNORECASE)


def _in_brackets(text: str | None, plan: Plan) -> str:
    """What stands behind the estimate: ``"95% CI"``, ``"SE"``, ``"SE, 95% CI"``."""
    names = ["ci"] if text is None else [m.lower() for m in _AROUND.findall(text)]
    known = {"ci": ci(plan.way.confidence), "se": "SE"}
    return ", ".join(known[name] for name in dict.fromkeys(names))


_TIMED = re.compile(
    r"(difference at|mean time difference to|mean time ratio to|mean time to)"
    r"\s+(\d+(?:\.\d+)?)",
    re.IGNORECASE,
)


def _pattern(
    text: str | None, kind: str, names: Sequence[str]
) -> tuple[Any, str, float | None]:
    """The cell, which measure it means, and its time."""
    if text is None:
        name = {"survival": "hazard ratio", "rate": "rate ratio"}.get(
            kind, "difference"
        )
        if kind == "numbers" and "mean" not in names:
            if "median" in names:
                name = "median difference"
            elif "geometric mean" in names:
                name = "mean ratio"
        return read_all("estimate (ci)", "estimate", ".compare()")[0], name, None
    if not isinstance(text, str):
        raise InputError(
            f".compare(): write a measure as text, 'difference (ci)', not {text!r}."
        )
    if found := _TIMED.search(text):
        name = found[1].lower().replace("time to", "time difference to")
        shown = text.replace(found[0], "estimate")
        cell = read_all(shown, "estimate", ".compare()")[0]
        return cell, name, float(found[2])
    for name in sorted({m for k in MEASURES.values() for m in k}, key=len)[::-1]:
        spot = re.search(name.replace(" ", "[ _]"), text, re.IGNORECASE)
        if spot is not None:
            if name.endswith((" at", " to")) or re.search(
                r"(\w |[\w-])$", text[: spot.start()]
            ) or text[spot.end() :].startswith("-"):
                break  # "rate difference" is another thing
            shown = text.replace(spot[0], "estimate")
            return read_all(shown, "estimate", ".compare()")[0], name, None
    known = sorted({*MEASURES[kind]})
    raise InputError(
        f".compare(): {text!r} names no comparison. "
        + f"What fits: {', '.join(map(repr, known))}."
    )


def _effect(
    ask: Any,
    board: Board,
    row: Row,
    g: Group,
    ref: Group,
    text: str | None,
    plan: Plan,
) -> tuple[str, Measure] | None:
    """The cell for one row, or ``None`` if the measure does not belong there."""
    source: Source | None = row.source
    if source is None or source.kind not in MEASURES or not _wanted(plan, source):
        return None
    if row.kind == "heading" and source.kind != "survival":
        return None
    pattern, name, at = _pattern(text, source.kind, source.names)
    if "p" in pattern.names:
        raise InputError(
            f".compare(): {text!r} asks for a p-value. Leave it out here and add "
            ".p_values() behind .compare()."
        )
    measure = MEASURES[source.kind].get(name)
    if measure is None or (measure.beside and measure.beside not in source.names):
        return None
    if text is None and plan.modelled and name == "difference":
        if source.kind == "share":
            measure = MEASURES["share"]["odds ratio"]
    if source.weighted is not None and text is None and name != "difference":
        return None
    starred = "stars" in pattern.names
    alone = source.kind == "survival" and name != "hazard ratio"
    if starred and (alone or name == "standardized difference"):
        raise InputError(
            f".compare(): {_named(measure, text)!r} has no p-value of its own, so "
            f"{STARS} does not fit. Leave it out."
        )
    if "se" in pattern.names and measure.sign == "/":
        shown = _named(measure, text)
        raise InputError(
            f".compare(): {text!r} does not work. The standard error of a ratio "
            f"belongs to its logarithm, so do not print it beside the ratio: write "
            f"'{shown} (ci)'. .tables[\"comparisons\"] has it as log_std_error."
        )
    _check_model(measure, source, plan, text)
    if (plan.modelled or plan.way.strata) and measure.name == "median difference":
        if text is not None:
            raise InputError(NO_MEDIANS)
        board.note("Medians: not compared.")
        return None
    pair = Pair(ask, source, g, ref, plan, at)
    if source.weighted is None:
        answer = measure.make(pair)
    else:
        level = plan.way.confidence
        answer = source.weighted.difference(measure.name, g, ref, level)
    known = answer.estimate is not None and answer.estimate == answer.estimate
    if "se" in pattern.names and known and answer.std_error is None:
        raise InputError(
            f".compare(): this method gives no standard error for the {measure.name}. "
            f"Write '{_named(measure, text)} (ci)'."
        )
    p, test = plan.p_of(source, g, ref, name) if starred and plan.p_of else (None, "")
    have = Have(
        {
            "p": p,
            "estimate": _scaled(answer.estimate, measure.scale),
            "se": _scaled(answer.std_error, measure.scale),
            "estimate ci": (
                _scaled(answer.conf_low, measure.scale),
                _scaled(answer.conf_high, measure.scale),
            ),
        },
        places=source.middle if name in OF_TIMES and source.middle else source.places,
        methods={"estimate ci": answer.conf_method or "", "p": test},
        effect=measure.kind,
        measure=measure.name,
        confidence=plan.way.confidence,
    )
    cell = board.write(
        pattern, have, source.behind, table="compare", column=source.column,
        level=source.level, within=source.within, group=g.key, versus=ref.key,
    )  # fmt: skip
    called = _named(measure, text)
    board.say(called.removeprefix(measure.name).strip())
    _record(board, source, g, ref, called, measure.scale, answer, plan)
    interval = any(slot.name != slot.base for slot in pattern.slots)
    _note_effect(ask, board, measure, answer, pair, interval)
    return cell, measure


NO_MEDIANS = (
    ".compare(): medians cannot be compared with strata= or adjust=. Compare the "
    'means, or test the ranks: .p_values("wilcoxon", strata=...).'
)


def _check_model(
    measure: Measure, source: Source, plan: Plan, text: str | None
) -> None:
    """Say what a model, or strata, cannot give."""
    if plan.way.model is not None and source.kind != "numbers":
        raise InputError(
            "ts.mmrm() is for numbers. For this table write adjust= without it."
        )
    timed = source.kind == "survival" and measure.name != "hazard ratio"
    if timed and (plan.way.strata or plan.modelled):
        raise InputError(
            f".compare(): {measure.name!r} works without strata= and adjust=. "
            "With them write 'hazard ratio (ci)'."
        )
    if source.kind == "rate" and (plan.way.strata or plan.modelled):
        raise InputError(
            ".compare(): rates cannot be adjusted here. Use ts.stat.count_model()."
        )
    if not plan.modelled or (measure.name in ADJUSTED and source.kind != "share"):
        return
    if source.kind == "share" and measure.name != "odds ratio":
        raise InputError(
            f".compare(): adjust= gives an odds ratio for percentages, not a "
            f"{measure.name}. Write 'odds ratio (ci)', or use strata=."
        )


def _record(
    board: Board, source: Source, g: Group, ref: Group, name: str, scale: float,
    answer: Answer, plan: Plan,
) -> None:  # fmt: skip
    """One line of ``.tables["comparisons"]``."""
    table = board.tables.setdefault(
        "comparisons",
        {"what": "What was compared: effects with their intervals", "rows": [],
         "sas": "Diffs", "r": "tidy()"},
    )  # fmt: skip
    table["rows"].append(
        {
            "column": source.column, "level": source.level, "within": source.within,
            "group": g.key, "reference": ref.key, "measure": name,
            "estimate": _scaled(answer.estimate, scale),
            "std_error": _scaled(answer.std_error, scale),
            "log_std_error": answer.more.get(
                "log_std_error", answer.more.get("log_se")
            ),
            "conf_low": _scaled(answer.conf_low, scale),
            "conf_high": _scaled(answer.conf_high, scale),
            "p_value": answer.p_value, "df": answer.df,
            "confidence": plan.way.confidence, "conf_method": answer.conf_method,
            "adjusted": plan.way.text(str) or None,
        }
    )  # fmt: skip


def _ties(ties: str) -> str:
    from .stat._cox import named_ties

    return f"{named_ties(ties)} method for ties"


def _interval(method: str) -> str:
    """``"t interval, equal variances"`` for the method ``"t, equal variances"``."""
    known = {"log": "Wald on the log scale", "Wald, log scale": "Wald on the log scale"}
    method = known.get(method, method)
    head, rest = re.fullmatch(  # type: ignore[union-attr]
        r"(.*?)(,.*| (?:of|on|with) .*|)", method
    ).groups()
    if head.split()[0] in ("Exact", "Mid-p", "Normal"):
        head = head[0].lower() + head[1:]
    return f"{head} interval{rest}"


ESTIMATES = {
    "median difference": "Hodges-Lehmann estimate",
    "standardized difference": (
        "difference in means or proportions divided by the pooled SD"
    ),
}
"""What the number is, where its name does not say it."""


def _note_effect(
    ask: Any, board: Board, measure: Measure, answer: Answer, pair: Pair,
    interval: bool = True,
) -> None:  # fmt: skip
    """How the effect is made. ``interval``: does the cell show one?"""
    what = measure.what or _capital(measure.name)
    way = pair.way
    if pair.plan.modelled or (way.strata and pair.source.kind == "numbers"):
        if not answer.method:
            return  # one of the groups is without values here
        found = pair.fitted(measure.name == "mean ratio")
        names = [*way.strata, *(c for a in way.adjust for c in columns_of(a))]
        names = [n for n in dict.fromkeys(names) if n not in ask.people.by]
        if pair.source.visits is not None:
            names = [n for n in names if n != pair.source.visits.time]
        both = [columns_of(a) for a in way.adjust]
        both = [x for x in both if len(x) > 1 and {*x} <= {*names, *ask.people.by}]
        inside = listed(
            [
                *(_label_of(ask, n) for n in names),
                *(" * ".join(_label_of(ask, n) for n in x) for x in both),
            ]
        )
        text = f"{what}: {answer.conf_method or answer.method}"
        text += f" with {inside}" if inside else ""
        if pair.source.kind == "survival" and way.strata:
            inside = listed(_label_of(ask, n) for n in names if n not in way.strata)
            text = f"{what}: {answer.conf_method} with {inside}, stratified by "
            text += listed(_label_of(ask, n) for n in way.strata)
        if pair.source.kind == "survival" and way.ties != "efron":
            text += f", {_ties(way.ties)}"
        everybody = len(pair.asked()) > 2
        text += ", all groups in one model." if everybody else "."
        board.note(text)
        if way.weights == "observed":
            board.note(
                "Adjusted means: categories are weighted by their observed frequencies."
            )
        if way.model is not None:
            _note_visits(board, pair, found)
        if note := left_out(found):
            board.note(note)
        for note in found.notes:
            if AS_NUMBER in note:  # without the help for the person who writes it
                note = f"{note.split(' has only ')[0]} {AS_NUMBER}"
            board.note(note)
        _model_tables(board, pair, found)
        return
    if pair.source.kind != "survival" and measure.name in ESTIMATES:
        text = ESTIMATES[measure.name]
        if interval and answer.conf_method:
            text += f", {_interval(answer.conf_method)}"
        board.note(f"{what}: {text}.")
    elif answer.conf_method:
        inside = f", stratified by {listed(_label_of(ask, s) for s in way.strata)}"
        inside = inside if way.strata else ""
        how = _interval(answer.conf_method) if interval else answer.conf_method
        if measure.name == "hazard ratio":
            how = f"Cox model, {_ties(way.ties)}{inside}"
            how += ", Wald interval" * interval
            if len([g for g in ask.groups if g.kind == SINGLE]) > 2:
                board.note("Hazard ratio: separate model for each pair of groups.")
            inside = ""
        if interval or way.strata or measure.name == "hazard ratio":
            board.note(f"{what}: {how}{inside}.")
    if answer.note:
        board.note(_said_of(ask, pair, answer.note, measure))
    if way.strata and (pair.g, pair.ref) == pair.plan.pairs[0]:
        _note_strata(ask, board, pair.source, pair.plan)


def _said_of(ask: Any, pair: Pair, note: str, measure: Measure) -> str:
    """The note of a statistic, which does not know the table."""
    if pair.source.kind == "survival" and measure.name in OF_TIMES:
        return f"{measure.what}: {note[:1].lower()}{note[1:]}"
    if pair.source.kind == "survival" and measure.name == "hazard ratio":
        events = _both_curves(pair)[1:3]
        none = [
            g.key
            for g, one in ((pair.g, 1), (pair.ref, 0))
            if not events[0][events[1] == one].any()
        ]
        if none:
            return f"Hazard ratio not estimable: no events in {listed(sorted(none))}."
    if note.startswith("In both groups, none"):
        name = _name(ask, pair.source)
        if pair.source.level is not None and pair.source.level != name:
            name = f"{name}, {pair.source.level}"
        behind = pair.source.behind
        where = "".join(f"{text}, " for text in behind.also.values()) if behind else ""
        return f"{where}{name}: {note[:1].lower()}{note[1:]}"
    return note


def _note_strata(
    ask: Any, board: Board, source: Source, plan: Plan, groups: Sequence[Group] = ()
) -> None:
    groups = groups or [*{g.key: g for pair in plan.pairs for g in pair}.values()]
    if note := without_stratum(ask, source, groups, plan.way.strata):
        board.note(note)


def _note_visits(board: Board, pair: Pair, found: Fit) -> None:
    visits = pair.source.visits
    assert visits is not None
    used = found_levels(found, visits.time)
    gone = [v.label for v in visits.levels if v.label not in used]
    if gone:
        board.note(f"Excluded from the model (all values are equal): {listed(gone)}.")


def _same_row(one: dict[str, Any], other: dict[str, Any]) -> bool:
    """Equal, apart from the last digits of a model with another reference."""

    def same(a: Any, b: Any) -> bool:
        if isinstance(a, float) and isinstance(b, float):
            return math.isclose(a, b, rel_tol=1e-7, abs_tol=1e-12) or (
                a != a and b != b
            )
        return bool(a == b)

    return one.keys() == other.keys() and all(same(one[k], other[k]) for k in one)


def _model_tables(board: Board, pair: Pair, found: Fit) -> None:
    """What the model holds, for ``.tables``."""
    source = pair.source
    where: dict[str, Any] = {"column": source.column, "within": source.within}
    if pair.way.model is not None and source.visits is not None:
        where["within"] = _without(source.within, source.visits.label)
    tables: dict[str, tuple[str, list[dict[str, Any]], str, str]] = {
        "model tests": (
            "One test for each predictor of the model (type 3)",
            [t.as_dict() for t in found.tests], "Tests3", "car::Anova()",
        ),
        "model fit": (
            "Rows, subjects, AIC, BIC", [found.fit.as_dict()], "FitStatistics",
            "glance()",
        ),
    }  # fmt: skip
    if source.kind == "numbers":
        by = pair.ask.people.by[0]
        for name, rows, sas in (
            ("adjusted means", found.adjusted_means(by), "LSMeans"),
            ("differences", found.compare_means(by, reference=pair.ref.key), "Diffs"),
        ):
            shown = [
                {"visit": " ".join(str(v) for _, v in r.at) or "over all visits"}
                | _lean(r.as_dict())
                if source.visits is not None and pair.way.model is not None
                else _lean(r.as_dict())
                for r in rows
            ]
            what = f"{_capital(name)} of the model"
            tables[name] = (what, shown, sas, "emmeans::emmeans()")
    if found.covariance:
        rows_of = [one.as_dict() for one in found.covariance]
        tables["covariance"] = (
            "Covariance between the visits of a subject",
            rows_of,
            "R",
            "VarCorr()",
        )
    for name, (what, rows_, sas, r) in tables.items():
        table = board.tables.setdefault(
            name, {"what": what, "rows": [], "sas": sas, "r": r}
        )
        for one in rows_:
            whole = {**where, **{f"term_{k}" if k in where else k: v
                                 for k, v in one.items()}}  # fmt: skip
            if not any(_same_row(whole, other) for other in table["rows"]):
                table["rows"].append(whole)


def _lean(row: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in row.items() if k not in ("column", "at")}


def _without(text: str, visit: str) -> str:
    """``"Pain, week = 4"`` without its visit is ``"Pain"``."""
    rest = re.sub(r"(^|, )[^,=]* = $", "", text.removesuffix(visit))
    return rest.rstrip(", ")


def _scaled(value: float | None, scale: float) -> float | None:
    return None if value is None else float(value) * scale


# ---- below


def _below(ask: Any, board: Board, plan: Plan, homes: Homes) -> None:
    # Placebo of the women and Placebo of the men are one row, not two
    refs = list(dict.fromkeys(_other([pair]) for pair in plan.pairs))
    made = 0
    seen: set[tuple[Any, ...]] = set()
    for row in list(board.rows):
        source: Source | None = row.source
        if source is None:
            continue
        new: list[Row] = []
        timed = source.kind == "survival"
        home = homes.get(id(row), row)
        single = source.kind == "share" or not _under_heading(board.rows, row)
        deep = home.indent + (single and home is row)
        if timed:
            deep = min(r.indent for r in board.rows if r.block == row.block) + 1
        for key in refs:
            mine = [pair for pair in plan.pairs if _other([pair]) == key]
            rows = []
            for text in plan.texts:
                cells: dict[str, str] = {}
                name: Measure | None = None
                if (key, text, _told_by(row, text)) in seen:
                    continue
                for g, ref in mine:
                    found = _effect(ask, board, row, g, ref, text, plan)
                    if found is not None:
                        cells[_place(board, g)], name = found
                if name is None:
                    continue
                seen.add((key, text, _told_by(row, text)))
                what = _capital(_named(name, text))
                if not timed:
                    what += f" {'to' if name.sign == '/' else 'from'} {_other(mine)}"
                    if plan.title:
                        what += f", {plan.title[:1].lower()}{plan.title[1:]}"
                if said := _in_brackets(text, plan):
                    what += f" ({said})"
                line = f"{row.block}|{name.name}|{key}"
                rows.append(Row(what, cells, deep, "effect", row.block, line=line))
                plan.homes[(*_thing(source), key, _family(name.name))] = rows[-1]
            if rows and timed:
                head = f"Compared with {_other(mine)}"
                if plan.title:
                    head += f", {plan.title[:1].lower()}{plan.title[1:]}"
                rows.insert(0, Row(head, {}, deep - 1, "heading", row.block))
            if rows:
                plan.homes[(*_thing(source), key)] = rows[-1]
            new += rows
        if new:
            made += 1
            put_after(board, _end_of(board, row), new)
    if not made:
        raise InputError(_nothing_fits(board, plan.texts[0], plan))


def _place(board: Board, g: Group, word: str = ".compare()") -> str:
    """The column of a group."""
    for c in board.columns:
        if c.key == g.key:
            return g.key
    raise InputError(
        f'{word}: place="below" needs one column for each group. Leave place= out, '
        "or leave across= out."
    )


def _other(pairs: Pairs) -> str:
    g, ref = pairs[0]
    at = next(i for i in range(len(g.names)) if g.names[i] != ref.names[i])
    return ref.names[at]


def _end_of(board: Board, row: Row) -> Row:
    """The last row of the thing that ``row`` belongs to.

    Its other statistics count, and what an earlier step has put below them.
    """
    source: Source = row.source
    if source.kind == "survival":
        return next(r for r in reversed(board.rows) if r.block == row.block)
    end = row
    start = next(i for i, r in enumerate(board.rows) if r is row) + 1
    for r in board.rows[start:]:
        if r.block != row.block or r.kind == "heading":
            break
        if r.source is not None:
            its: Source = r.source
            whole = source.kind == "table" and its.column == source.column
            if not whole and _told(r) != _told(row):
                break
        elif source.kind == "share" and r.indent <= row.indent:
            break  # a line of the whole column, such as "Missing"
        end = r
    return end


def put_after(board: Board, row: Row, new: Sequence[Row]) -> None:
    at = next(i for i, r in enumerate(board.rows) if r is row) + 1
    board.rows[at:at] = new


# ---- p-values


@dataclass(frozen=True)
class Trial:
    """What a test gets."""

    ask: Any
    source: Source
    groups: Sequence[Group]
    values: Any
    plan: Plan
    pair: Pair | None

    def call(self, function: Effect, *args: Any, name: str, **own: Any) -> Answer:
        return _call(function, self.plan, name, *args, **own)

    def inside(self, levels: int) -> Any:
        """A table of counts for each stratum."""
        units, stratum, count_ = units_of(self.ask, self.source, self.groups).strata(
            self.plan.way.strata
        )
        found = units.counts(stratum, count_, levels)
        return [t for t in found if t.sum() > 0]


MARGINS = {"not_worse_by", "equal_within"}
MARGIN_WORDS = "not_worse_by= and equal_within="


def _of_interval(t: Trial) -> Answer | None:
    """The p-value that belongs to the interval.

    Only if somebody named the way it is made, and this way has a test.
    """
    plan = t.plan
    said = {**plan.heard, **plan.more}
    if t.pair is None or plan.method is not None:
        return None
    if plan.heard_method is None and not {*MARGINS, "test"} & {*said}:
        return None
    for name, at in _asked(plan, t.source):
        own = replace(plan, method=plan.heard_method, used=set(), refused=[])
        out = MEASURES[t.source.kind][name].make(replace(t.pair, plan=own, at=at))
        ways = {"method", f"method {name}", "test", *MARGINS}
        if out.p_value is not None and ways & own.used:
            plan.used |= own.used
            return out
    return None


def _asked(plan: Plan, source: Source) -> Iterator[tuple[str, float | None]]:
    """The measures that ``.compare()`` shows on this row, with their time."""
    for text in plan.texts:
        _, name, at = _pattern(text, source.kind, source.names)
        measure = MEASURES[source.kind].get(name)
        if measure is not None and (measure.beside or name) in (name, *source.names):
            yield name, at


def _t_test(t: Trial) -> Answer:
    from .stat import numbers

    if t.plan.way.strata:
        return _model_p(t)
    if len(t.groups) == 2:
        return t.call(numbers.t_test, *t.values, name="t test")
    return t.call(numbers.anova, t.values, name="t test")


def _anova(t: Trial) -> Answer:
    from .stat.numbers import anova

    return _model_p(t) if t.plan.way.strata else t.call(anova, t.values, name="anova")


def _wilcoxon(t: Trial) -> Answer:
    from .stat import ranks, strata

    if t.plan.way.strata:
        units, stratum, count_ = units_of(t.ask, t.source, t.groups).strata(
            t.plan.way.strata
        )
        if len(t.groups) == 2:
            a, b = units.group == 0, units.group == 1
            y = units.y
            return strata.van_elteren(y[a], y[b], stratum[a], stratum[b])
        values, place = np.unique(units.y, return_inverse=True)
        tables = replace(units, y=place.astype(float)).counts(
            stratum, count_, len(values)
        )
        out = strata.cmh(list(tables), kind="row means", scores="modridit")
        return out.with_(method="van Elteren test")
    if len(t.groups) == 2:
        how = t.plan.heard_method
        if isinstance(how, Mapping):
            how = how.get("median difference")
        own = {}
        measured = t.source.kind == "numbers"
        if measured and how == "exact" and t.plan.method is None:  # as the interval
            if "median difference" in dict(_asked(t.plan, t.source)):
                own = {"method": "exact"}
        return t.call(ranks.wilcoxon, *t.values, name="wilcoxon", **own)
    return t.call(ranks.kruskal_wallis, t.values, name="wilcoxon")


RANKS = ("wilcoxon", "kruskal-wallis")


def _ordered(t: Trial) -> Answer:
    """The test of the ranks, where the ranks are those of ordered categories."""
    column = t.source.column
    if column not in t.ask.levels:
        found = ", ".join(repr(text_of(v)) for v in t.ask.data.codes(column)[1][:4])
        raise InputError(
            f".p_values(): the Wilcoxon test ranks the categories of {column}, so it "
            "needs their order. Name them from the lowest to the highest: "
            f'levels={{"{column}": [{found}]}}.'
        )
    ranks = [np.repeat(np.arange(len(x)), x) for x in np.asarray(t.values, int)]
    return _wilcoxon(replace(t, values=[x.astype(float) for x in ranks]))


def _cmh(kind: str, name: str) -> Callable[[Trial], Answer]:
    def test(t: Trial) -> Answer:
        from .stat import strata

        tables = [np.asarray(t.values, float)]
        if t.plan.way.strata:
            levels = 2 if t.source.kind == "share" else len(t.source.levels)
            tables = t.inside(levels)
            if t.source.kind == "share":
                tables = [x[:, ::-1] for x in tables]
        whole = np.sum(tables, axis=0)
        tables = [x[:, whole.sum(axis=0) > 0] for x in tables]
        out = t.call(strata.cmh, tables, name=name, kind=kind)
        if not t.plan.way.strata:
            return out.with_(method=f"{name.capitalize()} test (one stratum)")
        return out

    return test


def _of_table(name: str) -> Callable[[Trial], Answer]:
    def test(t: Trial) -> Answer:
        from .stat import shares

        return t.call(getattr(shares, name), t.values, name=name.replace("_", "-"))

    return test


def _chi_square(t: Trial) -> Answer:
    if t.plan.way.strata:
        return _cmh("any difference", "chi-square")(t)
    return _of_table("chi_square")(t)


def _fisher(t: Trial) -> Answer:
    if not t.plan.way.strata:
        return _of_table("fisher")(t)
    from .stat.strata import common_odds_ratio

    if t.pair is None or t.source.kind != "share":
        raise InputError(
            ".p_values(): an exact test inside strata needs two groups, and yes or no."
        )
    return common_odds_ratio(*t.pair.tables(), method="exact")


def _trend(t: Trial) -> Answer:
    from .stat.shares import cochran_armitage

    if t.plan.way.strata:
        return _cmh("correlation", "trend")(t)
    x = np.asarray(t.values)
    if x.shape[1] != 2:
        raise InputError(
            ".p_values(): the trend test needs yes or no. For more levels write "
            "'row means'."
        )
    out = t.call(cochran_armitage, x[:, 0], x.sum(axis=1), name="trend")
    if (scores := {**t.plan.heard, **t.plan.more}.get("scores")) is None:
        return out
    return out.with_(
        method=f"{out.method} with the scores {', '.join(f'{s:g}' for s in scores)}"
    )


def _log_rank(kind: str) -> Callable[[Trial], Answer]:
    def test(t: Trial) -> Answer:
        from .stat.survival import log_rank

        if kind == "fleming-harrington" and not {"rho", "gamma"} & {*t.plan.more}:
            raise InputError(
                f".p_values(): the test {kind!r} needs rho= and gamma=. rho=0, gamma=1 "
                "looks at late differences, rho=1, gamma=0 at early ones."
            )
        units, stratum, _ = units_of(t.ask, t.source, t.groups).strata(
            t.plan.way.strata
        )
        events, there = np.bincount(units.group, units.y), np.bincount(units.group)
        if len(there) < len(t.groups) or not there.all() or not events.any():
            return Answer("test", p_value=NAN, method=NO_TEST)
        return t.call(
            log_rank, t.source.time[units.rows], units.y, units.group, name=kind,
            strata=stratum if t.plan.way.strata else None,
            **({} if kind == "log-rank" else {"method": kind}),
        )  # fmt: skip

    return test


def _wald(t: Trial) -> Answer:
    if t.pair is None:
        raise InputError(".p_values('wald') belongs behind .compare().")
    out = _hazard_ratio(t.pair)
    if "test" in {**t.plan.heard, **t.plan.more}:
        return out  # it may be the score test, and its own name says so
    return out.with_(method=f"Wald test, {_cox_name(t.pair)}")


def _cox_name(pair: Pair) -> str:
    return "Cox model, stratified" if pair.way.strata else "Cox model"


def _rate_test(t: Trial) -> Answer:
    from .stat.rates import rate_ratio

    if t.pair is None:
        raise InputError(".p_values(): rates need .compare() first.")
    a, b = t.values
    return rate_ratio([a[0], b[0]], [a[1], b[1]], method="exact")


def _model_p(t: Trial) -> Answer:
    """The p-value of the effect that the model gives."""
    if t.source.kind == "table":
        raise InputError(
            f".p_values(): adjust= needs yes or no, and {t.source.column} has "
            "more levels. Use strata=."
        )
    if t.pair is not None:
        out = t.pair.modelled(logs=_on_logs(t.plan, t.source))
        return out if out.method else out.with_(method=NO_TEST)
    way, by = t.plan.way, t.ask.people.by[0]
    if way.model is not None:
        raise InputError(".p_values(): write .compare(...) first for ts.mmrm().")
    there = [g for g in t.groups if t.source.rows is None or t.source.rows(g).any()]
    if len(there) < 2:
        return Answer("test", p_value=NAN, method=NO_TEST)
    found = fit(t.ask, t.source, there, there[0], way)
    test = next(x for x in found.tests if x.column == by)
    name = _model_name(found, Pair(t.ask, t.source, there[1], there[0], t.plan))
    return Answer(
        "test", statistic=test.statistic, df=test.df, df2=test.df2,
        p_value=test.p_value, method=f"{name}, {test.method}",
    )  # fmt: skip


def _on_logs(plan: Plan, source: Source) -> bool:
    """Does the test take logarithms?

    As the ratio of geometric means does, or if the geometric mean is the only middle
    that the table shows.
    """
    if source.kind != "numbers":
        return False
    if asked := {name for name, _ in _asked(plan, source)}:
        return asked - {"median difference"} == {"mean ratio"}
    names = source.names
    return "geometric mean" in names and "mean" not in names


def _log_t_test(t: Trial) -> Answer:
    from .stat import numbers

    if len(t.groups) == 2:
        return t.call(numbers.geometric_mean_ratio, *t.values, name="t test")
    if any(np.min(v, initial=1) <= 0 for v in t.values):
        return Answer("test", p_value=NAN, method=NO_TEST)
    out = t.call(numbers.anova, [np.log(v) for v in t.values], name="t test")
    return out.with_(method=f"{out.method} on the log scale")


TESTS: dict[str, dict[str, Callable[[Trial], Answer]]] = {
    "numbers": {
        "t test": _t_test,
        "anova": _anova,
        "wilcoxon": _wilcoxon,
        "kruskal-wallis": _wilcoxon,
    },
    "table": {
        "chi-square": _chi_square,
        "fisher": _fisher,
        "trend": _trend,
        "row means": _cmh("row means", "row means"),
        "wilcoxon": _ordered,
        "kruskal-wallis": _ordered,
    },
    "survival": {
        "log-rank": _log_rank("log-rank"),
        "wilcoxon": _log_rank("wilcoxon"),
        "tarone-ware": _log_rank("tarone-ware"),
        "peto": _log_rank("peto"),
        "fleming-harrington": _log_rank("fleming-harrington"),
        "wald": _wald,
    },
    "rate": {"exact": _rate_test},
}
"""The first one is taken if nothing is written."""


@dataclass
class Tested:
    """One p-value, before it prints."""

    row: Row
    source: Source
    group: Group | None
    ref: Group | None
    answer: Answer
    corrected: float | None = None
    family: str = ""
    """``"means"`` or ``"medians"``, if the column has a p-value for both."""
    at: tuple[Row, str] | None = None
    """The cell of the p-value."""

    @property
    def value(self) -> float | None:
        """The p-value that prints."""
        return self.answer.p_value if self.corrected is None else self.corrected


def _asked_tests(
    board: Board, options: Mapping[str, Any]
) -> tuple[Any, Any, Any, dict[str, Any]]:
    """The tests, ``correct_for=``, ``family=``, and the other words of a test."""
    said = {k: v for k, v in options.items() if k not in OWN_WORDS}
    tests = said.pop("tests")
    correct = said.pop("correct_for", None)
    family = said.pop("family", None)
    if "correct" in said:
        raise InputError('.p_values(): write correct_for="holm", family="groups".')
    _check_correction(correct, family)
    _check_tests(board, tests)
    return _of_numbers(board, tests), correct, family, said


OWN_WORDS = ("stars", "letters", "statistic", "mark_tests", "place")
"""What ``.p_values()`` says about the look, not about a test."""


def _of_numbers(board: Board, tests: Any) -> Any:
    """``"wilcoxon"`` for a table with numbers does not mean its categories."""
    sources = [row.source for row in board.rows if row.source is not None]
    numbers = {s.column: tests for s in sources if s.kind == "numbers"}
    ranks = isinstance(tests, str) and tests in RANKS
    return numbers if ranks and numbers else tests


def _p_of_effects(
    ask: Any, board: Board, plan: Plan, options: Mapping[str, Any]
) -> Callable[..., tuple[float | None, str]]:
    """The p-value for the stars of each effect: the one that ``.p_values()`` prints."""
    tests, correct, family, said = _asked_tests(board, options)
    own = _with_own(ask, plan, said)
    done = _tests_of_pairs(ask, board, tests, own, correct in OF_GROUPS)
    _correct(ask, done, correct, family, own)
    known = {
        (_thing(t.source), t.group.key, t.ref.key, t.family): t
        for t in done
        if t.group is not None and t.ref is not None
    }

    def p_of(
        source: Source, g: Group, ref: Group, measure: str
    ) -> tuple[float | None, str]:
        key = (_thing(source), g.key, ref.key)
        one = known.get((*key, _family(measure))) or known.get((*key, ""))
        if one is not None:
            return one.value, one.answer.method or ""
        if correct is not None:
            raise InputError(
                f".compare(): {_name(ask, source)} has one corrected p-value for all "
                f"its categories, so {STARS} does not fit each of them. Leave {STARS} "
                "out and write .p_values(stars=True)."
            )
        answer = _test(ask, source, [g, ref], ref, tests, own)
        return (None, "") if answer is None else (answer.p_value, answer.method or "")

    return p_of


def _family(measure: str) -> str:
    """Which p-value belongs to an effect."""
    return "medians" if measure == "median difference" else "means"


def _families(
    board: Board, row: Row, tests: Any, plan: Plan, of_means: bool
) -> dict[str, Row]:
    """The p-values of a column of numbers, and the row where each one stands.

    A difference of means and one of medians have a test each, beside its effect.
    """
    source: Source = row.source
    asked = tests.get(source.column) if isinstance(tests, Mapping) else tests
    model = plan.modelled or plan.way.strata or source.weighted is not None
    if source.kind != "numbers" or asked is not None or model or of_means:
        return {"": row}
    rows: dict[str, Row] = {}
    for one in board.rows:
        if one.kind != "heading" and one.source is not None and plan.pairs:
            if _told(one) == _told(row):
                for name, _ in _asked(plan, one.source):
                    rows.setdefault(_family(name), one)
    return rows if len(rows) > 1 else {"": row}


def _tests_of_pairs(
    ask: Any, board: Board, tests: Any, plan: Plan, of_means: bool = False
) -> list[Tested]:
    return [
        one
        for g, ref in plan.pairs
        for one in _tests_of(ask, board, [g, ref], ref, tests, plan, of_means)
    ]


def _p_values(
    ask: Any, board: Board, options: Mapping[str, Any], plans: Sequence[Plan],
    show: bool = True,
) -> None:  # fmt: skip
    """``show=False``: only the notes and ``.tables``, for stars behind an effect."""
    if ask.name == "crosstab" and not ask.people.by:
        from ._crosstab import p_of_table

        return p_of_table(ask, board, options)
    tests, correct, family, said = _asked_tests(board, options)
    letters, statistic = options.get("letters"), options.get("statistic") or False
    if not isinstance(statistic, bool):
        raise InputError(
            f".p_values(): statistic= is True or False, not {statistic!r}. To choose "
            'the test write .p_values("anova").'
        )
    marks = options.get("mark_tests") or False
    if not isinstance(marks, bool):
        raise InputError(f".p_values(): mark_tests= is True or False, not {marks!r}.")
    place = options.get("place")
    if place is not None:
        one_of(place, ("beside", "below"), "place")
        if place == "beside" and any(one.place == "below" for one in plans):
            raise InputError(
                ".p_values(): the comparison stands below the rows, and so does its "
                'p-value. Leave place= out, or write place="beside" in .compare().'
            )
    cell = read("p")
    board.p_cell = cell.with_stars() if options.get("stars") else cell
    every: list[Tested] = []
    single = [g for g in ask.groups if g.kind == SINGLE]
    _need_two(ask, single, ".p_values()")
    used: dict[str, list[str]] = {}
    mine: list[Plan | None] = [_with_own(ask, one, said) for one in plans]
    told = {one.way.text(str) for one in plans}
    for plan in mine or [None]:
        if plan is None:
            for_model = _for_model(said)
            way, method = _way(ask, said, ".p_values()")
            said = {k: v for k, v in said.items() if v is not None}
            plan = Plan([], way, "beside", [], None, method, said, for_model=for_model)
            if correct == "tukey":
                raise InputError(
                    '.p_values(): "tukey" is for comparisons of groups. Add '
                    '.compare("all pairs") first.'
                )
            if correct is not None and family != "rows":
                raise InputError(
                    ".p_values(): without .compare() there is one p-value in each row. "
                    'Write family="rows".'
                )
            _need_apart(single)
            done = [*_tests_of(ask, board, single, None, tests, plan)]
        else:
            _check_margin(board, plan, ".p_values()")
            done = _tests_of_pairs(ask, board, tests, plan, correct in OF_GROUPS)
        plan = plan if place is None else replace(plan, place=place)
        if letters is not None and (plan.modelled or plan.way.strata):
            raise InputError(
                ".p_values(): letters= compares the means as they stand in the table. "
                "Leave out adjust= and strata=, or write correct_for= behind "
                '.compare("all pairs").'
            )
        every += done
        if not done and isinstance(tests, Mapping) and False in tests.values():
            continue  # the user switched off what could be tested
        if not done:
            text = ".p_values(): this table has nothing that can be tested."
            if others := next((r.others for r in board.rows if r.others), None):
                text = (
                    ".p_values(): the values stand beside each other. Name the one to "
                    f"compare and test: .compare(of={[*others][-1]!r}).p_values()."
                )
            raise InputError(text)
        if statistic:
            _check_statistic(done)
        for one in done:
            _note_shown(ask, board, one.source)
        if len(ask.people.by) > 1 and not plan.pairs:
            board.note(f"p-value: overall comparison of all {len(single)} groups.")
        check_used(plan, ".p_values()")
        _check_model_words(board, plan, ".p_values()")
        used.clear()
        _correct(ask, done, correct, family, plan)
        _write_p(ask, board, done, plan, used, correct, show, statistic)
        if plan.way.strata and not plan.modelled:
            for one in done:
                _note_strata(ask, board, one.source, plan, () if plan.pairs else single)
        if any(one.source.kind == "rate" for one in done) and plan.texts:
            if "Exact Poisson test" in used and not _exact_rates(plan):
                near = board.ours("p = 0.05")
                board.note(
                    "The test of the rates is exact but the interval is not; near "
                    f"{near} they may disagree."
                )
        tested = {n for method, own in used.items() if method != NO_TEST for n in own}
        several = len({*used} - {NO_TEST}) > 1
        for method, names in used.items():
            whole = method
            if method == NO_TEST and {*names} <= tested:
                continue  # "NE" in the cell says it, the others have a test
            what = f" for {_some_names(names)}" if several or method == NO_TEST else ""
            if len(mine) > 1 and plan.title:
                what += f" ({plan.title[:1].lower()}{plan.title[1:]})"
            how = plan.way.text(lambda c: _label_of(ask, c))
            how = "" if plan.way.text(str) in told or method == NO_TEST else how
            if "stratified by" in how:
                method = method.removeprefix("stratified ")
            how = f", {how}" if how else ""
            own = [x.at for x in done if (x.answer.method or "") in (method, whole)]
            if marks and several and method != NO_TEST and all(own):
                for at in filter(None, own):
                    at[0].marks[at[1]] = f"{board.ours(_capital(method))}{how}."
                continue
            board.note(f"p-value: {board.ours(name_in_note(method))}{how}{what}.")
    if not every:
        return
    if correct is not None:
        board.note(_correction_note(correct, family))
    if letters is not None:
        _need_apart(single)
        _letters(ask, board, letters, every, single)


def _check_statistic(done: Sequence[Tested]) -> None:
    tests = [one.answer for one in done if one.answer.method != NO_TEST]
    if tests and all(one.statistic is None for one in tests):
        name = name_in_note(tests[0].method or "test")
        raise InputError(
            f".p_values(): the {name} has no test statistic. Leave statistic= out, or "
            "choose another test."
        )


def _some_names(names: Sequence[str]) -> str:
    own = [*dict.fromkeys(names)]
    if len(own) > 5:
        return f"{', '.join(own[:4])} and {len(own) - 4} more rows"
    return listed(own)


def _need_apart(groups: Sequence[Group]) -> None:
    for a, b in combinations(groups, 2):
        if _overlap(a, b):
            raise InputError(
                f".p_values(): {a.key!r} and {b.key!r} share subjects, so "
                "no test here can compare them. If each subject is in both, "
                "put its two values side by side: "
                "ts.stat.t_test(x, y, paired=True)."
            )


_PLAIN = re.compile(
    r"(Analysis|Chi|Design|Exact|Folded|One|Paired|Row|Score|Sign|Two)\b"
)
"""How the name of a test starts if not with the name of a person."""


def name_in_note(method: str) -> str:
    """``"chi-square test"`` for ``"Chi-square test"``, but ``"Welch t test"``."""
    if _PLAIN.match(method) is None:
        return method
    return method[0].lower() + method[1:]


def _exact_rates(plan: Plan) -> bool:
    """Is the interval of the rates exact too?"""
    how = plan.heard_method
    how = how.get("rate ratio") if isinstance(how, Mapping) else how
    return str(how).startswith("exact")


def _note_shown(ask: Any, board: Board, source: Source) -> None:
    """A test does not know the values that ``levels=`` leaves out."""
    if source.kind != "table" or source.rows is None or not len(source.levels):
        return
    rows = np.any([source.rows(g) for g in ask.groups], axis=0)
    if (rows & ~np.any([*source.levels], axis=0)).any():
        board.note(f"{_name(ask, source)}: the test includes only the values shown.")


def _with_own(ask: Any, plan: Plan, said: Mapping[str, Any]) -> Plan:
    """The comparison, with what ``.p_values()`` says in another way."""
    own = {k: v for k, v in said.items() if v is not None}
    old = plan.way
    base: dict[str, Any] = {
        "strata": list(old.strata), "adjust": list(old.adjust), "model": old.model,
        "use": USE[0] if old.everybody else USE[1], "weights": old.weights,
        "confidence": old.confidence,
    }  # fmt: skip
    words = {k: own.pop(k) for k in (*base, "method") if k in own}
    way, method = _way(ask, {**base, **words}, ".p_values()")
    way = replace(way, ties=own.get("ties", old.ties))
    return replace(
        plan, way=way, method=method, more=own, used=set(), refused=[],
        heard=plan.more, heard_method=plan.method, for_model=_for_model(said),
    )  # fmt: skip


def _check_tests(board: Board, tests: Any) -> None:
    known = list(dict.fromkeys(t for k in TESTS.values() for t in k))
    named = tests.values() if isinstance(tests, Mapping) else [tests]
    for one in named:
        if one is False and isinstance(tests, Mapping):
            continue  # no p-value for this column
        if one is not None and one not in known and not callable(one):
            raise InputError(
                f".p_values(): there is no test {one!r}. "
                + nearest(str(one), known, "Write one of")
            )
        fits = {k for k, own in TESTS.items() if one in own}
        have = {r.source.kind for r in board.rows if r.source is not None}
        if one in RANKS and have == {"share"}:
            fits = {"numbers"}
        have = {"table" if k == "share" else k for k in have}
        if fits and not isinstance(tests, Mapping) and not have & fits:
            if not have:
                raise InputError(
                    f".p_values(): no row of this table can have the {one!r} test. "
                    "Rows of numbers, categories or flags can."
                )
            other = [t for k in have for t in TESTS.get(k, ()) if t != one]
            hint = (
                "It compares numbers or ordered categories. For a percentage write "
                "'chi-square' or 'fisher'."
                if one in RANKS
                else nearest(one, other, "What fits")
            )
            raise InputError(f".p_values(): {one!r} does not fit this table. {hint}")
    if isinstance(tests, Mapping):
        columns = {r.source.column for r in board.rows if r.source is not None}
        for name in tests:
            if name not in columns:
                raise InputError(
                    f".p_values(): the table has no column {name!r}. "
                    + nearest(name, [c for c in columns if c], "The columns are")
                )


def _tests_of(
    ask: Any,
    board: Board,
    groups: Sequence[Group],
    ref: Group | None,
    tests: Any,
    plan: Plan,
    of_means: bool = False,
) -> Iterator[Tested]:
    """The tests of one column: each thing of the table once."""
    seen: set[tuple[Any, ...]] = set()
    for row in board.rows:
        source: Source | None = row.source
        if source is None or not _wanted(plan, source):
            continue
        thing = (source.kind == "share", source.column, source.within, source.level)
        if source.kind == "share" and (None, source.column, source.within) in seen:
            continue  # the heading of this column already has the test of all levels
        if thing in seen:
            continue
        group = None if ref is None else groups[0]
        for family, home in _families(board, row, tests, plan, of_means).items():
            answer = _test(ask, source, groups, ref, tests, plan, family)
            if answer is None:
                continue
            seen.add(thing)
            if source.kind == "table":
                seen.add((None, source.column, source.within))
            yield Tested(home, source, group, ref, answer, family=family)


def _name(ask: Any, source: Source) -> str:
    """How the thing prints in the table."""
    if source.label:
        return source.label
    columns = ask.options.get("columns")
    if isinstance(columns, Mapping) and isinstance(columns.get(source.column), str):
        return str(columns[source.column])
    return _label_of(ask, str(source.column))


def _test(
    ask: Any,
    source: Source,
    groups: Sequence[Group],
    ref: Group | None,
    tests: Any,
    plan: Plan,
    family: str = "",
) -> Answer | None:
    asked = tests.get(source.column) if isinstance(tests, Mapping) else tests
    kind = "table" if source.kind in ("share", "table") else source.kind
    if kind not in TESTS or asked is False:
        return None
    if kind == "rate" and (plan.way.strata or plan.modelled):
        raise InputError(
            ".p_values(): rates cannot be adjusted here. Use ts.stat.count_model()."
        )
    if asked is not None and not callable(asked) and asked not in TESTS[kind]:
        if isinstance(tests, Mapping):
            raise InputError(
                f".p_values(): {asked!r} does not fit {source.column}. "
                + nearest(asked, TESTS[kind], "What fits")
            )
        asked = None
    if source.kind == "share" and asked in RANKS:
        if isinstance(tests, Mapping) and source.level is None:
            raise InputError(
                f".p_values(): {asked!r} ranks ordered categories, and {source.column} "
                "is only yes or no. Leave it out: the chi-square test fits."
            )
        asked = None
    if len(source.levels) and np.sum(source.levels, axis=0).max(initial=0) > 1:
        note = f"{_name(ask, source)}: not tested, because its rows share subjects."
        return Answer("test", p_value=NAN, method=NO_TEST, note=note)
    if source.weighted is not None:
        out, used = source.weighted.test(asked, groups, source.names, plan.method)
        plan.used |= {"method"} if used else set()
        return out
    values = [source.of(g) for g in groups]
    if ref is None:  # as SAS, which knows only the groups that are in the data
        there = [_has(source, g, v) for g, v in zip(groups, values, strict=True)]
        if 1 < sum(there) < len(there):
            kept = [g for g, has in zip(groups, there, strict=True) if has]
            gone = [g for g, has in zip(groups, there, strict=True) if not has]
            note = _left_out(_name(ask, source), gone)
            found = _test(ask, source, kept, None, tests, plan, family)
            return found and found.with_(
                note=" ".join(filter(None, [note, found.note]))
            )
    pair = None if ref is None else Pair(ask, source, groups[0], ref, plan)
    trial = Trial(ask, source, groups, values, plan, pair)
    margin = MARGINS & {*plan.heard, *plan.more}
    if margin and asked is None and kind == "table" and not plan.modelled:
        if source.kind == "table":
            return None  # a margin is for yes or no: each line has its own test
        if (own := _of_interval(trial)) is not None:
            return own
    if margin and asked is None and source.kind == "numbers":
        if (own := _of_interval(trial)) is not None:
            return own
    if kind == "table":
        if source.kind == "share":
            values = [[n, out_of - n] for n, out_of in values]
        table = np.asarray(values, float)
        table = table[:, table.sum(axis=0) > 0]
        if table.shape[1] < 2 or (table.sum(axis=1) == 0).any():
            return Answer("test", p_value=NAN, method=NO_TEST)
        trial = replace(trial, values=table if asked != "row means" else values)
    elif kind == "numbers" and plan.way.model is None:
        if any(len(v) < (2 if len(values) == 2 else 1) for v in values):
            return Answer("test", p_value=NAN, method=NO_TEST)
    if callable(asked):
        out = asked(trial.values)
        if isinstance(out, Answer):
            return out
        try:
            p = float(out)
        except (TypeError, ValueError):
            p = -1.0
        if -1e-9 <= p <= 1 + 1e-9:  # a sum of probabilities may miss by rounding
            p = min(max(p, 0.0), 1.0)
        elif p == p:
            raise InputError(
                f".p_values(): {_own_name(asked)} returned {out!r} for "
                f"{_name(ask, source)}. Return the p-value, a number between 0 and 1. "
                "Many tests return more than that: write test(...).pvalue."
            )
        return Answer("test", p_value=p, method=_own_name(asked))
    if asked is None and plan.modelled:
        return _model_p(trial)
    if plan.modelled and asked != "wald":
        raise InputError(
            f".p_values(): {asked!r} cannot be adjusted. Leave the test out: the "
            "p-value then comes from the model."
        )
    if asked is None and source.kind not in ("numbers", "table"):
        if (own := _of_interval(trial)) is not None:
            return own
    only = "median" in source.names and "mean" not in source.names
    logs = _on_logs(plan, source)  # .compare() decides before the median
    if asked is None and logs and (plan.pairs or not only):
        return _model_p(trial) if plan.way.strata else _log_t_test(trial)
    if kind == "numbers" and plan.pairs:  # the measure decides before the row
        measures = {name for name, _ in _asked(plan, source)}
        if family == "medians" or measures == {"median difference"}:
            only = True
        elif measures:
            only = False
    test = asked or (
        "wilcoxon" if kind == "numbers" and only else next(iter(TESTS[kind]))
    )
    return TESTS[kind][test](trial)


def _has(source: Source, g: Group, value: Any) -> bool:
    """Is there anything to test in this group?"""
    if source.kind == "numbers":
        return len(value) > 0
    if source.kind == "survival":
        return source.rows is None or bool(source.rows(g).any())
    return bool(value[1] if source.kind == "share" else np.sum(value))


def _left_out(name: str, gone: Sequence[Group]) -> str:
    keys = listed([g.key for g in gone])
    if not any(g.count for g in gone):
        return f"Excluded from the tests (no subjects): {keys}."
    return f"{name}: excluded from the test (no values): {keys}."


def _own_name(function: Any) -> str:
    name = str(getattr(function, "__name__", "user-defined test")).replace("_", " ")
    return "user-defined test" if name == "<lambda>" else name


# ---- more than one test


OF_GROUPS = ("dunnett", "tukey")
"""Corrections for the differences of means."""
FAMILIES = ("groups", "rows", "all")
CORRECTIONS = (
    "bonferroni", "holm", "hochberg", "hommel", "sidak", "fdr", "by", "dunnett",
    "tukey",
)  # fmt: skip
_CORRECTION_NAMES = {
    "fdr": "Benjamini-Hochberg false discovery rate",
    "by": "Benjamini-Yekutieli false discovery rate",
}


def _check_correction(correct: Any, family: Any) -> None:
    if correct is None:
        if family is not None:
            raise InputError('family= needs correct_for=, for example "holm".')
        return
    one_of(correct, CORRECTIONS, "correct_for")
    if correct in ("dunnett", "tukey"):
        if family not in (None, "groups"):
            raise InputError(f'correct_for="{correct}" is for groups: family="groups".')
        return
    if family is None:
        raise InputError(
            f'.p_values(correct_for="{correct}"): say which p-values belong together: '
            'family="groups" for the groups in one row, "rows" for the rows of one '
            'comparison, or "all".'
        )
    one_of(family, FAMILIES, "family")


def _correct(
    ask: Any, done: Sequence[Tested], correct: str | None, family: str | None,
    plan: Plan,
) -> None:  # fmt: skip
    if correct is None:
        return
    if correct in OF_GROUPS:
        _correct_means(ask, done, correct, plan)
        return
    from .stat.multiple import adjust_p

    parts: dict[Any, list[Tested]] = {}
    for one in done:
        pair = (one.group and one.group.key, one.ref and one.ref.key)
        own = (*_thing(one.source), one.family)
        key = {"groups": own, "rows": pair}.get(str(family))
        parts.setdefault(key, []).append(one)
    for many in parts.values():
        fixed = adjust_p([t.answer.p_value for t in many], correct)
        for one, p in zip(many, fixed, strict=True):
            one.corrected = p


OF_MEANS = re.compile(
    "t test|analysis of (co)?variance|linear model|" + NO_TEST, re.IGNORECASE
)
"""The names of tests that Dunnett and Tukey correct."""


def _correct_means(
    ask: Any, done: Sequence[Tested], correct: str, plan: Plan
) -> None:  # fmt: skip
    """Dunnett or Tukey, of the means or of the adjusted means of a linear model."""
    instead = 'write correct_for="holm", family="groups".'
    parts: dict[Any, list[Tested]] = {}
    for one in done:
        test = one.answer.method or ""
        if one.source.kind != "numbers" or not OF_MEANS.search(test):
            raise InputError(
                f'correct_for="{correct}" is for means: t tests, or a linear model '
                f"with adjust= or strata=. For others, such as {test}, {instead}"
            )
        parts.setdefault(_thing(one.source), []).append(one)
    for many in parts.values():
        groups = {g.key: g for t in many for g in (t.group, t.ref) if g is not None}
        for a, b in combinations(groups.values(), 2):
            if _overlap(a, b):
                raise InputError(
                    f'correct_for="{correct}": {a.key!r} and {b.key!r} share '
                    f"subjects, and it needs separate groups. Leave out pool=, or "
                    f"{instead}"
                )
        refs = [*{t.ref.key: None for t in many if t.ref is not None}]
        if MARGINS & {*plan.heard, *plan.more}:
            raise InputError(
                f'correct_for="{correct}" tests for a difference, not against a '
                f"margin. For {MARGIN_WORDS}, {instead}"
            )
        if correct == "dunnett" and len(refs) != 1:
            if len(ask.people.by) > 1:
                raise InputError(
                    f'correct_for="dunnett" needs one column in by=. With two, '
                    f"{instead}"
                )
            raise InputError(
                'correct_for="dunnett" compares all groups with one. For all '
                'pairs write "tukey".'
            )
        if plan.modelled or plan.way.strata:
            p = _p_of_model(ask, many, correct, plan)
        else:
            p = _p_of_samples(many, correct, groups, refs[0])
        for one in many:
            assert one.group is not None and one.ref is not None
            one.corrected = p.get(frozenset((one.group.key, one.ref.key)), NAN)


def _p_of_samples(
    many: Sequence[Tested], correct: str, groups: Mapping[str, Group], ref: str
) -> dict[frozenset[str], float]:
    from .stat import multiple

    samples = {k: np.asarray(many[0].source.of(g)) for k, g in groups.items()}
    if any("on the log scale" in (t.answer.method or "") for t in many):
        if any((v <= 0).any() for v in samples.values()):
            return {}
        samples = {k: np.log(v) for k, v in samples.items()}
    if correct == "dunnett":
        found = multiple.dunnett(samples, ref)
    else:
        found = multiple.tukey(samples)
    for one in many:
        one.answer = one.answer.with_(method=found[0].method)
    return {
        frozenset((a.more["group"], a.more["reference"])): a.p_value
        for a in found
        if a.p_value is not None
    }


def _p_of_model(
    ask: Any, many: Sequence[Tested], correct: str, plan: Plan
) -> dict[frozenset[str], float]:
    from .stat import multiple

    pairs = [Pair(ask, t.source, t.group, t.ref, plan) for t in many
             if t.group is not None and t.ref is not None]  # fmt: skip
    pairs = [pair for pair in pairs if pair.possible]
    if not pairs:
        return {}
    if len({tuple(g.key for g in pair.inside()) for pair in pairs}) > 1:
        raise InputError(
            f'correct_for="{correct}" needs one model with all groups, and here each '
            'pair has its own. Write use="all groups" without a second column in by=, '
            'or correct_for="holm", family="groups".'
        )
    by, ref = ask.people.by[0], pairs[0].ref.key
    model = pairs[0].fitted(_on_logs(plan, pairs[0].source))
    levels = [key for pair in pairs for key in (pair.g.key, pair.ref.key)]
    if correct == "tukey":
        return multiple.pairs_of_model(model, by, levels)
    found = multiple.of_model(model, by, ref, levels)
    return {frozenset((key, ref)): p for key, p in found.items()}


def _correction_note(correct: str, family: str | None) -> str:
    if correct in ("dunnett", "tukey"):
        return (
            "p-values are adjusted for multiple comparisons of the groups "
            f"({correct.capitalize()}). Intervals are not adjusted."
        )
    whom = {
        "groups": "the groups in each row", "rows": "the rows of each comparison",
        "all": "all p-values in the table",
    }[str(family)]  # fmt: skip
    how = _CORRECTION_NAMES.get(correct, correct.capitalize())
    return (
        f"p-values are adjusted for multiple testing across {whom} ({how}). Intervals "
        "are not adjusted."
    )


# ---- letters behind the means

LETTERS = ("tukey", *(name for name in CORRECTIONS if name not in ("dunnett", "tukey")))
LEVEL = 0.05
"""Groups with a smaller p-value differ, and share no letter."""


def _letters(
    ask: Any, board: Board, how: Any, done: Sequence[Tested], groups: Sequence[Group]
) -> None:
    """Put letters behind the means: groups that share one do not differ."""
    from .stat.multiple import shared_letters

    one_of(how, LETTERS, ".p_values(): letters")
    tests = {
        _thing(one.source): one.answer.method or ""
        for one in done
        if one.family != "medians"
    }
    wrong, found = "", False
    for row in board.rows:
        source: Source | None = row.source
        if source is None or source.kind != "numbers" or row.kind == "heading":
            continue
        if not {"mean", "geometric mean"} & {*source.names}:
            continue
        if source.weighted is not None:
            raise InputError(".p_values(): letters= does not work with weights.")
        if (test := tests.pop(_thing(source), None)) is None:
            continue  # not compared, or the letters stand in the row above
        if not OF_MEANS.search(test):
            wrong = test
            text = "its test does not compare means"
            board.note(f"{_name(ask, source)}: no letters, because {text}.")
            continue
        found = True
        means, pairs = _means_of_pairs(source, groups, how)
        if not pairs or any(math.isnan(p) for p in pairs.values()):
            text = "the differences cannot be tested"
            board.note(f"{_name(ask, source)}: no letters, because {text}.")
            continue
        order = sorted(means, key=lambda key: -means[key])
        differ = [frozenset(pair) for pair, p in pairs.items() if p < LEVEL]
        for key, text in shared_letters(order, differ).items():
            if key in row.cells:
                row.cells[key] += f"{RAISED}{text}"
        _record_letters(board, source, pairs, how)
    if not found:
        why = f"and the {wrong} does not" if wrong else "and this table shows none"
        raise InputError(
            f".p_values(): letters= compares means, {why}. Leave letters= out, or show "
            f'means: .stats("mean (sd)").p_values("anova", letters="{how}").'
        )
    name = _CORRECTION_NAMES.get(how, how.capitalize())
    name = "Tukey test" if how == "tukey" else f"t tests with a common variance, {name}"
    board.note(
        "Letters: groups in a row that share a letter do not differ significantly in "
        f"their means ({name}, 5% level)."
    )


def _means_of_pairs(
    source: Source, groups: Sequence[Group], how: str
) -> tuple[dict[str, float], dict[tuple[str, str], float]]:
    """The mean of each group that has values, and the p-value of each pair."""
    from .stat.multiple import pooled_pairs

    values = {g.key: np.asarray(source.of(g), float) for g in groups}
    values = {key: x for key, x in values.items() if len(x)}
    if "mean" not in source.names:  # geometric means
        if any((x <= 0).any() for x in values.values()):
            return {}, {}
        values = {key: np.log(x) for key, x in values.items()}
    if len(values) < 2:
        return {}, {}
    return {key: float(x.mean()) for key, x in values.items()}, {
        (a.more["group"], a.more["reference"]): NAN if a.p_value is None else a.p_value
        for a in pooled_pairs(values, how)
    }


def _record_letters(
    board: Board, source: Source, pairs: Mapping[tuple[str, str], float], how: str
) -> None:
    table = board.tables.setdefault(
        "letters", {"what": "The comparisons behind the letters", "rows": []}
    )
    table["rows"] += [
        {
            "column": source.column, "within": source.within, "group": group,
            "reference": reference, "method": how, "p_value": p,
        }
        for (group, reference), p in pairs.items()
    ]  # fmt: skip


# ---- where a p-value stands


def _write_p(
    ask: Any, board: Board, done: Sequence[Tested], plan: Plan,
    used: dict[str, list[str]], correct: str | None, show: bool,
    statistic: bool = False,
) -> None:  # fmt: skip
    rows: dict[tuple[Any, ...], Row] = {}
    few: list[str] = []
    for one in done:
        source, answer = one.source, one.answer
        name = _name(ask, source) + f" ({one.family})" * bool(one.family)
        used.setdefault(answer.method or "", []).append(name)
        if _few(answer):
            few.append(source.level or _name(ask, source))
        elif answer.note:
            board.note(answer.note)
        _record_test(board, one, correct)
        if not show:
            continue
        cells = {}
        numbers = {"p": one.value}
        if statistic:
            numbers["statistic"] = answer.statistic
        for word, value in numbers.items():
            if word == "statistic" and value is None and answer.method != NO_TEST:
                cells[word] = ""  # this test has none
                continue
            cells[word] = board.write(
                board.p_cell if word == "p" else read(word),
                Have({word: value}, methods={word: answer.method or ""}),
                source.behind, table="p_values", column=source.column,
                level=source.level, within=source.within,
                group=one.group.key if one.group else "",
                versus=one.ref.key if one.ref else None,
            )  # fmt: skip
        if plan.place == "below":
            one.at = _p_below(ask, board, one, plan, rows, cells)
            continue
        column = _p_column(board, one, plan)
        thing = _thing(source)
        home = plan.homes.get(thing, one.row) if plan.modelled else one.row
        home.cells[column.key] = cells["p"]
        one.at = (home, column.key)
        if statistic:
            home.cells[_statistic_column(board, column).key] = cells["statistic"]

    if few := [*dict.fromkeys(few)]:
        rest = f" and {len(few) - 3} others" if len(few) > 4 else ""
        whom = ", ".join(few[:3]) + rest if rest else listed(few)
        board.note(
            f"{whom}: more than 20% of the cells have an expected count below 5; an "
            "exact test may be more appropriate."
        )


def _few(answer: Answer) -> bool:
    """A chi-square test of small counts. Its own note does not know the line."""
    return "expected count below 5" in (answer.note or "")


def _p_column(board: Board, one: Tested, plan: Plan) -> Column:
    group = one.group
    if group is None or one.ref is None:
        key = "p"
    else:
        key = f"p, {group.key} and {one.ref.key}"
        if plan.title:
            key += f", {plan.title}"
    for c in board.columns:
        if c.key == key:
            return c
    if group is None:
        column = Column(key, "p", role="p")
        board.columns.append(column)
        return column
    mine = [
        i
        for i, c in enumerate(board.columns)
        if c.role == "effect"
        and c.group
        and c.group.key == group.key
        and (not plan.title or plan.title in c.spanners)
        and c.ref is not None
        and one.ref is not None
        and c.ref.key == one.ref.key
    ]
    place = max(mine) if mine else len(board.columns) - 1
    above = board.columns[place].spanners
    column = Column(key, "p", above, role="p", about=group.key)
    board.columns.insert(place + 1, column)
    return column


def _statistic_column(board: Board, p: Column) -> Column:
    """The column in front of its p-value."""
    key = f"statistic{p.key[1:]}"
    for c in board.columns:
        if c.key == key:
            return c
    column = Column(key, "Statistic", p.spanners, role="statistic", about=p.about)
    board.columns.insert(board.columns.index(p), column)
    return column


def _p_below(
    ask: Any, board: Board, one: Tested, plan: Plan,
    rows: dict[tuple[Any, ...], Row], cells: Mapping[str, str],
) -> tuple[Row, str]:  # fmt: skip
    """Rows of their own: the p-value, and above it its statistic."""
    source, block = one.source, one.row.block
    if one.group is not None and one.ref is not None:
        other, group = _other([(one.group, one.ref)]), one.group
        several = len({_other([pair]) for pair in plan.pairs}) > 1
        several = several and source.kind != "survival"
        more = f", against {other}" * several
    else:  # one test of all groups stands below the last of them
        single = [g for g in ask.groups if g.kind == SINGLE]
        other, group = "", single[-1]
        more = ", all groups" * (len(single) > 2)
    thing = (*_thing(source), other)
    home = plan.homes.get((*thing, one.family) if one.family else thing)
    if home is not None:
        deep = home.indent
    elif source.kind == "survival":
        deep = min(r.indent for r in board.rows if r.block == block)
    else:
        under = one.row.kind != "heading" and source.kind != "share"
        under = under and _under_heading(board.rows, one.row)
        deep = one.row.indent + (not under)
    names = {"statistic": "Statistic", "p": "p-value"}
    words = [word for word in names if word in cells]
    if (*thing, one.family, "p") not in rows:
        new = []
        for word in words:
            new.append(Row(f"{names[word]}{more}", {}, deep, "p", block))
            new[-1].line = f"{block}|{word}"
            rows[(*thing, one.family, word)] = new[-1]
        put_after(board, home or _end_of(board, one.row), new)
    column = _place(board, group, ".p_values()")
    for word in words:
        rows[(*thing, one.family, word)].cells[column] = cells[word]
    return rows[(*thing, one.family, "p")], column


def _record_test(board: Board, one: Tested, correct: str | None) -> None:
    table = board.tables.setdefault(
        "tests", {"what": "Every test with its p-value", "rows": [], "r": "tidy()"}
    )
    a = one.answer
    row = {
        "column": one.source.column, "level": one.source.level,
        "within": one.source.within, "group": one.group.key if one.group else None,
        "reference": one.ref.key if one.ref else None, "method": a.method,
        "statistic": a.statistic, "df": a.df, "df2": a.df2, "p_value": a.p_value,
    }  # fmt: skip
    if correct is not None:
        row |= {"p_corrected": one.corrected, "corrected_for": correct}
    table["rows"].append(row)
