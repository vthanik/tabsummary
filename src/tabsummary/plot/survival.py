"""The Kaplan-Meier curve. All numbers come from the table `ts.survival`."""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _survival as tables
from .._data import Floats
from .._errors import InputError, nearest
from .._result import Result
from .._steps import Look
from . import _legend_place, _read
from ._base import (
    GAP,
    HIGH,
    SIZE,
    STROKES,
    WIDE,
    Draft,
    Entry,
    Figure,
    _Legend,
    drawn_marker,
    figure,
    legend_heads,
    legend_words,
    lines_of,
    point_look,
    put,
    risk_rows,
    risk_words,
    wide,
)
from ._colors import INK, Style, group_symbol, said_for, styled

MANY = 4
"""With more small figures than this, the legend shows only the names."""
SAME = (
    "id", "by", "out_of", "where", "levels", "pool", "total", "labels",
)  # fmt: skip
"""Words of the figure that are words of the table."""


@dataclass(frozen=True)
class Line:
    """One curve as it is drawn, in percent."""

    panel: str
    within: str
    group: str
    key: str
    curve: Any
    share: Floats
    low: Floats
    high: Floats
    texts: Mapping[str, str] = field(default_factory=dict)


@figure("marks", "per_page", also=("line_types", "symbols"))
def survival(
    data: IntoDataFrame | Result | None = None,
    *,
    time: str | None = None,
    event: Mapping[str, Any] | None = None,
    empty: Literal["no"] | None = None,
    compare: str | bool | None = None,
    groups: Sequence[str] | None = None,
    bands: bool = False,
    bars_at: float | Sequence[float] | None = None,
    medians: bool = True,
    censored: bool | str | tuple[float, float] = True,
    legend_numbers: bool | str | Sequence[str] | Mapping[str, str] = True,
    one_minus: bool = False,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    method: Literal["log-log", "log", "plain"] | None = None,
    confidence: float | None = None,
    **words: Any,
) -> Figure:
    """Draw Kaplan-Meier curves with the numbers at risk.

    The curve is the percent of subjects without the event over time. The legend can
    show the median, the hazard ratio and the p-value of the log-rank test. Set the rows
    below the axis with ``numbers_below=["at risk", "events", "censored"]``.

    Args:
        data: Data frame with one row for each subject, or a table of ``ts.survival``,
            so that the figure shows the same numbers as the table. ``table.plot()`` is
            a shorter way to write the latter.
        time: Column with the time to the event, or to the last contact for subjects
            without the event. A subject without a time is excluded, and a note counts
            them. For example ``time="days"``.
        event: Condition that defines the event, for example ``event={"died": 1}``. All
            other subjects are censored. Compare the number of events with your data: if
            the values are the wrong way round, the curve is wrong, but no error is
            raised.
        empty: Meaning of an empty cell in the column of ``event``. ``"no"``: the event
            did not occur, for example an empty reason for discontinuation. Left out:
            unknown. The subject is excluded, and a note counts them.
        compare: Reference group for the comparison, for example
            ``compare="Chemotherapy"``. ``True`` uses the first group. The legend then
            also shows the hazard ratio with its interval and the p-value of the
            log-rank test. Requires ``by``. A group that shares subjects with the
            reference, such as a total, has no comparison, and a note says so.
        groups: Curves to draw, for example ``groups=["0", "1"]``. Default: all groups.
            The selection does not change the estimates. With ``compare``, the reference
            group is always drawn. For example, ``compare="0", groups=["2"]`` shows two
            curves.
        bands: If ``True``, draws the confidence interval of each curve as a band. With
            more than two or three groups the bands overlap. When a curve reaches 0%,
            the band continues with the limits of the step before, as in R.
        bars_at: Times at which a vertical bar shows the confidence interval of each
            curve, for example ``bars_at=[6, 12, 24]``, in the unit of the axis. Easier
            to read than ``bands`` with several groups.
        medians: If ``True``, a dotted line marks the median survival time. A curve that
            stays above 50% has no median.
        censored: If ``True``, marks each censored subject on the curve. Choose the mark
            with ``symbols``. The key stands inside the plot at its lower left corner,
            or in the legend if that corner is not free. For another place, write
            ``"legend"``, a position inside the plot such as ``"top right"``, or two
            numbers from ``(0, 0)``, the lower left corner, to ``(1, 1)``.
        legend_numbers: Results in the legend, beside the name of each group:
            ``"events"``, ``"median"`` and, with ``compare``, ``"hazard ratio"`` and
            ``"p"``. Give one, a list in your order, or a dictionary with your headings,
            for example ``{"events": "Deaths / N"}``. ``True`` shows all, ``False``
            only the names.
        one_minus: If ``True``, draws the percent with the event, which rises from 0%.
            This is easier to read for rare events. If another event can occur first,
            use ``ts.plot.cumulative_incidence``, because this curve would be too high.
        time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``, ``"months"``
            or ``"years"``. It labels the axis and sets suitable ticks, such as every 6
            months. Default: the axis shows the label of the column.
        show_in: Unit to convert the times to, for example
            ``time_unit="days", show_in="months"``. Requires ``time_unit``. A month has
            30.4375 days, a year 365.25 days. The median in the legend is converted too.
        method: Transformation used for the confidence intervals of the curve and the
            median. The curve does not change. One of ``"log-log"``, ``"log"`` or
            ``"plain"``.
        confidence: Confidence level, between 0 and 1. For example, ``confidence=0.90``
            gives 90% intervals. It applies to the band, the median and the hazard
            ratio. Default: 0.95.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column, a group or a value does not exist, a parameter does not
            apply to this figure, or the data do not have the required rows.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"months": [2, 4, 5, 9], "died": [1, 1, 0, 1]})
        >>> plot = ts.plot.survival(people, time="months", event={"died": 1})
        >>> [round(v, 2) for v in plot.numbers["survival"]]
        [1.0, 0.75, 0.5, 0.5, 0.0]
    """
    if isinstance(data, Result):
        own = {
            "time": time, "event": event, "empty": empty, "time_unit": time_unit,
            "show_in": show_in, "method": method, "confidence": confidence,
        }  # fmt: skip
        said = [w for w in (*SAME, "panels") if words.get(w) is not None]
        said += [w for w, v in own.items() if v is not None]
        if said:
            word = said[0]
            raise InputError(
                f"survival(): the table knows its data already. Write {word}= in "
                "ts.survival(...)."
            )
        result = data
    else:
        if data is not None and isinstance(data, str | Mapping):
            raise InputError(
                'survival(): name the columns, time="months", event={...}.'
            )
        if time is None or event is None:
            raise InputError(
                "survival(): name the columns, "
                'time="months", event={"died": 1}. 1 means here: it happened.'
            )
        result = _ask(
            data, words, time=time, event=event, empty=empty,
            time_unit=time_unit, show_in=show_in, method=method or "log-log",
            confidence=0.95 if confidence is None else confidence,
        )  # fmt: skip
    if compare is not None and compare is not False:
        to = None if compare is True else compare
        result = result.compare(to, groups=groups).p_values()
    return _draw(
        result, groups, bands, read_times(bars_at), medians, censored, legend_numbers,
        one_minus, words,
    )  # fmt: skip


