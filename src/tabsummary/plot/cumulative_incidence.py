"""How many had an event over time, when another event can come first."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _survival as tables
from .._add_survival import every_condition
from .._ask import Ask, group_masks
from .._data import Data, Mask
from .._errors import InputError
from .._groups import SINGLE, Group, many
from .._words import ci
from . import _read, _times
from ._colors import INK, Style, styles
from ._comparison import Comparison, P, comparable, not_tested
from ._parts import parts_of
from ._spec import Axis, Below, Entry, Mark, Panel, Results, Spec, no_values
from ._times import HUGE, Statistics, p_text
from .figure import Figure, of_study


@of_study
def cumulative_incidence(
    data: IntoDataFrame | None = None,
    *,
    time: str | Mapping[str, str] | None = None,
    event: Mapping[str, Any] | None = None,
    competing: Mapping[str, Any] | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    panels: str | None = None,
    pages: str | Sequence[str] | None = None,
    per_page: int | None = None,
    times: float | Sequence[float] | str | None = None,
    competing_curves: bool = False,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    display_unit: Literal["days", "weeks", "months", "years"] | None = None,
    empty: Literal["no"] | None = None,
    confidence: float | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw cumulative incidence curves in the presence of competing events.

    The curve is the percent of subjects with the event over time (Aalen-Johansen
    estimate). Use it if another event can prevent the event of interest, for example
    death before a relapse. 1 minus Kaplan-Meier would be too high in this case. The
    legend shows the events and the p-value of Gray's test of all groups.
    ``.add_comparison("hazard ratio (ci)", "p-value", reference="Placebo")`` prints the
    subdistribution hazard ratios of Fine and Gray, and Gray's test of each pair
    instead. To change a part, call the method with its name:
    ``.legend("upper left")``, ``.bands()``, ``.error_bars(times=[6, 12])``.

    Args:
        data: Data frame with one row for each subject.
        time: Variable with the time to the first event of any type, or to the last
            contact for subjects without an event.
        event: Condition that defines the event of interest, for example
            ``event={"status": 1}``. With a name, ``event={"Relapse": {"status": 1}}``,
            the axis and the notes use it.
        competing: Condition that defines the events after which the event of interest
            can no longer occur. Names work as in ``event``. Subjects with neither
            event are censored.
        by: Variable with the groups. Each gets a curve.
        id: Variable that identifies the subject.
        where: Selects rows, for example ``where={"PARAMCD": "RELAPSE"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        panels: Variable that splits the figure, one plot for each value.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        per_page: So many plots in one picture. The others are in the next pictures,
            with the same axes.
        times: Time, or list of times, at which the legend shows the cumulative
            incidence with its interval, in the unit of the axis, for example
            ``times=[12, 24]``.
        competing_curves: If ``True``, also draws the cumulative incidence of the
            competing events, as thin dashed lines.
        time_unit: Unit of the time in the data.
        display_unit: Unit to convert the times to. Requires ``time_unit``. A month has
            30.4375 days.
        empty: Meaning of an empty cell in the variables of ``event`` and ``competing``.
            Such a subject is censored, and a note counts them. ``"no"`` confirms that
            no event occurred, and removes the note.
        confidence: Confidence level of all intervals, between 0 and 1. Default: 0.95.
            It can also stand in a word: ``.add_stats("at 12 (90% ci)")``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
            One group may contain others: ``"Any dose": ["Low Dose", "High Dose"]``.
        total: Adds a curve for all subjects.
        labels: Labels for your variables.

    Returns:
        A `Figure`.

    Raises:
        InputError: A variable, a group or a value does not exist, or ``competing`` is
            missing.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"months": [2, 4, 5, 9], "end": [1, 2, 0, 1]})
        >>> plot = ts.plot.cumulative_incidence(
        ...     people, time="months", event={"end": 1}, competing={"end": 2}
        ... )
        >>> [float(v) for v in plot.numbers["incidence"]]
        [0.0, 0.25, 0.25, 0.25, 0.75]
    """
    main, name = _condition(event, "event=", {"status": 1})
    others, other = _condition(competing, "competing=", {"status": 2})
    said = {
        "time": time, "event": main[0], "by": by, "id": id, "where": where,
        "panels": panels, "empty": "no", "time_unit": time_unit,
        "display_unit": display_unit, "times": times, "confidence": confidence,
        "subject_data": subject_data, "levels": levels, "total": total or None,
        "labels": labels,
    }  # fmt: skip
    ask = _times.asked("cumulative_incidence", data, said)
    kind, unclear = _kinds(ask, main, others, empty)
    notes = _times.subject_notes(ask)
    names = [*(competing or ())] if other else ["Competing event"]
    for one, its in zip(others, names, strict=True):
        notes += every_condition(ask.data, one, its)
    if unclear:
        who = many(unclear, "subject")
        notes.append(f"Counted as censored: {who} with missing event status.")

    def figure(ask: Ask, level: float | None) -> Figure:
        return comparable(
            lambda how: Figure._of(
                _spec(ask, kind, (name, other), how, competing_curves, [*notes])
            ),
            ask.groups, statistics=("hazard ratio (ci)", P), tests=("gray",),
            level=level,
            at_level=lambda v: figure(replace(ask, confidence=v, memo={}), v),
        )  # fmt: skip

    return figure(ask, confidence)


