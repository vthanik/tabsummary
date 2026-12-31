"""How many had an event over time, when another event can come first."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _print
from .. import _survival as tables
from .._ask import Ask
from .._data import Data, Mask
from .._errors import InputError
from .._groups import SINGLE, Group, many
from .._old_plot import _read
from .._old_plot._colors import INK, Style, styles
from .._summary import _group_masks
from .._words import ci
from . import _times
from ._parts import parts_of
from ._spec import Axis, Below, Entry, Mark, Panel, Results, Spec, no_values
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
    panels: str | None = None,
    compare: str | bool | None = None,
    at: float | None = None,
    competing_curves: bool = False,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    empty: Literal["no"] | None = None,
    confidence: float | None = None,
    out_of: Any = None,
    levels: Mapping[str, Any] | None = None,
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw cumulative incidence curves in the presence of competing events.

    The curve is the percent of subjects with the event over time (Aalen-Johansen
    estimate). Use it if another event can prevent the event of interest, for example
    death before a relapse. 1 minus Kaplan-Meier would be too high in this case. The
    legend shows the events and the p-value of Gray's test. To change a part, call the
    method with its name: ``.legend("upper left")``, ``.bands()``,
    ``.intervals(at=[6, 12])``.

    Args:
        data: Data frame with one row for each subject.
        time: Column with the time to the first event of any type, or to the last
            contact for subjects without an event.
        event: Condition that defines the event of interest, for example
            ``event={"status": 1}``. With a name, ``event={"Relapse": {"status": 1}}``,
            the axis and the notes use it.
        competing: Condition that defines the events after which the event of interest
            can no longer occur. Names work as in ``event``. Subjects with neither
            event are censored.
        by: Column with the groups. Each gets a curve.
        id: Column that identifies the subject.
        where: Selects rows, for example ``where={"PARAMCD": "RELAPSE"}``.
        panels: Column that splits the figure, one plot for each value.
        compare: Reference group for the subdistribution hazard ratios of Fine and Gray
            and for Gray's test of each pair. ``True`` uses the first group. Default:
            one test of all groups.
        at: Time at which the legend shows the cumulative incidence with its interval,
            in the unit of the axis.
        competing_curves: If ``True``, also draws the cumulative incidence of the
            competing events, as thin dashed lines.
        time_unit: Unit of the time in the data.
        show_in: Unit to convert the times to. Requires ``time_unit``. A month has
            30.4375 days.
        empty: Meaning of an empty cell in the columns of ``event`` and ``competing``.
            Such a subject is censored, and a note counts them. ``"no"`` confirms that
            no event occurred, and removes the note.
        confidence: Confidence level, between 0 and 1. Default: 0.95.
        out_of: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
        pool: Adds a curve that combines groups.
        total: Adds a curve for all subjects.
        labels: Labels for your columns.

    Returns:
        A `Figure`.

    Raises:
        InputError: A column, a group or a value does not exist, or ``competing`` is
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
    if at is not None and not (
        isinstance(at, int | float) and not isinstance(at, bool) and 0 <= at < np.inf
    ):
        raise InputError(f"at=: write one time, for example at=12, not {at!r}.")
    said = {
        "time": time, "event": main[0], "by": by, "id": id, "where": where,
        "within": panels, "empty": "no", "time_unit": time_unit, "show_in": show_in,
        "at": at, "confidence": confidence, "out_of": out_of, "levels": levels,
        "pool": pool, "total": total or None, "labels": labels,
    }  # fmt: skip
    result = _times.asked("cumulative_incidence", data, said)
    ask = result._ask
    kind, unclear = _kinds(ask, main, others, empty)
    ref = None
    if compare is not None and compare is not False:
        if len(ask.groups) < 2:
            raise InputError("compare=: there is only one group. Name groups with by=.")
        first = ask.groups[0]
        ref = first if compare is True else ask.people.group(compare, "compare=")
    notes = _times.subject_notes(result)
    if unclear:
        who = many(unclear, "subject")
        notes.append(f"Counted as censored: {who} with missing event status.")
    return Figure._of(_spec(ask, kind, (name, other), at, ref, competing_curves, notes))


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
                "ts.plot.survival(..., one_minus=True)."
            )
        raise InputError(
            f"cumulative_incidence(): {word} write the column and the value that mean "
            f"it happened, {example}.{more}"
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
        for rows in _group_masks(ask, block).values():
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
        masks = _group_masks(ask, block)
        for g in ask.groups:
            rows = masks[g.key] & times.known
            if not rows.any():
                continue
            t, k = times.time[rows], kind[rows]
            one, two = (
                estimate(t, k, cause=c, confidence=ask.confidence) if wanted else None
                for c, wanted in ((1, True), (2, other))
            )
            out.append(
                _Line(", ".join(block.labels), g, ", ".join(g.names), t, k, one, two)
            )
    return out


class _Statistics:
    """All that is calculated: once as text for the legend, once as rows."""

    def __init__(self) -> None:
        self.texts: dict[tuple[str, str], dict[str, str]] = {}
        self.whole: dict[str, dict[str, str]] = {}
        self.rows: list[dict[str, Any]] = []

    def add(
        self, panel: str, group: str, name: str, value: float, text: str,
        versus: str | None = None, method: str | None = None,
    ) -> None:  # fmt: skip
        self.rows.append(
            {
                "panel": panel, "group": group, "statistic": name,
                "value": float(value), "text": text, "versus": versus,
                "method": method,
            }
        )  # fmt: skip

    def count(self, line: _Line) -> None:
        events, others = line.curve.total_events, int(line.curve.competing.sum())
        print_ = self.texts.setdefault((line.panel, line.name), {})
        print_ |= {"events": f"{events} / {line.curve.n}", "competing": str(others)}
        for name, many_ in (
            ("subjects", line.curve.n), ("events", events), ("competing", others),
            ("censored", line.curve.n - events - others),
        ):  # fmt: skip
            self.add(line.panel, line.name, name, many_, str(many_))

    def ratio(
        self, line: _Line, name: str, found: Any, decimals: int, sign: str,
        versus: str | None, method: str,
    ) -> None:  # fmt: skip
        """An estimate with its limits: ``23.8% (11.6, 38.4)``."""
        scale = 100 if sign else 1
        parts = [scale * v for v in (found.estimate, found.conf_low, found.conf_high)]
        words = [_text(v, decimals) for v in parts]
        head = words[0] + sign * (parts[0] == parts[0])
        both = ", ".join(words[1:])
        limits = parts[1] == parts[1] or parts[2] == parts[2]
        self.texts[line.panel, line.name][name] = f"{head} ({both})" if limits else head
        at = (line.panel, line.name)
        self.add(*at, name, parts[0], words[0], versus, method)
        for end, value in zip(("ci low", "ci high"), parts[1:], strict=True):
            self.add(*at, f"{name} {end}", value, both, versus, method)


def _text(value: float, decimals: int) -> str:
    if value != value:
        return "NE"
    return ">999.99" if value >= 1000 else _print.rounded(value, decimals)


def _compare(out: _Statistics, lines: Sequence[_Line], ref: Group, level: float) -> int:
    """Each group with the reference. Gives the number of pairs."""
    from ..stat.competing import fine_gray, gray_test

    count = 0
    first = next((v for v in lines if v.group.key == ref.key), None)
    if first is None:
        return 0
    out.texts[first.panel, first.name]["hazard ratio"] = "Reference"
    for line in lines:
        if (line.group.members & ref.members).any():
            continue
        time = np.concatenate([line.time, first.time])
        kind = np.concatenate([line.kind, first.kind])
        treated = np.repeat([1, 0], [len(line.time), len(first.time)])
        found = fine_gray(time, kind, treated, confidence=level)
        out.ratio(line, "hazard ratio", found, 2, "", first.name, "Fine-Gray model")
        p = gray_test(time, kind, treated).p_value
        text = "NE" if p is None or p != p else _print.p_value(p, ".3f")
        out.texts[line.panel, line.name]["p"] = text
        value = np.nan if p is None else p
        out.add(line.panel, line.name, "p", value, text, first.name, "Gray's test")
        count += 1
    return count


def _overall(out: _Statistics, lines: Sequence[_Line]) -> None:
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
    known = p is not None and p == p
    text = _print.p_value(p, ".3f") if known and p is not None else "NE"
    sign = "p " if text[0] in "<>" else "p = "
    out.whole.setdefault("p", {})[single[0].panel] = sign + text
    value = p if known and p is not None else np.nan
    out.add(single[0].panel, "All", "p", value, text, None, "Gray's test")


# ---- the picture


def _spec(
    ask: Ask, kind: Any, names: tuple[str, str], at: float | None, ref: Group | None,
    both: bool, notes: list[str],
) -> Spec:  # fmt: skip
    times = tables.times_of(ask)
    lines = _lines(ask, kind, both)
    groups = tuple(dict.fromkeys(v.name for v in lines))
    panels = list(dict.fromkeys(v.panel for v in lines)) or [""]
    look = styles(groups, places=ask.people.places)
    level = ci(ask.confidence)
    done, pairs = _Statistics(), 0
    for panel in panels:
        here = [v for v in lines if v.panel == panel]
        for line in here:
            done.count(line)
            if at is not None:
                done.ratio(line, "incidence", line.curve.at(at)[0], 1, "%", None,
                           "Aalen-Johansen")  # fmt: skip
        if ref is None:
            _overall(done, here)
        else:
            pairs += _compare(done, here, ref, ask.confidence)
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
                  "p-value: Gray's test.": ("p",)}  # fmt: skip
    if ref is not None and (note := _read.not_compared(ref, list(ask.groups))):
        about[note] = ("hazard ratio", "p")
    if done.whole:
        about["Gray's test: overall comparison of all groups."] = ("p",)
    heads = {"events": "Events / N", "competing": "Competing"}
    if at is not None:
        unit = f" {times.unit[:-1] if at == 1 else times.unit}" if times.unit else ""
        heads["incidence"] = f"Until {at:g}{unit} ({level})"
    if pairs:
        heads |= {"hazard ratio": f"Hazard ratio ({level})", "p": "p-value"}
    elif done.whole:
        heads["p"] = "Gray's test"
    curves = {(v.panel, v.name): v.curve for v in lines}

    def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
        return _times.counted(curves.get((panel, group)), word, at)

    def intervals(panel: str, at: Sequence[float]) -> list[Mark]:
        here = {
            g: (c.time, 100 * c.conf_low, 100 * c.conf_high)
            for g in groups if (c := curves.get((panel, g)))
        }  # fmt: skip
        return _times.intervals(here, {g: look[g].line for g in groups}, at)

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
    many_ = "1 group" if len(groups) == 1 else f"{len(groups)} groups"
    alt = f"Cumulative incidence of {main or 'the event'}, {many_}"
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
            heads, done.texts, tuple(heads) if lines else (),
            {k: v for k, v in _NEEDS.items() if k not in heads},
            about, done.whole,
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
    "incidence": "a time, at=12", "p": "groups, by=",
    "hazard ratio": "a group to compare with, compare=",
}  # fmt: skip
"""What a statistic needs that is not there."""

_OF_KIND: tuple[dict[str, Any], dict[str, Any]] = (
    {"linestyle": "-", "linewidth": 1.6},
    {"linestyle": (0, (4, 2)), "linewidth": 1.0},
)
"""The line of the event, and that of a competing one."""


def _y_axis(lines: Sequence[_Line], label: str) -> Axis:
    curves = [c for v in lines for c in (v.curve, v.other) if c is not None]
    top = max([5.0, *(100 * float(c.incidence[-1]) for c in curves)])
    ends = [100 * v.curve.conf_high for v in lines]
    high = max([0.0, *(float(np.nanmax(h)) for h in ends if not np.isnan(h).all())])
    return Axis(
        label, low=0.0, high=min(100.0, 1.04 * top), exact=True, most=6, grid=True,
        percent=True, reach={"bands": high, "intervals": high},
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
        }
        for event, c in (("event", line.curve), ("competing", line.other))
        if c is not None
        for i in range(len(c.time))
    ]  # fmt: skip
