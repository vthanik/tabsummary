"""The Kaplan-Meier curve. All numbers come from the table `ts.survival`."""

from __future__ import annotations

import re
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _survival as tables
from .._data import Floats
from .._errors import InputError
from .._print import rounded
from .._result import Result
from .._steps import Look
from . import _read, _times
from ._colors import Style, styles
from ._parts import parts_of
from ._spec import Axis, Below, Entry, Mark, Panel, Results, Spec, no_values
from .figure import Figure, of_study


@of_study
def survival(
    data: IntoDataFrame | Result | None = None,
    *,
    time: str | Mapping[str, str] | None = None,
    event: Mapping[str, Any] | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    where: Mapping[str, Any] | None = None,
    panels: str | None = None,
    compare: str | bool | None = None,
    at: float | Sequence[float] | str | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    one_minus: bool = False,
    empty: Literal["no"] | None = None,
    method: Literal["log-log", "log", "plain"] | None = None,
    confidence: float | None = None,
    out_of: Any = None,
    levels: Mapping[str, Any] | None = None,
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw Kaplan-Meier curves with the numbers at risk.

    The curve is the percent of subjects without the event over time. The legend shows
    the events, the median and, with ``compare``, the hazard ratio and the p-value of
    the log-rank test. To change a part, call the method with its name:
    ``.legend("upper right")``, ``.bands()``, ``.axis_table("at risk", "events")``.

    Args:
        data: Data frame with one row for each subject, or a table of ``ts.survival``.
        time: Column with the time to the event, or to the last contact for subjects
            without the event.
        event: Condition that defines the event, for example ``event={"died": 1}``. All
            other subjects are censored.
        by: Column with the groups. Each gets a curve.
        id: Column that identifies the subject.
        where: Selects rows, for example ``where={"PARAMCD": "OS"}``.
        panels: Column that splits the figure, one plot for each value.
        compare: Reference group for the hazard ratios and the log-rank test. ``True``
            uses the first group.
        at: Time, or list of times, at which the legend shows the percent without the
            event with its interval, in the unit of the axis, for example
            ``at=[12, 24]``.
        time_unit: Unit of the time in the data.
        show_in: Unit to convert the times to. Requires ``time_unit``. A month has
            30.4375 days.
        one_minus: If ``True``, draws the percent with the event, which rises from 0%.
        empty: Meaning of an empty cell in the column of ``event``. ``"no"``: the event
            did not occur.
        method: Transformation for the confidence intervals of the curve and the median.
        confidence: Confidence level, between 0 and 1. Default: 0.95.
        out_of: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups and panels.
        pool: Adds a curve that combines groups.
        total: Adds a curve for all subjects.
        labels: Labels for your columns.

    Returns:
        A `Figure`.

    Raises:
        InputError: A column, a group or a value does not exist.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"months": [2, 4, 5, 9], "died": [1, 1, 0, 1]})
        >>> plot = ts.plot.survival(people, time="months", event={"died": 1})
        >>> [round(v, 2) for v in plot.numbers["survival"]]
        [1.0, 0.75, 0.5, 0.5, 0.0]
    """
    said = {
        "time": time, "event": event, "by": by, "id": id, "where": where,
        "within": panels, "empty": empty, "at": at, "time_unit": time_unit,
        "show_in": show_in,
        "method": method, "confidence": confidence, "out_of": out_of, "levels": levels,
        "pool": pool, "total": total or None, "labels": labels,
    }  # fmt: skip
    said = {k: v for k, v in said.items() if v is not None}
    if isinstance(data, Result):
        if said:
            word = next(iter(said)).replace("within", "panels")
            raise InputError(
                f"survival(): the table knows its data already. Write {word}= in "
                "ts.survival(...)."
            )
        result = data
        if result._ask.name != "survival":
            raise InputError(
                "survival(): this table has no times. Make it with ts.survival."
            )
    else:
        result = _times.asked("survival", data, said)
    if compare is not None and compare is not False:
        result = result.compare(None if compare is True else compare).p_values()
    # The figure puts in the decimal mark, once, at the very end.
    return Figure._of(_spec(result._marked("."), one_minus))


HEADS = {
    "events": "Events / N", "median": "Median", "hazard ratio": "Hazard ratio",
    "p": "p-value",
}  # fmt: skip


def _spec(result: Result, one_minus: bool) -> Spec:
    asked = result._ask
    times = tables.times_of(asked)
    counted = _numbers(result, one_minus)
    printed = _printed(result, counted)
    refs = _references(result)
    ref = refs if len(refs) == 1 else set()
    blocks = {b.text: ", ".join(b.labels) for b in asked.blocks()}
    curves: dict[tuple[str, str], Any] = {}
    texts: dict[tuple[str, str], dict[str, str]] = {}
    for one in tables.curves(asked):
        if not one.curve.n:
            continue
        name, panel = ", ".join(one.group.names), blocks[one.within]
        curves[panel, name] = one.curve
        texts[panel, name] = _cells(
            one.curve, printed.get((one.within, one.group.key), {}),
            one.group.key in ref,
        )  # fmt: skip
    names = tuple(dict.fromkeys(g for _, g in curves))
    look = styles(names, places=asked.people.places)
    last = max([0.0, *(float(c.time[-1]) for c in curves.values())]) or 1.0
    share = "With the event (%)" if one_minus else "Without the event (%)"
    x = _times.time_axis(times, last)
    y = Axis(share, low=0.0, high=100.0, exact=True, most=5, grid=True, percent=True)
    panels = list(dict.fromkeys(p for p, _ in curves)) or [""]
    rows: list[dict[str, Any]] = []
    out = []
    for panel in panels:
        marks: list[Mark] = []
        for g in names:
            if (panel, g) in curves:
                c = curves[panel, g]
                marks += _marks(c, g, look[g], one_minus)
                rows += _rows(c, panel, g, one_minus)
        out.append(Panel(panel, tuple(marks) or (no_values(x, y),), x, y))

    def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
        return _times.counted(curves.get((panel, group)), word, at)

    compared = [s for s in ("hazard ratio", "p") if any(s in t for t in texts.values())]
    level = f"{100 * asked.confidence:g}% CI"
    at, near = _times.at_times(times.at, times.unit, "At", level)
    known = {
        "events": HEADS["events"], "median": f"{HEADS['median']} ({level})", **at,
        **{k: HEADS[k] + f" ({level})" * (k != "p") for k in compared},
    }  # fmt: skip

    def intervals(panel: str, at: Sequence[float]) -> list[Mark]:
        here = {
            g: (c.time, *_limits(c, one_minus)[1:])
            for g in names if (c := curves.get((panel, g)))
        }  # fmt: skip
        return _times.intervals(here, {g: look[g].line for g in names}, at)

    need = "a comparison, compare= (a table: .compare())" if len(refs) < 2 else (
        "one group to compare with, and this table has several")  # fmt: skip
    notes = [n for n in result.notes if len(names) > 1 or not n.startswith("p-value:")]
    about: dict[str, tuple[str, ...]] = {
        n: (k,)
        for k, head in (("hazard ratio", "Hazard ratio: "), ("p", "p-value: "))
        for n in notes if n.startswith(head)
    }  # fmt: skip
    if ref:
        (group,) = (g for g in asked.groups if g.key in ref)
        if note := _read.not_compared(group, list(asked.groups)):
            notes.append(note)
            about[note] = ("hazard ratio", "p")
    if at:
        what = "with" if one_minus else "without"
        notes.append(note := f"At a given time: percentage {what} the event.")
        about[note] = tuple(at)
    results = Results(
        known, texts,
        tuple(k for k in known if k in near or k not in at) if curves else (),
        dict.fromkeys(("at", "event-free", "survival"), _times.NEEDS_TIME)
        | {k: "the p-values of the table: .compare(...).p_values()"
         if k == "p" and "hazard ratio" in known else need
         for k in ("hazard ratio", "p") if k not in known},
        about,
    )  # fmt: skip
    censored = any(c.censored.sum() for c in curves.values())
    entries = [Entry(g, "lines", g, _times.line_look(look[g])) for g in names]
    if censored:
        entries.append(_times.CENSORED)
    if one_minus:
        notes.append(
            "Percentage with the event = 100% minus the Kaplan-Meier estimate."
        )
    many = "1 group" if len(names) == 1 else f"{len(names)} groups"
    return Spec(
        "survival", parts_of("survival"), tuple(out), groups=names,
        entries=tuple(entries), results=results,
        below=Below(_times.AT_RISK, count, names, ("at risk",)), notes=tuple(notes),
        alt=f"Kaplan-Meier curves of {times.label}, {many}" if curves else "No data",
        numbers=tuple(rows), statistics=tuple(_statistics(result, blocks, counted)),
        data=asked.data, intervals_at=intervals,
        level=f"{100 * asked.confidence:.10g}% CI",
        without_interval={n: re.sub(r" with .* CI \(.*\)\.$", ".", n) for n in notes
                          if n.startswith("Kaplan-Meier estimates")},
    )  # fmt: skip


def _marks(c: Any, group: str, look: Style, one_minus: bool) -> list[Mark]:
    share, low, high = _limits(c, one_minus)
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


def _limits(c: Any, one_minus: bool) -> tuple[Floats, Floats, Floats]:
    share, low, high = (100 * v for v in (c.survival, c.conf_low, c.conf_high))
    return (100 - share, 100 - high, 100 - low) if one_minus else (share, low, high)


def _rows(c: Any, panel: str, group: str, one_minus: bool) -> list[dict[str, Any]]:
    share = _limits(c, one_minus)[0]
    return [
        {
            "panel": panel, "group": group, "time": float(c.time[i]),
            "at_risk": int(c.at_risk[i]), "events": int(c.events[i]),
            "censored": int(c.censored[i]), "survival": float(c.survival[i]),
            "conf_low": float(c.conf_low[i]), "conf_high": float(c.conf_high[i]),
            "drawn": float(share[i]),
        }
        for i in range(len(c.time))
    ]  # fmt: skip


def _references(result: Result) -> set[str]:
    """The groups that others are compared with."""
    rows = result._board.numbers
    return {str(r["versus"]) for r in rows if r.get("table") == "compare"}


def _numbers(result: Result, one_minus: bool) -> list[Mapping[str, Any]]:
    """Every number as the table prints it, those of a time with the name ``at 12``."""
    asked = replace(result._ask, options={**result._ask.options, "across": None})
    plain = Result(result._make, asked, tables.look_of(Look()))
    out: list[Mapping[str, Any]] = []
    for table in (plain, result):
        rows = table._board.numbers
        for row in _turned(rows) if one_minus else rows:
            what, at = str(row["statistic"]), row.get("level")
            if row.get("table") == "survival" and at is not None:
                own = what.startswith("event-free")  # others are "at risk at 12"
                new = what.replace("event-free", f"at {at}") if own else None
                row = {**row, "statistic": new or f"{what} at {at}", "level": None}
            out.append(row)
    return out


def _turned(rows: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    """100% minus each percentage at a time. The lower limit becomes the upper one."""

    def key(row: Mapping[str, Any], what: str) -> tuple[Any, ...]:
        return row.get("within"), row.get("group"), row.get("level"), what

    value = {key(r, r["statistic"]): r["value"] for r in rows}
    both = ("event-free ci high", "event-free ci low")
    ends = {"event-free": ("event-free",), both[0]: both, both[1]: both}
    out = []
    for row in rows:
        if row["value"] is not None and (of := ends.get(str(row["statistic"]))):
            new = [100 - value[key(row, end)] for end in of]
            left = iter(new)

            def turned(found: re.Match[str], left: Iterator[float] = left) -> str:
                return rounded(next(left), len(found[1] or ""))

            text = re.sub(r"\d+(?:\.(\d+))?", turned, str(row["text"]))
            which = -1 if str(row["statistic"]).endswith("high") else 0
            row = {**row, "value": new[which], "text": text}
        out.append(row)
    return out


def _printed(
    result: Result, numbers: Sequence[Mapping[str, Any]]
) -> dict[tuple[str, str], dict[str, str]]:
    """Every statistic as the table prints it, by part and group."""
    several = len(_references(result)) > 1
    out: dict[tuple[str, str], dict[str, str]] = {}
    for row in numbers:
        if row.get("table") in ("compare", "p_values") and several:
            continue  # every group with every other has no place in a figure
        if row.get("level") is None and row.get("text"):
            own = out.setdefault((row.get("within") or "", str(row["group"])), {})
            own[str(row["statistic"])] = str(row["text"])
    return out


def _cells(curve: Any, printed: Mapping[str, str], reference: bool) -> dict[str, str]:
    def both(name: str) -> str:
        inside = printed.get(f"{name} ci low", "")
        alone = inside in ("", printed.get(name))
        return printed[name] if alone else f"{printed[name]} ({inside})"

    out = {"events": f"{curve.total_events} / {curve.n}"}
    ranges = re.compile(r"median|hazard ratio|at \d\S*")
    out |= {k: both(k) for k in printed if ranges.fullmatch(k)}
    if "p" in printed:
        out["p"] = printed["p"]
    if reference:
        out["hazard ratio"] = "Reference"
    return {k: re.sub(r"\s+", " ", v) for k, v in out.items()}


def _statistics(
    result: Result, blocks: Mapping[str, str], numbers: Sequence[Mapping[str, Any]]
) -> list[dict[str, Any]]:
    """All statistics, not rounded, with their text: the rows of ``.results``."""
    names = {g.key: ", ".join(g.names) for g in result._ask.groups}
    out: dict[tuple[Any, ...], dict[str, Any]] = {}
    counted = ""
    for row in numbers:
        key, what = str(row.get("group")), str(row.get("statistic"))
        if what in ("events", "censored"):
            counted = what
        elif what == "percent":  # it stands behind its count
            what = f"{counted} percent"
        one = {
            "panel": blocks.get(row.get("within") or "", ""),
            "group": names.get(key, key), "statistic": what,
            "value": row.get("value"), "text": row.get("text"),
            "versus": names.get(str(row.get("versus"))),
            "method": row.get("method"),
        }  # fmt: skip
        out[one["panel"], one["group"], one["statistic"], one["versus"]] = one
    return [*out.values()]