# ---- reading


def _condition(
    said: Any, word: str, example: Mapping[str, Any]
) -> tuple[list[Mapping[str, Any]], str]:
    """The conditions, and the name that the user gave them."""
    if not isinstance(said, Mapping) or not said:
        more = ""
        if word == "competing=":
            more = (
                " Without competing events the right figure is "
                'ts.plot.survival(..., curve="events").'
            )
        raise InputError(
            f"cumulative_incidence(): {word} write the variable and the value that "
            f"mean it happened, {example}.{more}"
        )
    named = [isinstance(v, Mapping) for v in said.values()]
    if not any(named):
        return [said], ""
    if not all(named):
        raise InputError(f"{word} write a name for all events, or for none.")
    if word == "event=" and len(said) > 1:
        raise InputError("event=: one event. The others belong in competing=.")
    return [*said.values()], " or ".join(map(str, said))


def _kinds(
    ask: Ask, main: Sequence[Mapping[str, Any]], others: Sequence[Mapping[str, Any]],
    empty: str | None,
) -> tuple[Any, int]:  # fmt: skip
    """0 censored, 1 the event, 2 a competing one. And how many are unclear."""
    from .._ask import event_of

    data = ask.data
    if empty is not None and empty != "no":
        event_of(data, main[0], empty)  # says what is right
    times = tables.times_of(ask)
    first = times.happened
    second = np.logical_or.reduce([data.where(one, "competing=") for one in others])
    if (both := np.flatnonzero(first & second)).size:
        subject = int(ask.rows.subject[both[0]])
        who = _read.subject_names(ask)[subject] if subject >= 0 else "?"
        raise InputError(
            f"{many(len(both), 'row')} {'is' if len(both) == 1 else 'are'} both event= "
            f"and competing=, the first is of subject {who}. Only one event can be the "
            "first."
        )
    kind = np.where(first, 1, np.where(second, 2, 0))
    if empty:
        return kind, 0
    used = np.zeros(data.count, bool)
    for block in ask.blocks():
        for rows in group_masks(ask, block).values():
            used |= rows & times.known
    unknown = np.logical_or.reduce([_nothing(data, one) for one in (*main, *others)])
    return kind, int((used & (kind == 0) & unknown).sum())


def _nothing(data: Data, said: Mapping[str, Any]) -> Mask:
    out: Mask = np.logical_or.reduce([data.codes(name)[0] < 0 for name in said])
    return out


# ---- the statistics


@dataclass(frozen=True)
class _Line:
    """One group in one panel."""

    panel: str
    group: Group
    name: str
    time: Any
    kind: Any
    curve: Any
    other: Any
    """The curve of the competing events, if it is drawn."""


def _lines(ask: Ask, kind: Any, other: bool) -> list[_Line]:
    from ..stat.competing import cumulative_incidence as estimate

    times = tables.times_of(ask)
    out = []
    for block in ask.blocks():
        masks = group_masks(ask, block)
        for g in ask.groups:
            rows = masks[g.key] & times.known
            if not rows.any():
                continue
            t, k = times.time[rows], kind[rows]
            one, two = (
                estimate(t, k, cause=c, confidence=ask.confidence) if wanted else None
                for c, wanted in ((1, True), (2, other))
            )
            out.append(_Line(block.label, g, ", ".join(g.names), t, k, one, two))
    return out


def _count(out: Statistics, line: _Line) -> None:
    events, others = line.curve.total_events, int(line.curve.competing.sum())
    at = (line.panel, line.name)
    out.show(at, "events", f"{events} / {line.curve.n}")
    out.show(at, "competing", str(others))
    for name, many_ in (
        ("subjects", line.curve.n), ("events", events), ("competing", others),
        ("censored", line.curve.n - events - others),
    ):  # fmt: skip
        out.add(at, name, many_, str(many_))