def _ask(data: Any, words: Mapping[str, Any], **said: Any) -> Result:
    from .._subject_data import SubjectData

    said |= {k: words[k] for k in SAME if words.get(k) is not None}
    if words.get("panels") is not None:
        said["within"] = words["panels"]
    subjects = said.get("out_of")
    if isinstance(subjects, SubjectData):
        del said["out_of"]
        result = subjects.survival(*(() if data is None else (data,)), **said)
    elif data is None:
        raise InputError("survival(): give your data first.")
    else:
        result = tables.survival(data, **said)
    _read.some_rows(result._ask, words)
    return result


def _draw(
    result: Result, groups: Sequence[str] | None, bands: bool, bars_at: Sequence[float],
    medians: bool, censored: Any, legend_numbers: Any, one_minus: bool,
    words: Mapping[str, Any],
) -> Figure:  # fmt: skip
    key_at = _key_place(censored, words)
    asked = result._ask
    if asked.name != "survival":
        raise InputError("survival(): this table has no times. Make it with survival.")
    times = tables.times_of(asked)
    lines = _lines(result, groups, one_minus)
    draft = Draft("survival", words, asked.data, notes=result.notes)
    names = list(dict.fromkeys(v.group for v in lines))
    look = styled(names, words, places=asked.people.places)
    signs = dict.fromkeys(names, "|")
    signs |= said_for(words.get("symbols"), names, "symbols=", group_symbol)
    if words.get("symbols") is not None and censored is False:
        raise InputError("symbols=: with censored=False the curves have no symbols.")
    shown: list[str] = []
    if words.get("legend") is not False:
        shown = _shown(lines, legend_numbers, len(_references(result)))
    panels = list(dict.fromkeys(v.panel for v in lines)) or [""]
    if len(panels) > MANY:
        shown = []  # the legend then has only names
    kinds = risk_words(words.get("numbers_below"))
    if words.get("size") is None:
        down = draft.grid(len(panels))[1]
        draft.size, draft.grows = _size(down, lines_of(names), kinds), True
    if one_minus:
        draft.note("Percentage with the event = 100% minus the Kaplan-Meier estimate.")
    last = max([0.0, *(float(v.curve.time[-1]) for v in lines)])
    _only_notes_of(draft, lines, shown, bands or bool(bars_at))
    chart = _Chart(draft, look, signs, bands, medians, censored is not False)
    bars = Bars(draft, bars_at, times.unit, asked.confidence)
    share = "With the event (%)" if one_minus else "Without the event (%)"
    for panel, ax in zip(panels, draft.page(panels), strict=True):
        here = [v for v in lines if v.panel == panel]
        draft.axis(ax, "y", 0, 100, share, most=5, percent=True)
        ticks = draft.axis(
            ax, "x", 0, last, _time_label(times), unit=times.unit, ends="data",
            grid=False,
        )  # fmt: skip
        for line in here:
            chart.draw(ax, line)
        bars.draw(
            ax,
            [(v.group, look[v.group], v.curve.time, v.low, v.high) for v in here],
            panel,
        )
        curves = {v.group: v.curve for v in here}
        risk_rows(ax, curves, ticks, words.get("numbers_below"))
    _cut(draft, lines)
    bars.say()
    refs = _references(result)
    if len(refs) == 1 and {"hazard ratio", "p"} & {*shown}:
        (ref,) = (g for g in asked.groups if g.key in refs)
        others = [g for g in asked.groups if g.key in {v.key for v in lines}]
        draft.note(_read.not_compared(ref, others))
    _legend(
        draft, lines, look, panels, chart, shown, legend_numbers, refs, one_minus,
        key_at,
    )  # fmt: skip
    alt = f"Kaplan-Meier curves of {times.label}, " if lines else "No data, "
    many = "1 group" if len(names) == 1 else f"{len(names)} groups"
    return draft.finish(chart.rows, alt + many)


