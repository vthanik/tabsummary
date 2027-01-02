"""The Kaplan-Meier curve, with the median, the hazard ratio and the log-rank test."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _survival as tables
from .._adjust import Units, units_of, without_stratum
from .._ask import Ask, group_masks, listed
from .._compare import Source, name_in_note
from .._data import Floats
from .._errors import InputError, one_of
from .._groups import SINGLE, Group
from .._print import rounded
from .._words import ci
from ..stat._answer import Answer
from . import _read, _times
from ._colors import Style, styles
from ._comparison import WHERE, Comparison, P, comparable, not_tested
from ._parts import parts_of
from ._spec import Axis, Below, Entry, Mark, Panel, Results, Spec, no_values
from ._times import HUGE, Statistics, p_text
from .figure import Figure, of_study


@of_study
def survival(
    data: IntoDataFrame | None = None,
    *,
    time: str | Mapping[str, str] | None = None,
    event: Mapping[str, Any] | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    times: float | Sequence[float] | str | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    display_unit: Literal["days", "weeks", "months", "years"] | None = None,
    curve: Literal["survival", "events"] = "survival",
    empty: Literal["no"] | None = None,
    method: Literal["log-log", "log", "plain"] | None = None,
    confidence: float | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw Kaplan-Meier curves with the numbers at risk.

    The curve is the percent of subjects without the event over time. The legend shows
    the events and the median.
    ``.add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")`` adds the
    hazard ratio and the p-value of the log-rank test. To change a part, call the method
    with its name: ``.legend("upper right")``, ``.bands()``,
    ``.axis_table("at risk", "events")``.

    Args:
        data: Data frame with one row for each subject.
        time: Variable with the time to the event, or to the last contact for subjects
            without the event.
        event: Condition that defines the event, for example ``event={"died": 1}``. All
            other subjects are censored.
        by: Variable with the groups. Each gets a curve.
        id: Variable that identifies the subject.
        where: Selects rows, for example ``where={"PARAMCD": "OS"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        times: Time, or list of times, at which the legend shows the percent of the
            curve with its interval, in the unit of the axis, for example
            ``times=[12, 24]``.
        time_unit: Unit of the time in the data.
        display_unit: Unit to convert the times to. Requires ``time_unit``. A month has
            30.4375 days.
        curve: ``"survival"``: the percent without the event, which falls from 100%.
            ``"events"``: the percent with the event, which rises from 0%. This is 1 -
            S(t). If another event can come first, such as a death before a relapse, it
            is too high: use ``ts.plot.cumulative_incidence()``.
        empty: Meaning of an empty cell in the variable of ``event``. ``"no"``: the
            event did not occur.
        method: Transformation for the confidence intervals of the curve and the median.
        confidence: Confidence level of all intervals, between 0 and 1. Default: 0.95.
            It can also stand in a word: ``.add_stats("median (90% ci)")``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a curve for all subjects.
        labels: Labels for your variables.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"months": [2, 4, 5, 9], "died": [1, 1, 0, 1]})
        >>> plot = ts.plot.survival(people, time="months", event={"died": 1})
        >>> [round(v, 2) for v in plot.numbers["survival"]]
        [1.0, 0.75, 0.5, 0.5, 0.0]
    """
    said = {
        "time": time, "event": event, "by": by, "id": id, "where": where,
        "panels": panels, "empty": empty, "times": times, "time_unit": time_unit,
        "display_unit": display_unit,
        "method": method, "confidence": confidence, "subject_data": subject_data,
        "levels": levels, "total": total or None, "labels": labels,
    }  # fmt: skip
    rising = one_of(curve, ("survival", "events"), "curve") == "events"
    ask = _times.asked("survival", data, said)
    notes = _times.subject_notes(ask)

    def figure(ask: Ask, level: float | None) -> Figure:
        return comparable(
            lambda how: Figure._of(_spec(ask, rising, how, [*notes])),
            ask.groups, statistics=("hazard ratio (ci)", P), tests=TESTS, strata=True,
            at_once=True, level=level,
            at_level=lambda v: figure(replace(ask, confidence=v, memo={}), v),
        )  # fmt: skip

    return figure(ask, confidence)


TESTS = ("log-rank", "wilcoxon", "tarone-ware", "peto")
"""The weight of each event time. See ``ts.stat.log_rank``."""


# ---- the statistics


@dataclass(frozen=True)
class _Line:
    """One group in one panel."""

    panel: str
    group: Group
    name: str
    curve: Any
    source: Source
    """Its panel, for the strata of a comparison."""

    @property
    def place(self) -> tuple[str, str]:
        return self.panel, self.name