def _compare(
    out: Statistics, lines: Sequence[_Line], ref: Group, level: float,
    said: Sequence[str],
) -> int:  # fmt: skip
    """Each group with the reference. Gives the number of pairs."""
    from ..stat.competing import fine_gray, gray_test

    count = 0
    first = next((v for v in lines if v.group.key == ref.key), None)
    if first is None:
        for line in lines:
            if (line.group.members & ref.members).any():
                continue
            for word in said:
                if word != P or line.group.kind == SINGLE:
                    at = (line.panel, line.name)
                    out.show(at, word, "NE")
                    out.add(at, word, None, "NE", ", ".join(ref.names))
        return 0
    ratio = "hazard ratio" in said
    if ratio:
        out.show((first.panel, first.name), "hazard ratio", "Reference")
    for line in lines:
        if (line.group.members & ref.members).any():
            continue
        time = np.concatenate([line.time, first.time])
        kind = np.concatenate([line.kind, first.kind])
        treated = np.repeat([1, 0], [len(line.time), len(first.time)])
        count += 1
        at = (line.panel, line.name)
        if ratio:
            found = fine_gray(time, kind, treated, confidence=level)
            out.estimate(
                at, "hazard ratio", found, 2, most=HUGE, versus=first.name,
                method="Fine-Gray model",
            )  # fmt: skip
        if P not in said or line.group.kind != SINGLE:
            continue
        p = gray_test(time, kind, treated).p_value
        out.p_value(at, p, first.name, "Gray's test")
    return count


def _overall(out: Statistics, lines: Sequence[_Line]) -> None:
    """One test of all groups. Added groups share subjects, so they are not in it."""
    from ..stat.competing import gray_test

    single = [v for v in lines if v.group.kind == SINGLE]
    if len(single) < 2:
        return
    code = np.repeat(np.arange(len(single)), [len(v.time) for v in single])
    time, kind = (
        np.concatenate([getattr(v, k) for v in single]) for k in ("time", "kind")
    )
    p = gray_test(time, kind, code).p_value
    text = p_text(p)
    sign = "p " if text[0] in "<>" else "p = "
    out.whole.setdefault(P, {})[single[0].panel] = sign + text
    out.add((single[0].panel, "All"), P, p, text, None, "Gray's test")


# ---- the picture


def _spec(
    ask: Ask, kind: Any, names: tuple[str, str], how: Comparison | None, both: bool,
    notes: list[str],
) -> Spec:  # fmt: skip
    ref = ask.people.group(how.to) if how else None
    said = how.statistics if how else ()
    times = tables.times_of(ask)
    lines = _lines(ask, kind, both)
    groups = tuple(dict.fromkeys(v.name for v in lines))
    panels = list(dict.fromkeys(v.panel for v in lines)) or [""]
    look = styles(groups, places=ask.people.places)
    level = ci(ask.confidence)
    done, pairs = Statistics(), 0
    for panel in panels:
        here = [v for v in lines if v.panel == panel]
        for line in here:
            _count(done, line)
            for t in times.at:
                done.estimate(
                    (panel, line.name), f"at {t:g}", line.curve.at(t)[0], 1,
                    percent=True, sign="%", method="Aalen-Johansen",
                )  # fmt: skip
        if ref is None:
            _overall(done, here)
        else:
            pairs += _compare(done, here, ref, ask.confidence, said)
    main, other = names
    estimates = "Aalen-Johansen estimates"
    about_ci = f"{estimates} with {level} (log-log method)."
    about: dict[str, tuple[str, ...]] = {}
    if lines:
        notes += [about_ci, _times.NE]
    if other:
        notes.append(f"Competing event: {other}.")
    if pairs:
        text = "subdistribution hazard, Fine-Gray model"
        text += "; separate model for each pair of groups" if pairs > 1 else ""
        about |= {f"Hazard ratio: {text}.": ("hazard ratio",),
                  "p-value: Gray's test.": (P,)}  # fmt: skip
        apart = [g for g in ask.groups if ref and not (g.members & ref.members).any()]
        if note := not_tested(apart):
            about[note] = (P,)
    if ref is not None and (note := _read.not_compared(ref, list(ask.groups))):
        about[note] = ("hazard ratio", P)
    if done.whole:
        about["Gray's test: overall comparison of all groups."] = (P,)
    heads = {"events": "Events / N", "competing": "Competing"}
    at, near = _times.at_times(times.at, times.unit, "Until", level)
    heads |= at
    if ref is not None:
        both_heads = {"hazard ratio": f"Hazard ratio ({level})", P: "p-value"}
        seen = {k for texts in done.texts.values() for k in texts}
        heads |= {k: v for k, v in both_heads.items() if k in seen}
    elif done.whole:
        heads[P] = "Gray's test"
    curves = {(v.panel, v.name): v.curve for v in lines}

    def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
        return _times.counted(curves.get((panel, group)), word, at)

    def intervals(panel: str, at: Sequence[float]) -> list[Mark]:
        here = {
            g: (c.time, 100 * c.conf_low, 100 * c.conf_high)
            for g in groups if (c := curves.get((panel, g)))
        }  # fmt: skip
        return _times.error_bars(here, {g: look[g].line for g in groups}, at)

    last = max([0.0, *(float(c.time[-1]) for c in curves.values())]) or 1.0
    x = _times.time_axis(times, last)
    share = "With the event (%)" if both or not main else f"{main} (%)"
    y = _y_axis(lines, share)
    if both and lines:
        both_names = (main or "Event", other or "Competing event")
        kinds = [Entry(n, "lines", "", {**_OF_KIND[i], "color": INK})
                 for i, n in enumerate(both_names)]  # fmt: skip
    else:
        kinds = []
    censored = [_times.CENSORED] if any(
        c.censored.sum() for c in curves.values()) else []  # fmt: skip
    alt = f"Cumulative incidence of {main or 'the event'}, {x.label}, "
    alt += _read.groups_text(groups)
    return Spec(
        "cumulative_incidence", parts_of("cumulative_incidence"),
        tuple(
            Panel(p, tuple(m for v in lines if v.panel == p for m in _marks(v, look))
                  or (no_values(x, y),), x, y)
            for p in panels
        ),
        groups=groups,
        entries=(
            *(Entry(g, "lines", g, _times.line_look(look[g])) for g in groups),
            *kinds, *censored,
        ),
        results=Results(
            heads, done.texts,
            tuple(k for k in heads if k in near or k not in at) if lines else (),
            {k: v for k, v in _NEEDS.items() if k not in heads},
            about, done.whole, tuple(k for k in said if k in heads),
        ),
        below=Below(
            {**_times.AT_RISK, "competing": "Cumulative competing events"},
            count, groups, ("at risk",),
        ),
        notes=_times.in_order([*notes, *about]), alt=alt if lines else "No data",
        numbers=tuple(r for v in lines for r in _rows(v)),
        statistics=tuple(done.rows), data=ask.data, intervals_at=intervals, level=level,
        without_interval={about_ci: f"{estimates}."},
    )  # fmt: skip