def _size(down: int, groups: int, kinds: Mapping[str, str]) -> tuple[float, float]:
    """Higher for each row of numbers below, so that the curve keeps its place."""
    rows = len(kinds) * (groups + 1) * 1.4 * SIZE / 72
    return WIDE, down * (HIGH - 1.0 + rows)


def _time_label(times: tables.Times) -> str:
    label = times.label.removesuffix(f", {times.unit}")
    return _read.time_label(label, times.column, times.unit)


def _lines(result: Result, groups: Sequence[str] | None, one_minus: bool) -> list[Line]:
    asked = result._ask
    known = [", ".join(g.names) for g in asked.groups]
    if isinstance(groups, str):
        groups = [groups]
    for name in groups or ():
        if name not in known:
            raise InputError(
                f"groups=: there is no group {name!r}. "
                + nearest(name, known, "The groups are")
            )
    texts = _texts(result)
    refs = _references(result)
    refs = refs if len(refs) == 1 else set()
    out = []
    blocks = {b.text: ", ".join(b.labels) for b in asked.blocks()}
    for one in tables.curves(asked):
        name = ", ".join(one.group.names)
        k = one.curve
        hidden = groups and name not in groups and one.group.key not in refs
        if hidden or not k.n:
            continue
        share, low, high = (100 * v for v in (k.survival, k.conf_low, k.conf_high))
        if one_minus:
            share, low, high = 100 - share, 100 - high, 100 - low
        out.append(
            Line(
                blocks[one.within], one.within, name, one.group.key, k, share, low,
                high, texts.get((one.within, one.group.key), {}),
            )
        )  # fmt: skip
    return out