def _source(ask: Ask, block: Any, masks: Mapping[Any, Any], times: Any) -> Source:
    """Where a comparison finds the times of the groups of a panel."""
    return Source(
        "survival", lambda g: tables._pair(ask, block, g),
        rows=lambda g: masks[g.key], hit=times.happened, time=times.time,
    )  # fmt: skip


def _lines(ask: Ask) -> list[_Line]:
    times = tables.times_of(ask)
    out = []
    for block in ask.blocks():
        masks = {k: rows & times.known for k, rows in group_masks(ask, block).items()}
        source = _source(ask, block, masks, times)
        for g in ask.groups:
            curve = tables.curve_of(ask, block, g)
            if curve.n:
                name = ", ".join(g.names)
                out.append(_Line(block.label, g, name, curve, source))
    return out


def _count(out: Statistics, line: _Line) -> None:
    c = line.curve
    out.show(line.place, "events", f"{c.total_events} / {c.n}")
    gone = c.n - c.total_events
    for name, count in (("events", c.total_events), ("censored", gone)):
        share = 100 * count / c.n
        out.add(line.place, name, count, str(count))
        out.add(line.place, f"{name} percent", share, rounded(share, 1))
    out.add(line.place, "subjects", c.n, str(c.n))


def _estimates(out: Statistics, ask: Ask, lines: Sequence[_Line], rising: bool) -> None:
    """The median and quartiles, and the percent at the times of ``times=``."""
    times = tables.times_of(ask)
    decimals = tables._middle(ask, times.places).centre
    for line in lines:
        _count(out, line)
        for name, share in (("median", 0.5), ("q1", 0.25), ("q3", 0.75)):
            found = line.curve.quantile(share)
            out.estimate(line.place, name, found, decimals, shown=name == "median")
        for t in times.at:
            found = line.curve.at(t)[0]
            if rising:
                found = found.with_(
                    estimate=1 - found.estimate, conf_low=1 - found.conf_high,
                    conf_high=1 - found.conf_low,
                )  # fmt: skip
            out.estimate(line.place, f"at {t:g}", found, 1, percent=True)


def _compare(
    out: Statistics, ask: Ask, lines: Sequence[_Line], ref: Group, how: Comparison,
    gone: dict[str, list[str]],
) -> list[str]:  # fmt: skip
    """Each group of a panel with the reference. Gives the notes.

    ``gone``: gets for each pair the note on its subjects without a stratum.
    """
    from ..stat.survival import hazard_ratio

    notes: list[str] = []
    times = tables.times_of(ask)
    first = next((v for v in lines if v.group.key == ref.key), None)
    if first is not None and RATIO in how.statistics:
        out.show(first.place, RATIO, "Reference")
    for line in lines:
        if (line.group.members & ref.members).any():
            continue
        tested = P in how.statistics and line.group.kind == SINGLE
        versus = ", ".join(ref.names)
        if first is None:
            for word in how.statistics:
                if word != P or tested:
                    out.show(line.place, word, "NE")
                    out.add(line.place, word, None, "NE", versus)
            continue
        pair = [line.group, ref]
        units, strata = _inside_strata(ask, line.source, pair, how)
        time, event = times.time[units.rows], units.y
        both = len(np.unique(units.group)) == 2
        where = f"{line.name} and {versus}" + f" ({line.panel})" * bool(line.panel)
        gone[where] = _without(ask, line.source, pair, how)
        if RATIO in how.statistics:
            found = NONE
            if both:
                found = hazard_ratio(
                    time, event, units.group == 0, strata=strata,
                    confidence=ask.confidence,
                )  # fmt: skip
                notes.append(_why(event, units.group, line.name, versus))
            out.estimate(
                line.place, RATIO, found, 2, most=HUGE, versus=versus,
                method="Cox model",
            )  # fmt: skip
        if tested:
            p, note = _test(ask, time, units, strata, how)
            notes.append(note)
            out.p_value(line.place, p, versus, how.test)
    return notes


def _at_once(
    out: Statistics, ask: Ask, lines: Sequence[_Line], how: Comparison,
    gone: dict[str, list[str]],
) -> list[str]:  # fmt: skip
    """One test of all groups. Added groups share subjects, so they are not in it."""
    single = [v for v in lines if v.group.kind == SINGLE]
    if not single:
        return []
    groups, source = [v.group for v in single], single[0].source
    units, strata = _inside_strata(ask, source, groups, how)
    time = tables.times_of(ask).time[units.rows]
    p, note = _test(ask, time, units, strata, how)
    panel = single[0].panel
    gone[f"all groups ({panel})"] = _without(ask, source, groups, how)
    text = p_text(p)
    out.whole.setdefault(P, {})[panel] = text
    out.add((panel, "All"), P, p, text, None, how.test if text != "NE" else None)
    return [note]