_NEEDS = {
    "at": _times.NEEDS_TIME, "incidence": _times.NEEDS_TIME, P: "groups, by=",
    "hazard ratio": "a comparison. Write "
    '.add_comparison("hazard ratio (ci)", reference="Placebo")',
}  # fmt: skip
"""What a statistic needs that is not there."""

_OF_KIND: tuple[dict[str, Any], dict[str, Any]] = (
    {"linestyle": "-", "linewidth": 1.6},
    {"linestyle": (4, 2), "linewidth": 1.0},
)
"""The line of the event, and that of a competing one."""


def _y_axis(lines: Sequence[_Line], label: str) -> Axis:
    curves = [c for v in lines for c in (v.curve, v.other) if c is not None]
    top = max([5.0, *(100 * float(c.incidence[-1]) for c in curves)])
    ends = [100 * v.curve.conf_high for v in lines]
    high = max([0.0, *(float(np.nanmax(h)) for h in ends if not np.isnan(h).all())])
    return Axis(
        label, low=0.0, high=min(100.0, 1.04 * top), exact=True, most=6, grid=True,
        percent=True, reach={"bands": high, "error_bars": high},
    )  # fmt: skip


def _marks(line: _Line, look: Mapping[str, Style]) -> list[Mark]:
    c, g, own = line.curve, line.name, look[line.name]
    share = 100 * c.incidence
    out = [
        Mark("bands", "area", c.time, _times.held(100 * c.conf_low),
             y2=_times.held(100 * c.conf_high), group=g, own={"color": own.line},
             steps=True),
        Mark("lines", "line", c.time, share, group=g, steps=True, tip=g,
             own=_times.line_look(own)),
    ]  # fmt: skip
    if line.other is not None:
        thin = {"color": own.line, **_OF_KIND[1]}
        out.append(
            Mark("lines", "line", line.other.time, 100 * line.other.incidence, group=g,
                 steps=True, tip=g, own=thin)
        )  # fmt: skip
    return [*out, *_times.censored(c, share, g, own.line)]


def _rows(line: _Line) -> list[dict[str, Any]]:
    return [
        {
            "panel": line.panel, "group": line.name, "event": event,
            "time": float(c.time[i]), "at_risk": int(c.at_risk[i]),
            "events": int(c.events[i]), "competing": int(c.competing[i]),
            "censored": int(c.censored[i]), "incidence": float(c.incidence[i]),
            "conf_low": float(c.conf_low[i]), "conf_high": float(c.conf_high[i]),
            "drawn": 100 * float(c.incidence[i]),
            "drawn_low": 100 * float(c.conf_low[i]),
            "drawn_high": 100 * float(c.conf_high[i]),
        }
        for event, c in (("event", line.curve), ("competing", line.other))
        if c is not None
        for i in range(len(c.time))
    ]  # fmt: skip