def _references(result: Result) -> set[str]:
    """The groups that others are compared with."""
    rows = result._board.numbers
    return {str(r["versus"]) for r in rows if r.get("table") == "compare"}


def _texts(result: Result) -> dict[tuple[str, str], dict[str, str]]:
    """What the legend prints, as the table prints it. By part and group."""
    plain = Result(result._make, result._ask, tables.look_of(Look()))
    out: dict[tuple[str, str], dict[str, str]] = {}
    rows = [*plain._board.numbers, *result._board.numbers]
    several = len(_references(result)) > 1
    for row in rows:
        if row.get("table") in ("compare", "p_values") and several:
            continue  # every group with every other has no place in a legend
        if row.get("level") is None and row.get("text"):
            own = out.setdefault((row.get("within") or "", str(row["group"])), {})
            own[str(row["statistic"])] = str(row["text"])
    return out


@dataclass
class _Chart:
    draft: Draft
    look: Mapping[str, Style]
    signs: Mapping[str, str]
    bands: bool
    medians: bool
    censored: bool
    rows: list[dict[str, Any]] = field(default_factory=list)
    marks: set[str] = field(default_factory=set)
    """The groups with a mark for the censored."""

    def draw(self, ax: Any, line: Line) -> None:
        style, c = self.look[line.group], line.curve
        look = {
            "color": style.line, "ls": style.dash, "lw": 1.6, "zorder": 3,
            "drawstyle": "steps-post", "solid_joinstyle": "miter",
        }  # fmt: skip
        (drawn,) = ax.plot(c.time, line.share, **look)
        self.draft.tag(drawn, "curves", line.group)
        self.draft.count("curves", len(c.time))
        if self.bands:
            band = ax.fill_between(
                c.time, held(line.low), held(line.high), step="post", color=style.line,
                alpha=0.16, lw=0, zorder=1.2,
            )  # fmt: skip
            self.draft.tag(band, "bands")
            self.draft.count("bands", 1)
        if self.censored:
            self._censored(ax, line, style)
        if self.medians:
            self._median(ax, line, style)
        for i in range(len(c.time)):
            self.rows.append(
                {
                    "panel": line.panel, "group": line.group, "time": float(c.time[i]),
                    "at_risk": int(c.at_risk[i]), "events": int(c.events[i]),
                    "censored": int(c.censored[i]), "survival": float(c.survival[i]),
                    "conf_low": float(c.conf_low[i]),
                    "conf_high": float(c.conf_high[i]),
                    "drawn": float(line.share[i]),
                }
            )  # fmt: skip

    def _censored(self, ax: Any, line: Line, style: Style) -> None:
        here = line.curve.censored > 0
        if not here.any():
            return
        look = censor_look(style.line, self.signs[line.group])
        self.draft.points(ax, "Censored", line.curve.time[here], line.share[here], look)
        self.draft.count("Censored", int(here.sum()))
        self.marks.add(line.group)

    def _median(self, ax: Any, line: Line, style: Style) -> None:
        at = line.curve.median().estimate
        if at != at:
            return
        dots: Any = {"color": INK, "lw": 0.9, "ls": (0, (1, 2)), "zorder": 1.6}
        ax.plot([0, at], [50, 50], **dots)
        ax.plot([at, at], [50, 0], **dots | {"color": style.line, "lw": 1.1})