def _inside_strata(
    ask: Ask, source: Source, groups: Sequence[Group], how: Comparison
) -> tuple[Units, Any]:
    """The subjects with a stratum, and which one. Without ``strata=`` all of them."""
    units, stratum, _ = units_of(ask, source, groups).strata(how.strata)
    return units, stratum if how.strata else None


def _without(
    ask: Ask, source: Source, groups: Sequence[Group], how: Comparison
) -> list[str]:
    return without_stratum(ask, source, groups, how.strata) if how.strata else []


def _test(
    ask: Ask, time: Floats, units: Units, strata: Any, how: Comparison
) -> tuple[float | None, str]:
    """The p-value, and the note that names the test."""
    from ..stat.survival import log_rank

    if len(np.unique(units.group)) < 2 or not units.y.any():
        return None, ""
    test = log_rank(time, units.y, units.group, strata=strata, method=how.test)
    said = name_in_note(str(test.method)).removeprefix("stratified ")
    return test.p_value, f"p-value: {said}{_inside(ask, how)}."


def _excluded(gone: Mapping[str, list[str]]) -> list[str]:
    """Each note once if all pairs have the same, otherwise one that names each pair."""
    said = [*gone.values()]
    if all(one == said[0] for one in said):
        return said[0] if said else []
    return [
        note.replace(":", f" of {pair}:", 1)
        for pair, notes in gone.items()
        for note in notes
    ]


RATIO = "hazard ratio"
NONE = Answer(RATIO, np.nan)


def _why(event: Floats, group: Any, name: str, ref: str) -> str:
    """Without an event in one of the groups there is no ratio."""
    both = enumerate((name, ref))
    none = [who for i, who in both if not event[group == i].any()]
    return f"Hazard ratio not estimable: no events in {listed(sorted(none))}." * bool(
        none
    )


def _about(
    ask: Ask, notes: Sequence[str], how: Comparison | None, ref: Group | None,
    at: Sequence[str], rising: bool,
) -> dict[str, tuple[str, ...]]:  # fmt: skip
    """The notes that are written only while their statistic is printed."""
    out: dict[str, tuple[str, ...]] = {}
    if how is None:
        pass
    elif ref is None:
        out = {note: (P,) for note in notes}
        out[not_tested(ask.groups)] = (P,)
    else:
        apart = [g for g in ask.groups if not (g.members & ref.members).any()]
        text = "Hazard ratio: Cox model, Efron method for ties"
        text += f"{_inside(ask, how)}, Wald interval"
        if len([g for g in ask.groups if g.kind == SINGLE]) > 2:
            text += "; separate model for each pair of groups"
        out = {f"{text}.": (RATIO,)}
        for note in dict.fromkeys(filter(None, notes)):
            out[note] = {"H": (RATIO,), "p": (P,)}.get(note[0], (RATIO, P))
        out[_read.not_compared(ref, list(ask.groups))] = (RATIO, P)
        out[not_tested(apart)] = (P,)
    if at:
        what = "with" if rising else "without"
        out[f"At a given time: percentage {what} the event."] = tuple(at)
    return {note: what for note, what in out.items() if note}


def _inside(ask: Ask, how: Comparison) -> str:
    """``", stratified by Stage and Sex"``."""
    names = listed(_label(ask, name) for name in how.strata)
    return f", stratified by {names}" if names else ""


def _label(ask: Ask, name: str) -> str:
    known = ask.data if name in ask.data.names else ask.people.table
    return known.label(name)


# ---- the picture


