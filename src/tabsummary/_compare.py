"""The effects and the p-values of ``.add_comparison()``.

A step puts a `Source` on every row that can be compared: the numbers, or the counts, of
each group. Here a comparison is calculated by what the source is. Which rows are
compared, and where the answers stand, is said in `_add_comparison.py`.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import combinations
from typing import TYPE_CHECKING, Any

import numpy as np

from ._adjust import Way, columns_of, fit, left_out, listed, units_of
from ._board import Board, Have
from ._data import Mask, text_of
from ._errors import InputError
from ._groups import SINGLE, Group
from ._print import Places
from ._words import Pattern
from .stat._answer import AS_NUMBER, Answer

if TYPE_CHECKING:
    from ._paired import Paired
    from .stat._fit import Fit

NAN = math.nan
NO_TEST = "not estimable"
EITHER = "chi-square or fisher"
"""The method of a test that cannot be made."""


@dataclass(frozen=True)
class Source:
    """What stands behind a row, for each group."""

    kind: str
    """``"numbers"``: an array. ``"share"``: (count, out of). ``"table"``: a count for
    each level. ``"survival"``: (time, event)."""
    of: Callable[[Any], Any]
    column: str | None = None
    level: str | None = None
    within: str = ""
    places: Places = field(default_factory=lambda: Places(0, 1, 0))
    middle: Places | None = None
    """Of ``"survival"``: the decimals of a median."""
    names: tuple[str, ...] = ()
    """The statistics of the row. A difference of means stands beside the mean."""
    rows: Callable[[Group], Mask] | None = None
    """The rows of the data, for strata and models."""
    hit: Mask | None = None
    levels: tuple[Mask, ...] = ()
    outside: Any = None
    """Of ``"table"``: how many subjects only a wider class holds, and its name."""
    hides: bool = False
    """Of ``"table"``: are some of its values not in the rows?"""
    label: str = ""
    """How the thing prints, if it is not the label of the variable."""
    above: bool = False
    """Is it the row for everybody above the values of a variable?"""
    time: Any = None
    """Of ``"survival"``: the time of every row, in the unit that prints."""
    units: Any = None
    """Gives the `Units` of these groups. Of ``"survival"`` they are found by ``rows``
    and ``hit``."""
    paired: Paired | None = None
    """Compares treatments of the same subjects, see ``_paired.py``."""

    def named(self, names: Sequence[str]) -> Source:
        """The same source, on the row of these statistics."""
        return replace(self, names=tuple(names))


@dataclass(frozen=True)
class Plan:
    """How an effect, or the p-value of a row, is calculated."""

    way: Way
    method: Mapping[str, str] = field(default_factory=dict)
    """Of the interval, by the name of its measure: ``{"difference": "wald"}``."""
    equal_variances: bool = False
    """Of two means: one variance for both?"""
    shown: tuple[str, ...] = ()
    """For a p-value: the measures that stand on its row. The test belongs to them."""

    @property
    def adjusted(self) -> bool:
        """Does a model give the answer?"""
        return bool(self.way.adjust or self.way.strata)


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

    @property
    def values(self) -> tuple[Any, Any]:
        return self.source.of(self.g), self.source.of(self.ref)

    def method(self, name: str) -> dict[str, str]:
        """The method of this measure, if the user wrote one."""
        own = self.plan.method.get(name)
        return {} if own is None else {"method": own}

    def fitted(self, logs: bool = False) -> Fit:
        """The model of this row, with all original groups."""
        return fit(self.ask, self.source, self.inside(), self.ref, self.way, logs)

    def inside(self) -> list[Group]:
        """The groups of the model that have values here."""
        return [g for g in self.asked() if _has_data(self.source, g)]

    @property
    def possible(self) -> bool:
        """A model needs both groups. At one visit a group can be without values."""
        here = {g.key for g in self.inside()}
        return {self.g.key, self.ref.key} <= here

    def asked(self) -> list[Group]:
        """The groups of the model, also those without values."""
        both = (self.g, self.ref)
        others = [
            one
            for one in self.ask.groups
            if one.kind == SINGLE
            and one.names[1:] == self.g.names[1:]
            and not any(_overlap(one, g) for g in both)
        ]
        order = [g.key for g in self.ask.groups]
        return sorted([*both, *others], key=lambda g: order.index(g.key))

    def modelled(self, logs: bool = False) -> Answer:
        """The effect from the model."""
        if not self.possible:
            return Answer("", NAN)
        found = self.fitted(logs)
        by, name = self.ask.people.by[0], _model_name(self)
        rows = found.compare_means(by, reference=self.ref.key)
        for row in rows:
            if row.level == self.g.key:
                return Answer(
                    row.measure, row.estimate, row.std_error, row.conf_low,
                    row.conf_high, self.way.confidence, name, row.statistic, row.df,
                    p_value=row.p_value, method=name,
                )  # fmt: skip
        return Answer("", NAN, method=name)

    def tables(self) -> tuple[list[list[int]], list[list[int]]]:
        """Events and subjects of both groups in each stratum."""
        units, stratum, count = units_of(
            self.ask, self.source, [self.g, self.ref]
        ).strata(self.way.strata)
        found = units.counts(stratum, count, 2)
        return found[:, :, 1].tolist(), found.sum(axis=2).tolist()


def _has_data(source: Source, g: Group) -> bool:
    if source.units is not None:
        return len(source.units([g]).y) > 0
    assert source.rows is not None
    return bool(source.rows(g).any())


def _model_name(pair: Pair) -> str:
    """The name of the model, for a note."""
    return {
        "numbers": "analysis of covariance" if pair.way.adjust else "linear model",
        "share": "logistic model",
        "survival": "Cox model",
    }[pair.source.kind]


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


def _means(pair: Pair) -> Answer:
    from .stat.numbers import t_test

    if pair.plan.adjusted:
        return pair.modelled()
    a, b = pair.values
    if len(a) < 2 or len(b) < 2:
        return Answer("difference", NAN)
    return t_test(
        a, b, confidence=pair.way.confidence, equal_variances=pair.plan.equal_variances
    )


def _medians(pair: Pair) -> Answer:
    from .stat.ranks import hodges_lehmann

    a, b = pair.values
    name = "median difference"
    if len(a) < 2 or len(b) < 2:
        return Answer(name, NAN)
    return hodges_lehmann(a, b, confidence=pair.way.confidence, **pair.method(name))


def _standardized(pair: Pair) -> Answer:
    from .stat.numbers import standardized_difference, standardized_difference_shares

    a, b = pair.values
    if pair.source.kind == "share":
        a, b = ([one[0], one[1] - one[0]] for one in (a, b))
        return standardized_difference_shares(a, b, confidence=pair.way.confidence)
    if len(a) < 2 or len(b) < 2:
        return Answer("standardized difference", NAN)
    return standardized_difference(a, b, confidence=pair.way.confidence)


def _mean_ratio(pair: Pair) -> Answer:
    from .stat.numbers import geometric_mean_ratio

    if pair.plan.adjusted:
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
    a, b = pair.values
    if len(a) < 2 or len(b) < 2:
        return Answer("mean ratio", NAN)
    return geometric_mean_ratio(
        a, b, confidence=pair.way.confidence, equal_variances=pair.plan.equal_variances
    )


def _of_shares(name: str, plain: str, inside: str) -> Callable[[Pair], Answer]:
    def effect(pair: Pair) -> Answer:
        from .stat import shares, strata

        if pair.way.adjust:
            return pair.modelled()
        a, b = pair.values
        if not (a[1] and b[1]):
            return Answer(name, NAN)
        more: dict[str, Any] = {"confidence": pair.way.confidence, **pair.method(name)}
        if pair.way.strata:
            found: Answer = getattr(strata, inside)(*pair.tables(), **more)
        else:
            found = getattr(shares, plain)([a[0], b[0]], [a[1], b[1]], **more)
        return found

    return effect


def _hazard_ratio(pair: Pair) -> Answer:
    from .stat.survival import hazard_ratio

    if pair.way.adjust:
        return pair.modelled()
    time, event, group, strata = _both_curves(pair)
    if not (group == 1).any() or not (group == 0).any():
        return Answer("hazard ratio", NAN)
    return hazard_ratio(
        time, event, group, strata=strata, confidence=pair.way.confidence
    )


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
        found: Answer = getattr(survival, plain)(
            time, event, group, pair.at, reference=0, confidence=pair.way.confidence,
            **own,
        )  # fmt: skip
        return found

    return effect


def _of_quantiles(name: str, p: float) -> Callable[[Pair], Answer]:
    def effect(pair: Pair) -> Answer:
        from .stat.survival import survival_quantile_difference

        time, event, group, _ = _both_curves(pair)
        if not (group == 1).any() or not (group == 0).any():
            return Answer(name, NAN)
        return survival_quantile_difference(
            time, event, group, p, reference=0, confidence=pair.way.confidence
        )

    return effect


def _of_rates(name: str) -> Callable[[Pair], Answer]:
    def effect(pair: Pair) -> Answer:
        from .stat import rates

        a, b = pair.values
        if not (a[1] and b[1]):
            return Answer(name, NAN)
        found: Answer = getattr(rates, name.replace(" ", "_"))(
            [a[0], b[0]], [a[1], b[1]], confidence=pair.way.confidence,
            **pair.method(name),
        )  # fmt: skip
        return found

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
            Measure("rate ratio", "ratio", _of_rates("rate ratio"), sign="/"),
            Measure("rate difference", "ratio", _of_rates("rate difference")),
        ],
    }.items()
}  # fmt: skip
"""What fits each kind of row."""
OF_TIMES = ("median difference", "q1 difference", "q3 difference")
"""Of two curves: as many decimals as the medians of the table have."""


def _label_of(ask: Any, column: str) -> str:
    for data in (ask.data, ask.people.table):
        if data.label(column) != column:
            return str(data.label(column))
    return column


def _overlap(a: Group, b: Group) -> bool:
    """Nobody may be on both sides."""
    return bool((a.members & b.members).any())


SHOWS = {
    "difference at": "event-free",
    "median difference": "median",
    "q1 difference": "q1",
    "q3 difference": "q3",
    "mean time difference to": "mean time",
    "mean time ratio to": "mean time",
}
"""The number of a survival table that a difference belongs to."""


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


def _effect(
    board: Board, pair: Pair, measure: Measure, pattern: Pattern, called: str
) -> str:
    """The cell of an effect. ``called``: ``"difference at 90"``."""
    source, way = pair.source, pair.way
    names = pattern.names
    if "se" in names and measure.sign == "/":
        raise InputError(
            f"add_comparison(): '{called} (se)' does not work. The standard error of a "
            "ratio belongs to its logarithm, so do not print it beside the ratio: "
            f"write '{called} (ci)'."
        )
    _check_model(called, measure, source, way)
    if source.paired is None:
        answer = measure.make(pair)
    else:
        answer = source.paired.difference(
            measure.name, pair.g, pair.ref, way.confidence
        )
    known = answer.estimate is not None and answer.estimate == answer.estimate
    if "se" in names and known and answer.std_error is None:
        raise InputError(
            "add_comparison(): this method gives no standard error for the "
            f"{measure.name}. Write '{called} (ci)'."
        )
    of_time = measure.name in OF_TIMES and source.middle
    have = Have(
        {
            "estimate": _scaled(answer.estimate, measure.scale),
            "se": _scaled(answer.std_error, measure.scale),
            "estimate ci": (
                _scaled(answer.conf_low, measure.scale),
                _scaled(answer.conf_high, measure.scale),
            ),
        },
        places=of_time or source.places,
        methods={"estimate ci": answer.conf_method or ""},
        effect=measure.kind,
        measure=measure.name,
        confidence=way.confidence,
    )
    cell = board.write(
        pattern, have, kind="comparison", column=source.column,
        level=source.level, within=source.within, group=pair.g.key,
        versus=pair.ref.key,
    )  # fmt: skip
    interval = any(slot.name != slot.base for slot in pattern.slots)
    if "se" in names and not interval and answer.std_error is not None:
        _note_error(board, measure, pair)
    _note_effect(board, measure, answer, pair, interval)
    return cell


def _check_model(called: str, measure: Measure, source: Source, way: Way) -> None:
    """Say what a model, or strata, cannot give."""
    if not (way.strata or way.adjust):
        return
    if source.kind == "survival" and measure.name != "hazard ratio":
        raise InputError(
            f"add_comparison(): {called!r} works without strata= and covariates=. "
            "With them write 'hazard ratio (ci)'."
        )
    if source.kind == "rate":
        raise InputError(RATES)


RATES = (
    "add_comparison(): rates cannot be adjusted here. Write "
    '.add_model("poisson", options={"exposure": "..."}) in a table of its own.'
)
TIES = "Efron method for ties"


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
    board: Board, measure: Measure, answer: Answer, pair: Pair, interval: bool
) -> None:  # fmt: skip
    """How the effect is made. ``interval``: does the cell show one?"""
    what = measure.what or _capital(measure.name)
    ask, way = pair.ask, pair.way
    if way.adjust or (way.strata and pair.source.kind == "numbers"):
        if not answer.method:
            return  # one of the groups is without values here
        found = pair.fitted(measure.name == "mean ratio")
        names = [*way.strata, *(c for a in way.adjust for c in columns_of(a))]
        names = [n for n in dict.fromkeys(names) if n not in ask.people.by]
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
        if pair.source.kind == "survival":
            inside = listed(_label_of(ask, n) for n in names if n not in way.strata)
            text = f"{what}: {answer.conf_method}{f' with {inside}' * bool(inside)}, "
            text += TIES
            if way.strata:
                strata = listed(_label_of(ask, n) for n in way.strata)
                text += f", stratified by {strata}"
            text += ", Wald interval" * interval
        groups = [g.names[0] for g in pair.asked()]
        if pair.g.kind != SINGLE:
            text += f", {listed(groups)} in a model of their own"
        elif len(groups) > 2:
            text += ", all groups in one model"
        text += "."
        board.note(text)
        for note in left_out(found):
            board.note(note)
        for note in found.notes:
            if AS_NUMBER in note:  # without the help for the person who writes it
                note = f"{note.split(' has only ')[0]} {AS_NUMBER}"
            board.note(note)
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
            how = f"Cox model, {TIES}{inside}"
            how += ", Wald interval" * interval
            if len([g for g in ask.groups if g.kind == SINGLE]) > 2:
                how += "; separate model for each pair of groups"
            inside = ""
        if interval or way.strata or measure.name == "hazard ratio":
            board.note(f"{what}: {how}{inside}.")
    if answer.note:
        board.note(_said_of(pair, answer.note, measure))


def _note_error(board: Board, measure: Measure, pair: Pair) -> None:
    """How a standard error without an interval is made. A model has its own note."""
    kind = pair.source.kind
    if pair.plan.adjusted or pair.source.paired is not None:
        return
    how = {
        "numbers": "standard error with unequal variances",
        "share": "unpooled standard error", "rate": "unpooled standard error",
        "survival": "Kaplan-Meier standard error",
    }[kind]  # fmt: skip
    if measure.name not in ESTIMATES or kind == "survival":
        board.note(f"{measure.what or _capital(measure.name)}: {how}.")


def _said_of(pair: Pair, note: str, measure: Measure) -> str:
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
    if pair.source.kind == "rate":
        return _said_of_rates(_row_name(pair.ask, pair.source), pair, note)
    if note.startswith("In both groups, none"):
        return f"{_row_name(pair.ask, pair.source)}: {note[:1].lower()}{note[1:]}"
    return note


def _row_name(ask: Any, source: Source) -> str:
    """``"sex: F, term, Rash"``: where the row stands, and what it is."""
    name = _name(ask, source)
    if source.level is not None and source.level != name:
        name = f"{name}, {source.level}"
    return name


def _said_of_rates(name: str, pair: Pair, note: str) -> str:
    """Name the treatment that has no events or no time."""
    both = [(g.key, *pair.source.of(g)) for g in (pair.g, pair.ref)]
    for i, what in ((2, "time at risk"), (1, "events")):
        if none := [one[0] for one in both if not one[i]]:
            start = note.find("the log method")
            rest = "" if start < 0 else f", so {note[start:].removesuffix('.')}"
            return f"{name}: no {what} with {listed(none)}{rest}."
    return note


def _scaled(value: float | None, scale: float) -> float | None:
    return None if value is None else float(value) * scale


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

    @property
    def strata(self) -> tuple[str, ...]:
        return self.plan.way.strata

    def inside(self, levels: int) -> Any:
        """A table of counts for each stratum."""
        units, stratum, count = units_of(self.ask, self.source, self.groups).strata(
            self.strata
        )
        found = units.counts(stratum, count, levels)
        return [t for t in found if t.sum() > 0]


def _shown(plan: Plan, source: Source) -> set[str]:
    """The measures that stand beside the statistics of this row."""
    beside = {name: MEASURES[source.kind][name].beside for name in plan.shown}
    return {name for name, own in beside.items() if not own or own in source.names}


def _t_test(t: Trial) -> Answer:
    from .stat import numbers

    if t.strata:
        return _model_p(t)
    if len(t.groups) == 2:
        return numbers.t_test(*t.values, equal_variances=t.plan.equal_variances)
    return numbers.anova(t.values)


def _anova(t: Trial) -> Answer:
    from .stat.numbers import anova

    return _model_p(t) if t.strata else anova(t.values)


def _wilcoxon(t: Trial) -> Answer:
    from .stat import ranks, strata

    if t.strata:
        units, stratum, count = units_of(t.ask, t.source, t.groups).strata(t.strata)
        if len(t.groups) == 2:
            a, b = units.group == 0, units.group == 1
            y = units.y
            return strata.van_elteren(y[a], y[b], stratum[a], stratum[b])
        values, place = np.unique(units.y, return_inverse=True)
        tables = replace(units, y=place.astype(float)).counts(
            stratum, count, len(values)
        )
        out = strata.cmh(list(tables), kind="row means", scores="modridit")
        return out.with_(method="van Elteren test")
    if len(t.groups) > 2:
        return ranks.kruskal_wallis(t.values)
    (a, b), name = t.values, "median difference"
    if t.source.kind == "numbers" and name in _shown(t.plan, t.source):
        if t.plan.method.get(name) == "exact":  # as the interval
            return ranks.wilcoxon(a, b, method="exact")
    return ranks.wilcoxon(a, b)


ORDERED = ("row means", "wilcoxon", "kruskal-wallis")
"""Of categories these compare all of a variable in their order, never one alone."""


def _check_order(t: Trial) -> None:
    """Numbers have an order, and so has a variable that brings one. Text has none.

    Two categories need none: turned round, the p-value is the same.
    """
    column = str(t.source.column)
    files = (t.ask.data, t.ask.people.table)
    data = next(one for one in files if column in one.names)
    values = [repr(text_of(v)) for v in data.codes(column)[1]]
    known = column in t.ask.levels or data.declared(column) is not None
    if known or len(values) < 3 or data.is_number(column):
        return
    more = ", ..." * (len(values) > 6)
    raise InputError(
        f"add_comparison(): this test ranks the categories of {column}, so it needs "
        "their order. Name all of them in table(), from the lowest to the highest: "
        f'levels={{"{column}": ["<lowest>", "<next>", "<highest>"]}}. The values are '
        f"{', '.join(sorted(values)[:6])}{more}. Without an order write "
        'tests="chi-square".'
    )


def _row_means(t: Trial) -> Answer:
    _check_order(t)
    return _cmh("row means", "row means")(t)


def _ordered(t: Trial) -> Answer:
    """The test of the ranks, where the ranks are those of ordered categories."""
    _check_order(t)
    ranks = [np.repeat(np.arange(len(x)), x) for x in np.asarray(t.values, int)]
    return _wilcoxon(replace(t, values=[x.astype(float) for x in ranks]))


def _cmh(kind: str, name: str) -> Callable[[Trial], Answer]:
    def test(t: Trial) -> Answer:
        from .stat import strata

        tables = [np.asarray(t.values, float)]
        if t.strata:
            levels = 2 if t.source.kind == "share" else len(t.source.levels)
            tables = t.inside(levels)
            if t.source.kind == "share":
                tables = [x[:, ::-1] for x in tables]
        whole = np.sum(tables, axis=0)
        tables = [x[:, whole.sum(axis=0) > 0] for x in tables]
        out = strata.cmh(tables, kind=kind)
        if not t.strata:
            return out.with_(method=f"{name.capitalize()} test (one stratum)")
        return out

    return test


def _of_table(name: str) -> Callable[[Trial], Answer]:
    def test(t: Trial) -> Answer:
        from .stat import shares

        found: Answer = getattr(shares, name)(t.values)
        return found

    return test


def _chi_square(t: Trial) -> Answer:
    if t.strata:
        return _cmh("any difference", "chi-square")(t)
    return _of_table("chi_square")(t)


def _fisher(t: Trial) -> Answer:
    if not t.strata:
        return _of_table("fisher")(t)
    from .stat.strata import common_odds_ratio

    levels = 2 if t.source.kind == "share" else len(t.source.levels)
    if len(t.groups) != 2 or levels != 2:
        raise InputError(
            "add_comparison(): the exact test in strata compares two treatments and "
            f"two values, and here are {len(t.groups)} treatments and {levels} values. "
            'Write tests="chi-square", or reference= for a p-value of each treatment.'
        )
    found = np.array(t.inside(levels))
    out = common_odds_ratio(found[:, :, 1], found.sum(axis=2), method="exact")
    # The note is about the limits, and only the p-value prints.
    return out.with_(note=None) if out.p_value == out.p_value else out


def _by_counts(t: Trial) -> Answer:
    """Fisher if an expected count is below 5, else chi-square."""
    if t.strata:
        raise InputError(
            f"add_comparison(): {EITHER!r} looks at the expected counts of one table, "
            'and strata= has a table for each stratum. Write tests="chi-square" or '
            'tests="fisher".'
        )
    counts = _chi_square(t)
    small = bool((counts.more["expected"] < 5).any())
    found = _fisher(t) if small else counts
    return found.with_(more={**found.more, "small": small})


def _trend(t: Trial) -> Answer:
    from .stat.shares import cochran_armitage

    x = np.asarray(t.values)
    if t.strata:
        if x.shape[1] > 2:
            _check_order(t)
        return _cmh("correlation", "trend")(t)
    if x.shape[1] != 2:
        raise InputError(
            f"add_comparison(): the trend test needs yes or no, and {t.source.column} "
            f"has {x.shape[1]} values. Write "
            f'tests={{"{t.source.column}": "row means"}}.'
        )
    return cochran_armitage(x[:, 0], x.sum(axis=1))


def _log_rank(kind: str) -> Callable[[Trial], Answer]:
    def test(t: Trial) -> Answer:
        from .stat.survival import log_rank

        units, stratum, _ = units_of(t.ask, t.source, t.groups).strata(t.strata)
        events, there = np.bincount(units.group, units.y), np.bincount(units.group)
        if len(there) < len(t.groups) or not there.all() or not events.any():
            return Answer("test", p_value=NAN, method=NO_TEST)
        return log_rank(
            t.source.time[units.rows], units.y, units.group,
            strata=stratum if t.strata else None, method=kind,
        )  # fmt: skip

    return test


def _wald(t: Trial) -> Answer:
    if t.pair is None:
        raise InputError(
            'add_comparison(): tests="wald" is the test of a hazard ratio, so it needs '
            "reference=, the treatment to compare with."
        )
    name = "Cox model, stratified" if t.strata else "Cox model"
    return _hazard_ratio(t.pair).with_(method=f"Wald test, {name}")


def _rate_test(t: Trial) -> Answer:
    """The exact test, or the one of ``"rate ratio (exact by likelihood ci)"``."""
    from .stat.rates import rate_ratio

    a, b = t.values
    own = t.plan.method.get("rate ratio", "exact") if a[1] and b[1] else "exact"
    out = rate_ratio([a[0], b[0]], [a[1], b[1]], method=own)
    if out.p_value is not None and out.p_value == out.p_value:
        return out.with_(note=None)  # it is about the ratio, which may have none
    assert t.pair is not None
    name = _row_name(t.ask, t.source)
    return out.with_(note=out.note and _said_of_rates(name, t.pair, out.note))


def _model_p(t: Trial) -> Answer:
    """The p-value of the effect that the model gives."""
    if t.source.kind == "table":
        raise InputError(
            f"add_comparison(): covariates= needs yes or no, and {t.source.column} has "
            "more values. Use strata=."
        )
    if t.pair is not None:
        logs = _on_logs(t.plan, t.source)
        out = t.pair.modelled(logs)
        if not out.method:
            return out.with_(method=NO_TEST)
        gone = "\n".join(left_out(t.pair.fitted(logs)))
        return out.with_(note=out.note or gone or None)
    there = [g for g in t.groups if _has_data(t.source, g)]
    if len(there) < 2:
        return Answer("test", p_value=NAN, method=NO_TEST)
    found = fit(t.ask, t.source, there, there[0], t.plan.way)
    test = next(x for x in found.tests if x.column == t.ask.people.by[0])
    name = _model_name(Pair(t.ask, t.source, there[1], there[0], t.plan))
    return Answer(
        "test", statistic=test.statistic, df=test.df, df2=test.df2,
        p_value=test.p_value, method=f"{name}, {test.method}",
        note="\n".join(left_out(found)) or None,
    )  # fmt: skip


def _on_logs(plan: Plan, source: Source) -> bool:
    """Does the test take logarithms?

    As the ratio of geometric means does, or if the geometric mean is the only middle
    that the table shows.
    """
    if source.kind != "numbers":
        return False
    if asked := _shown(plan, source):
        return asked - {"median difference"} == {"mean ratio"}
    names = source.names
    return "geometric mean" in names and "mean" not in names


def _log_t_test(t: Trial) -> Answer:
    from .stat import numbers

    if len(t.groups) == 2:
        return numbers.geometric_mean_ratio(
            *t.values, equal_variances=t.plan.equal_variances
        )
    if any(np.min(v, initial=1) <= 0 for v in t.values):
        return Answer("test", p_value=NAN, method=NO_TEST)
    out = numbers.anova([np.log(v) for v in t.values])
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
        EITHER: _by_counts,
        "trend": _trend,
        "row means": _row_means,
        "wilcoxon": _ordered,
        "kruskal-wallis": _ordered,
    },
    "survival": {
        "log-rank": _log_rank("log-rank"),
        "wilcoxon": _log_rank("wilcoxon"),
        "tarone-ware": _log_rank("tarone-ware"),
        "peto": _log_rank("peto"),
        "wald": _wald,
    },
    "rate": {"exact": _rate_test},
}
"""The first one is taken if nothing is written."""


def fits(kind: str, test: str) -> bool:
    """Is the test for such rows? Yes or no alone has no order."""
    if kind == "share":
        return test in TESTS["table"] and test not in ORDERED
    return test in TESTS[kind]


@dataclass
class Tested:
    """One p-value, before it prints."""

    source: Source
    group: Group | None
    ref: Group | None
    answer: Answer
    corrected: float | None = None

    @property
    def value(self) -> float | None:
        """The p-value that prints."""
        return self.answer.p_value if self.corrected is None else self.corrected


_PLAIN = re.compile(
    r"(Analysis|Chi|Design|Exact|Folded|One|Paired|Row|Score|Sign|Two)\b"
)
"""How the name of a test starts if not with the name of a person."""


def name_in_note(method: str) -> str:
    """``"chi-square test"`` for ``"Chi-square test"``, but ``"Welch t test"``."""
    if _PLAIN.match(method) is None:
        return method
    return method[0].lower() + method[1:]


def _name(ask: Any, source: Source) -> str:
    """How the thing prints in the table."""
    if source.label:
        return source.label
    return _label_of(ask, str(source.column))


def _test(
    ask: Any,
    source: Source,
    groups: Sequence[Group],
    ref: Group | None,
    asked: Any,
    plan: Plan,
) -> Answer:
    """``asked``: the name of a test, a function, or None for the usual one."""
    kind = "table" if source.kind in ("share", "table") else source.kind
    if kind == "rate" and plan.adjusted:
        raise InputError(RATES)
    if source.paired is not None:
        return source.paired.test(groups)
    values = [source.of(g) for g in groups]
    if ref is None:  # as SAS, which knows only the groups that are in the data
        there = [_has(source, g, v) for g, v in zip(groups, values, strict=True)]
        if 1 < sum(there) < len(there):
            kept = [g for g, has in zip(groups, there, strict=True) if has]
            gone = [g for g, has in zip(groups, there, strict=True) if not has]
            note = _left_out(_name(ask, source), gone)
            found = _test(ask, source, kept, None, asked, plan)
            return found.with_(note=" ".join(filter(None, [note, found.note])))
    pair = None if ref is None else Pair(ask, source, groups[0], ref, plan)
    trial = Trial(ask, source, groups, values, plan, pair)
    if kind == "table":
        if source.kind == "share":
            values = [[n, denominator - n] for n, denominator in values]
        table = np.asarray(values, float)
        table = table[:, table.sum(axis=0) > 0]
        if table.shape[1] < 2 or (table.sum(axis=1) == 0).any():
            return Answer("test", p_value=NAN, method=NO_TEST)
        trial = replace(trial, values=table if asked != "row means" else values)
    least = 2 if len(values) == 2 else 1
    few = kind == "numbers" and any(len(v) < least for v in values)
    if few and callable(asked):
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
                f"add_comparison(): {_own_name(asked)} returned {out!r} for "
                f"{_name(ask, source)}. Return the p-value, a number between 0 and 1. "
                "Many tests return more than that: write test(...).pvalue."
            )
        return Answer("test", p_value=p, method=_own_name(asked))
    if asked is None and plan.way.adjust:
        return _model_p(trial)
    if plan.way.adjust and asked != "wald":
        raise InputError(
            f"add_comparison(): {asked!r} cannot be adjusted. Leave the test out: the "
            "p-value then comes from the model."
        )
    only = "median" in source.names and "mean" not in source.names
    logs = _on_logs(plan, source)  # the effect decides before the median
    if asked is None and logs and (pair or not only):
        if plan.way.strata:
            return _model_p(trial)
        if not few:
            return _log_t_test(trial)
    if kind == "numbers" and pair and (measures := _shown(plan, source)):
        only = measures == {"median difference"}  # the effect decides before the row
    test = asked or (
        "wilcoxon" if kind == "numbers" and only else next(iter(TESTS[kind]))
    )
    if few and not (plan.way.strata and test in ("t test", "anova")):
        # With strata these two are a linear model, and one value is enough for it.
        return Answer("test", p_value=NAN, method=NO_TEST)
    return TESTS[kind][test](trial)


def _has(source: Source, g: Group, value: Any) -> bool:
    """Is there anything to test in this group?"""
    if source.kind == "survival":
        return _has_data(source, g)
    if source.kind == "numbers":
        return len(value) > 0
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


CORRECTIONS = (
    "bonferroni", "holm", "hochberg", "hommel", "sidak", "fdr", "by", "dunnett",
)  # fmt: skip
_CORRECTION_NAMES = {
    "fdr": "Benjamini-Hochberg false discovery rate",
    "by": "Benjamini-Yekutieli false discovery rate",
}


def _correct(ask: Any, done: Sequence[Tested], correct: str | None, plan: Plan) -> None:
    """For the p-values of one row, one for each treatment."""
    if correct is None or not done:
        return
    if correct == "dunnett":
        _correct_means(ask, done, plan)
        return
    from .stat.multiple import p_adjust

    fixed = p_adjust([one.answer.p_value for one in done], correct)
    for one, p in zip(done, fixed, strict=True):
        one.corrected = p


OF_MEANS = re.compile(
    "t test|analysis of (co)?variance|linear model|" + NO_TEST, re.IGNORECASE
)
"""The names of tests that Dunnett corrects."""


HOLM = 'Write p_adjust="holm".'


def _correct_means(ask: Any, done: Sequence[Tested], plan: Plan) -> None:
    """Dunnett, of the means or of the adjusted means of a linear model."""
    for one in done:
        test = one.answer.method or ""
        if one.source.kind != "numbers" or not OF_MEANS.search(test):
            raise InputError(
                'add_comparison(): p_adjust="dunnett" is for means: t tests, or a '
                "linear model with covariates= or strata=. It does not fit "
                f"{name_in_note(test)}. {HOLM}"
            )
    groups = {g.key: g for t in done for g in (t.group, t.ref) if g is not None}
    for a, b in combinations(groups.values(), 2):
        if _overlap(a, b):
            raise InputError(
                f'add_comparison(): p_adjust="dunnett" needs separate treatments, '
                f"and {a.key!r} and {b.key!r} share subjects. {HOLM}"
            )
    pairs = [Pair(ask, one.source, one.group, one.ref, plan) for one in done
             if one.group is not None and one.ref is not None]  # fmt: skip
    p = _p_of_model(pairs) if plan.adjusted else _p_of_samples(done, groups, pairs[0])
    for one, pair in zip(done, pairs, strict=True):
        one.corrected = p.get(pair.g.key, NAN)


def _p_of_samples(
    done: Sequence[Tested], groups: Mapping[str, Group], first: Pair
) -> dict[str, float]:
    from .stat.multiple import dunnett

    samples = {k: np.asarray(first.source.of(g)) for k, g in groups.items()}
    if any("on the log scale" in (t.answer.method or "") for t in done):
        if any((v <= 0).any() for v in samples.values()):
            return {}
        samples = {k: np.log(v) for k, v in samples.items()}
    found = dunnett(samples, first.ref.key)
    for one in done:
        one.answer = one.answer.with_(method=found[0].method)
    return {a.more["group"]: a.p_value for a in found if a.p_value is not None}


def _p_of_model(pairs: Sequence[Pair]) -> dict[str, float]:
    from .stat.multiple import of_model

    pairs = [pair for pair in pairs if pair.possible]
    if not pairs:
        return {}
    if len({tuple(g.key for g in pair.inside()) for pair in pairs}) > 1:
        raise InputError(
            'add_comparison(): p_adjust="dunnett" needs one model with all '
            "treatments, and here some of them share subjects, so each pair has its "
            f"own. {HOLM}"
        )
    first = pairs[0]
    levels = [key for pair in pairs for key in (pair.g.key, pair.ref.key)]
    model = first.fitted(_on_logs(first.plan, first.source))
    return of_model(model, first.ask.people.by[0], first.ref.key, levels)


def name_of_correction(correct: str) -> str:
    return _CORRECTION_NAMES.get(correct, correct.capitalize())


def _correction_note(correct: str, several: int = 0) -> str:
    """``several``: the number of comparisons, if there are several references."""
    if correct == "dunnett":
        return (
            "p-values are adjusted for multiple comparisons of the groups (Dunnett). "
            "Intervals are not adjusted."
        )
    how = name_of_correction(correct)
    return (
        "p-values are adjusted for multiple testing across the "
        f"{f'{several} comparisons' if several else 'groups'} in each row "
        f"({how}). Intervals are not adjusted."
    )


def _few(answer: Answer) -> bool:
    """A chi-square test of small counts. Its own note does not know the line."""
    return "expected count below 5" in (answer.note or "")