def read_times(said: Any) -> list[float]:
    """``bars_at=``: one time, or a list of them."""
    if said is None:
        return []
    many = [said] if isinstance(said, int | float | np.number) else said
    good = isinstance(many, Iterable) and not isinstance(many, str | Mapping | bool)
    many = [*many] if good else []
    if not many or not all(
        isinstance(v, int | float | np.number) and not isinstance(v, bool) and v >= 0
        for v in many
    ):
        raise InputError(f"bars_at=: write times, bars_at=[30, 60], not {said!r}.")
    return sorted({float(v) for v in many})


@dataclass
class Bars:
    """``bars_at=``: the interval of each curve at these times, as a vertical bar."""

    draft: Draft
    at: Sequence[float]
    unit: str
    confidence: float
    gone: dict[float, list[str]] = field(default_factory=dict)

    def draw(
        self, ax: Any, curves: Sequence[tuple[str, Style, Floats, Floats, Floats]],
        panel: str = "",
    ) -> None:  # fmt: skip
        """``curves``: name, look, times, and both limits in percent."""
        from matplotlib.transforms import offset_copy

        for i, (name, style, time, low, high) in enumerate(curves):
            # The bars of one time stand beside each other, not on each other.
            aside = 5.0 * (i - (len(curves) - 1) / 2)
            place = offset_copy(ax.transData, ax.figure, x=aside, units="points")
            for t in self.at:
                k = int(np.searchsorted(time, t, side="right")) - 1
                if t > time[-1] or not low[k] < high[k]:  # nan, or 100% to 100%
                    who = f"{name} in {panel}" if panel else name
                    self.gone.setdefault(t, []).append(who)
                    continue
                (bar,) = ax.plot(
                    [t, t], [low[k], high[k]], color=style.line, lw=1.1, marker="_",
                    markersize=4.5, markeredgewidth=1.1, solid_capstyle="butt",
                    transform=place, zorder=3.4,
                )  # fmt: skip
                self.draft.tag(bar, "intervals", name)
                self.draft.count("intervals", 2)

    def say(self) -> None:
        """Write the notes."""
        if not self.at:
            return
        level = f"{100 * self.confidence:.10g}% CI"
        unit = f" {self.unit}" if self.unit else ""
        self.draft.note(f"Vertical bars = {level} at {in_words(self.at)}{unit}.")
        for t, names in self.gone.items():
            self.draft.note(
                f"Not estimable: {level} at {t:g}{unit} for {', '.join(names)}."
            )


def in_words(times: Sequence[float]) -> str:
    """``"56, 112 and 224"``."""
    texts = [f"{t:g}" for t in times]
    return " and ".join([", ".join(texts[:-1]), texts[-1]] if texts[1:] else texts)


def held(limit: Floats) -> Floats:
    """A curve has no limits where it ends at 0% or 100%.

    The last ones hold until then, as in R and SAS.
    """
    out = limit.copy()
    if len(out) > 1 and out[-1] != out[-1]:
        out[-1] = out[-2]
    return out


def censor_look(color: str, sign: str = "|") -> dict[str, Any]:
    """Return the look of the marks for censored subjects."""
    sign = {"P": "+", "X": "x"}.get(sign, sign)  # thin, so that the curve stays whole
    look = point_look(sign, color)
    if sign in STROKES:
        return look | {"markersize": 6.0, "markeredgewidth": 1.0}
    return look | {"markersize": 4.8}


def _shown(lines: Sequence[Line], said: Any, references: int) -> list[str]:
    """The columns of the legend."""
    compared = any("hazard ratio" in v.texts for v in lines)
    tested = any("p" in v.texts for v in lines)
    ratio = "a comparison: .compare(...) or compare="
    p = "a comparison: .compare(...).p_values() or compare="
    if references > 1:
        ratio = p = "one group to compare with, and this table has several"
    elif compared:
        p = ".p_values() after .compare(...)"
    known = {
        "events": None, "median": None, "hazard ratio": None if compared else ratio,
        "p": None if tested else p,
    }  # fmt: skip
    return legend_words(said, known)