def _spec(
    ask: Ask, rising: bool, how: Comparison | None, notes: list[str]
) -> Spec:  # fmt: skip
    times = tables.times_of(ask)
    lines = _lines(ask)
    done, ref = Statistics(), None
    _estimates(done, ask, lines, rising)
    panels = list(dict.fromkeys(v.panel for v in lines)) or [""]
    compared: list[str] = []
    if how is not None:
        if own := {*how.strata} & {*ask.people.by}:
            raise InputError(
                f"{WHERE}: {min(own)} is the treatment itself. Leave it out of strata=."
            )
        gone: dict[str, list[str]] = {}
        ref = ask.people.group(how.to) if how.to else None
        for panel in panels:
            here = [v for v in lines if v.panel == panel]
            if ref is None:
                compared += _at_once(done, ask, here, how, gone)
            else:
                compared += _compare(done, ask, here, ref, how, gone)
        compared += _excluded(gone)
    names = tuple(dict.fromkeys(v.name for v in lines))
    look = styles(names, places=ask.people.places)
    curves = {v.place: v.curve for v in lines}
    level = ci(ask.confidence)
    at, near = _times.at_times(times.at, times.unit, "At", level)
    seen = {word for texts in done.texts.values() for word in texts}
    after = {RATIO: f"Hazard ratio ({level})", P: "p-value"}
    heads = {"events": "Events / N", "median": f"Median ({level})", **at} | {
        k: v for k, v in after.items() if k in seen
    }
    if done.whole:
        heads[P] = "p-value, all groups"
    last = max([0.0, *(float(c.time[-1]) for c in curves.values())]) or 1.0
    share = "With the event (%)" if rising else "Without the event (%)"
    x = _times.time_axis(times, last)
    y = Axis(share, low=0.0, high=100.0, exact=True, most=5, grid=True, percent=True)

    def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
        return _times.counted(curves.get((panel, group)), word, at)

    def intervals(panel: str, at: Sequence[float]) -> list[Mark]:
        here = {
            g: (c.time, *_limits(c, rising)[1:])
            for g in names if (c := curves.get((panel, g)))
        }  # fmt: skip
        return _times.error_bars(here, {g: look[g].line for g in names}, at)

    estimates = f"Kaplan-Meier estimates with {level} ({ask.options['method']} method)."
    notes += [estimates, _times.NE]
    if rising:
        notes.append(
            "Percentage with the event = 100% minus the Kaplan-Meier estimate."
        )
    about = _about(ask, compared, how, ref, [*at], rising)
    censored = any(c.censored.sum() for c in curves.values())
    both = '"hazard ratio (ci)", "p-value", reference="Placebo"'
    need = f"a comparison. Write .add_comparison({both})"
    return Spec(
        "survival", parts_of("survival"),
        tuple(
            Panel(p, tuple(m for v in lines if v.panel == p
                           for m in _marks(v.curve, v.name, look[v.name], rising))
                  or (no_values(x, y),), x, y)
            for p in panels
        ),
        groups=names,
        entries=(
            *(Entry(g, "lines", g, _times.line_look(look[g])) for g in names),
            *([_times.CENSORED] if censored else []),
        ),
        results=Results(
            heads, done.texts,
            tuple(k for k in heads if k in near or k not in at) if curves else (),
            dict.fromkeys(("at", "event-free", "survival"), _times.NEEDS_TIME)
            | {k: need for k in after if k not in heads},
            about, done.whole, added=tuple(k for k in after if k in heads),
        ),
        below=Below(_times.AT_RISK, count, names, ("at risk",)),
        notes=_times.in_order([*notes, *about]),
        alt=f"Kaplan-Meier curves, {x.label}, {_read.groups_text(names)}"
        if curves else "No data",
        numbers=tuple(
            r for v in lines for r in _rows(v.curve, v.panel, v.name, rising)
        ),
        statistics=tuple(done.rows), data=ask.data, intervals_at=intervals,
        level=level, without_interval={estimates: "Kaplan-Meier estimates."},
    )  # fmt: skip


def _marks(c: Any, group: str, look: Style, rising: bool) -> list[Mark]:
    share, low, high = _limits(c, rising)
    own = {"color": look.line}
    out = [
        Mark("bands", "area", c.time, _times.held(low), y2=_times.held(high),
             group=group, own=own, steps=True),
        Mark("lines", "line", c.time, share, group=group, steps=True, tip=group,
             own=_times.line_look(look)),
    ]  # fmt: skip
    at = c.median().estimate
    if at == at:
        across, down = ([0.0], [50.0], [at], [50.0]), ([at], [50.0], [at], [0.0])
        # All groups share the line across, so it has no color of a group.
        for ends, tint in ((across, {"alpha": 0.7}), (down, own)):
            x, y, x2, y2 = map(np.array, ends)
            dots = {**tint, "linestyle": "dotted", "linewidth": 0.9}
            out.append(Mark("medians", "segments", x, y, x2, y2, group, dots))
    return [*out, *_times.censored(c, share, group, look.line)]


def _limits(c: Any, rising: bool) -> tuple[Floats, Floats, Floats]:
    share, low, high = (100 * v for v in (c.survival, c.conf_low, c.conf_high))
    return (100 - share, 100 - high, 100 - low) if rising else (share, low, high)


def _rows(c: Any, panel: str, group: str, rising: bool) -> list[dict[str, Any]]:
    share, low, high = _limits(c, rising)
    return [
        {
            "panel": panel, "group": group, "time": float(c.time[i]),
            "at_risk": int(c.at_risk[i]), "events": int(c.events[i]),
            "censored": int(c.censored[i]), "survival": float(c.survival[i]),
            "conf_low": float(c.conf_low[i]), "conf_high": float(c.conf_high[i]),
            "drawn": float(share[i]), "drawn_low": float(low[i]),
            "drawn_high": float(high[i]),
        }
        for i in range(len(c.time))
    ]  # fmt: skip