def _only_notes_of(
    draft: Draft, lines: Sequence[Line], shown: Sequence[str], limits: bool
) -> None:
    """No note about a number that nobody sees. ``limits``: does the curve have any?"""
    seen = [
        v.texts.get(k, "")
        for v in lines
        for word in ("median", "hazard ratio")
        if word in shown
        for k in (word, f"{word} ci low")
    ]
    said = {
        "NE =": any("NE" in text for text in seen),
        "Hazard ratio:": "hazard ratio" in shown,
        "p-value:": "p" in shown,
    }
    gone = tuple(start for start, needed in said.items() if not needed)
    draft.notes = [n for n in draft.notes if not n.startswith(gone)]
    if not limits and "median" not in shown:
        draft.notes = [
            re.sub(r"^(Kaplan-Meier estimates) with .* CI \(.*\)\.$", r"\1.", n)
            for n in draft.notes
        ]


def _cut(draft: Draft, lines: Sequence[Line]) -> None:
    """The user made the axis shorter: say how many events are not seen."""
    if draft.x.max is None:
        return
    end = draft.x.max
    many = sum(int(v.curve.events[v.curve.time > end].sum()) for v in lines)
    if many:
        what = "1 event" if many == 1 else f"{many} events"
        draft.note(f"Not shown: {what} after {end:g}.")


def _legend(
    draft: Draft, lines: Sequence[Line], look: Mapping[str, Style],
    panels: Sequence[str], chart: _Chart, shown: Sequence[str], said: Any,
    refs: Collection[str], one_minus: bool, key_at: str | tuple[float, float] | None,
) -> None:  # fmt: skip
    """A small table: how many events, the median, and the comparison."""

    def both(texts: Mapping[str, str], name: str) -> str:
        if name not in texts:
            return ""
        inside = texts.get(f"{name} ci low", "")
        if inside in ("", texts[name]):
            return draft.local(texts[name])
        return draft.local(f"{texts[name]} ({inside})")

    signs = {chart.signs[g] for g in chart.marks}
    apart = len(signs) > 1

    def key(line: Line) -> dict[str, Any]:
        style = look[line.group]
        out = {"color": style.line, "linestyle": style.dash, "linewidth": 1.6}
        if apart and line.group in chart.marks:
            out = censor_look(style.line, chart.signs[line.group]) | out
        return out

    level = f"{100 * lines[0].curve.confidence:g}% CI" if lines else ""
    names = {
        "events": "Events / N", "median": f"Median ({level})",
        "hazard ratio": f"Hazard ratio ({level})", "p": "p-value",
    }  # fmt: skip
    names = legend_heads(said, names)
    heads = ["", *(names[word] for word in shown)] if shown else []
    for panel in panels if len(panels) <= MANY else ():
        entries = []
        for v in (v for v in lines if v.panel == panel):
            cells = {
                "events": f"{v.curve.total_events} / {v.curve.n}",
                "median": both(v.texts, "median"),
                "hazard ratio": "Reference"
                if v.key in refs
                else both(v.texts, "hazard ratio"),
                "p": draft.local(v.texts.get("p", "")),
            }
            own = tuple(cells[word] for word in shown)
            entries.append(Entry(v.group, "line", key(v), own))
        draft.legend(entries, panel, heads, panel=len(panels) > 1)
    if len(panels) > MANY:
        first = {v.group: v for v in reversed(lines)}
        draft.legend([Entry(k, "line", key(first[k])) for k in look if k in first])
    if apart and key_at:
        raise InputError(
            "censored=: the groups have different symbols, so a note explains them and "
            'there is no key to place. Write one symbol for all: symbols="plus".'
        )
    if apart:
        draft.note("Symbols on the curves = censored observations.")
    elif signs:
        last = Entry("Censored", "line", censor_look(INK, *signs))
        first = draft.pages[0].axes[0]
        here = [v for v in lines if v.panel == panels[0]]
        if isinstance(key_at, tuple):
            _key_inside(first, last, key_at, over=True)
        elif not key_at and _corner_is_free(
            draft, first, here, chart, one_minus, len(panels)
        ):
            _key_inside(first, last, (0, int(one_minus)))
        elif len(draft.sections) == 1 and not shown:
            (one,) = draft.sections
            draft.sections = [replace(one, entries=(*one.entries, last))]
        else:
            draft.legend([last])


BESIDE = 6.0
"""Between the axes and the key in the corner, in points."""
SIGN = 5.0
"""Width of the mark in this key."""
KEY = "censored-key"
"""Name of this mark, which stands for nobody."""


def _corner_is_free(
    draft: Draft, ax: Any, lines: Sequence[Line], chart: _Chart, top: bool, panels: int
) -> bool:
    """Has the key "Censored" a place at 0, 0, where a curve starts at 100%?

    ``top``: the curve starts at 0% and rises, so the key would stand above it.
    """
    place = draft.legend_place
    if place is None or place.side == "inside" or ax.get_yscale() != "linear":
        return False
    # The places are not known yet, so the plot counts as smaller than it will be:
    # beside it stand the names of the groups, the numbers and the title of the axis.
    across, down = draft.grid(panels)
    width, height = 72 * draft.size[0], 72 * draft.size[1] / down
    if place.beside:
        width -= _Legend(draft.sections, 1, place).width
    names = max([wide(v.group) for v in lines], default=0.0)
    width = width / across - names - 50
    (x0, x1), (y0, y1) = ax.get_xlim(), ax.get_ylim()
    need = BESIDE + SIGN + GAP + wide("Censored") + BESIDE
    if width < 2 * need:
        return False
    end = x0 + (x1 - x0) * need / width
    high = (y1 - y0) * (2 * BESIDE + SIZE) / (0.35 * height)
    low, high = (y1 - high, y1) if top else (y0, y0 + high)
    if any(at < end for at in draft.lines["x"]):
        return False
    if any(low < at < high for at in draft.lines["y"]):
        return False
    for v in lines:
        here = v.curve.time <= end
        for limit in (v.share, v.low, v.high):
            if ((low <= limit[here]) & (limit[here] <= high)).any():
                return False
        if chart.medians and not top and v.curve.median().estimate < end:
            return False
    return True


def _key_place(censored: Any, words: Mapping[str, Any]) -> Any:
    """``"legend"``, a point of the plot, or ``None`` for the automatic place."""
    if isinstance(censored, bool):
        return None
    if censored != "legend":
        places = ("legend", *_legend_place.INSIDE)
        return _legend_place.point(censored, "censored=: ", places)
    if words.get("legend") is False:
        raise InputError('censored="legend": with legend=False there is no legend.')
    return censored


def _key_inside(
    ax: Any, key: Entry, at: tuple[float, float], over: bool = False
) -> None:
    """The mark and its word, directly inside the plot.

    ``at``: from (0, 0) to (1, 1). It places the whole key, so the key never leaves the
    plot. ``over``: it can cover a curve, so it gets a light ground as a legend does.
    """
    from matplotlib.lines import Line2D
    from matplotlib.patches import Rectangle
    from matplotlib.transforms import ScaledTranslation, offset_copy

    x, y = at
    width = SIGN + GAP + wide(key.label)
    left = BESIDE * (1 - 2 * x) - x * width
    up = (BESIDE + SIZE / 2) * (1 - 2 * y)
    if over:
        high = SIZE + BESIDE
        inches = ax.figure.dpi_scale_trans + ScaledTranslation(x, y, ax.transAxes)
        box = Rectangle(
            ((left - BESIDE / 2) / 72, (up - high / 2) / 72),
            (width + BESIDE) / 72, high / 72, transform=inches, linewidth=0,
            facecolor=(1, 1, 1, 0.85), zorder=3.5,
        )  # fmt: skip
        ax.add_artist(box)
    place = offset_copy(ax.transAxes, ax.figure, left + SIGN / 2, up, units="points")
    mark = Line2D([x], [y], transform=place, gid=KEY, **drawn_marker(key.look))
    ax.add_artist(mark)
    word = put(
        ax, key.label, x, y, left + SIGN + GAP, up, across="axes", up="axes",
        ha="left", va="center_baseline",
    )  # fmt: skip
    if over:
        mark.set_zorder(3.6)
        word.set_zorder(3.6)
