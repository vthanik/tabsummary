"""How many had an event over time, when another event can come first."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .. import _print
from .._ask import Ask, named
from .._data import Floats, Mask
from .._errors import InputError, one_of
from .._groups import many
from . import _read
from ._base import (
    Draft,
    Entry,
    Figure,
    figure,
    legend_heads,
    legend_words,
    lines_of,
    risk_rows,
    risk_words,
)
from ._colors import INK, Style, styled
from .survival import Bars, _size, held, read_times

if TYPE_CHECKING:
    from ..stat.competing import IncidenceCurve

THICK, THIN = 1.7, 0.8


@dataclass(frozen=True)
class What:
    """An event, or several that count as one."""

    name: str
    """The text of the user, or empty."""
    mask: Mask
    empty: Mask
    """Rows where a column of the condition says nothing."""


@dataclass(frozen=True)
class Line:
    """The curve of one group in one small figure. ``kind``: 1 or 2, the other event."""

    panel: str
    group: str
    kind: int
    curve: IncidenceCurve


@figure("marks", "per_page", also=("line_types",))
def cumulative_incidence(
    data: IntoDataFrame | None = None,
    *,
    time: str | Mapping[str, str] | None = None,
    event: Mapping[str, Any] | None = None,
    competing: Mapping[str, Any] | None = None,
    empty: Literal["no"] | None = None,
    at: float | None = None,
    test: bool = True,
    bands: bool = False,
    bars_at: float | Sequence[float] | None = None,
    competing_curves: bool = False,
    legend_numbers: bool | str | Sequence[str] | Mapping[str, str] = True,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    confidence: float = 0.95,
    **words: Any,
) -> Figure:
    """Draw cumulative incidence curves in the presence of competing events.

    The curve is the percent of subjects with the event over time (Aalen-Johansen
    estimate). Use it if another event can prevent the event of interest, for example
    death before a relapse. 1 minus Kaplan-Meier would be too high in this case.

    Args:
        data: Data frame with one row for each subject. After ``ts.subject_data``, you
            can leave it out if the times are in the data frame of the subjects.
        time: Column with the time to the first event of any type, for example
            ``time="days"``. For subjects without an event, it is the time to the last
            contact. A negative time raises an error.
        event: Condition that defines the event of interest. All other events belong in
            ``competing``.
        competing: Condition that defines the competing events, after which the event of
            interest can no longer occur. Required. If there are none, use
            ``ts.plot.survival`` with ``one_minus=True``. Subjects with neither event
            are censored.
        empty: Meaning of an empty cell in the columns of ``event`` and ``competing``.
            Such a subject is censored, and a note counts them. ``"no"`` confirms that
            no event occurred, for example for an empty reason for discontinuation, and
            removes the note.
        at: Time at which the legend shows the cumulative incidence with its interval,
            for example ``at=12``. It is in the unit of the axis, so in months with
            ``show_in="months"``.
        test: If ``True``, shows the p-value of Gray's test for a difference between the
            groups. Requires ``by``. Groups of ``total`` and ``pool`` are not in the
            test, because they share subjects with the others.
        bands: If ``True``, draws the confidence interval of each curve as a band,
            except for the curves of ``competing_curves``.
        bars_at: Times at which a vertical bar shows the confidence interval of each
            curve, for example ``bars_at=[6, 12, 24]``, in the unit of the axis.
        competing_curves: If ``True``, also draws the cumulative incidence of the
            competing events, as thin lines in the color of the group.
        legend_numbers: Results in the legend, beside the name of each group:
            ``"events"``, ``"competing"`` and, with ``at``, ``"at"``. Give one, a list
            in your order, or a dictionary with your headings, for example
            ``{"events": "Relapses / N"}``. ``True`` shows all, ``False`` only the
            names.
        time_unit: Unit of the time in the data: ``"days"``, ``"weeks"``, ``"months"``
            or ``"years"``. It labels the axis and sets suitable ticks, such as every 6
            months. Default: the axis shows the label of the column.
        show_in: Unit to convert the times to, for example
            ``time_unit="days", show_in="months"``. Requires ``time_unit``. A month has
            30.4375 days, a year 365.25 days.
        confidence: Confidence level, between 0 and 1. For example, ``confidence=0.90``
            gives 90% intervals. They are shown with ``bands=True`` and with ``at``.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: A column does not exist, a time is negative, or ``competing`` is
            missing.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame({"months": [2, 4, 5, 9], "end": [1, 2, 0, 1]})
        >>> plot = ts.plot.cumulative_incidence(
        ...     people, time="months", event={"end": 1}, competing={"end": 2}
        ... )
        >>> list(plot.numbers["incidence"])
        [0.0, 0.25, 0.25, 0.25, 0.75]
    """
    from ..stat import competing as stat  # here, because it loads scipy
    from ..stat._input import confidence_level

    asked = _read.question("cumulative_incidence", data, words)
    said = named(time, asked.data, "time=") if isinstance(time, Mapping) else {}
    if isinstance(time, Mapping):
        if len(said) != 1:
            raise InputError("time=: name one column.")
        (time,) = said
    time = _read.column(asked, time, 'time=, such as time="months".')
    if empty is not None:
        one_of(empty, ("no",), "empty")
    level = confidence_level(confidence)
    scale = _read.time_of(time_unit, show_in)
    draft = Draft("cumulative_incidence", words, asked.data, notes=asked.people.notes)
    main = _what(asked, event, "event=", {"status": 1})
    other = _what(asked, competing, "competing=", {"status": 2})
    x = asked.data.floats(time, "time=") * scale.factor
    if (x < 0).any():
        raise InputError(f"time=: {time} is negative in {int((x < 0).sum())} rows.")
    kind = _kinds(asked, main, other)
    split = _read.group_split(asked)
    names, panel = _read.panels_of(asked, words.get("panels"), [split])
    everybody = np.ones(asked.people.count, bool)
    members = (
        {", ".join(g.names): g.members for g in asked.groups}
        if split
        else {"All": everybody}
    )
    groups = [*members]
    use = _rows(asked, x, panel, draft)
    unclear = int((use & (kind == 0) & (main.empty | other.empty)).sum())
    if unclear and empty is None:
        draft.note(
            f"Counted as censored: {many(unclear, 'subject')} with missing event "
            "status."
        )
    lines, tests = [], []
    who = asked.rows.subject
    for i, name in enumerate(names):
        here = use if panel is None else use & (panel.code[who] == i)
        # Total and pooled groups have a curve, but share subjects: not in the test.
        code = split.code[who] if split else np.zeros(len(who), np.int64)
        for group, own in members.items():
            own = here & own[who]
            if not own.any():
                continue
            for k in (1, 2) if competing_curves else (1,):
                curve = stat.cumulative_incidence(
                    x[own], kind[own], cause=k, confidence=level
                )
                assert isinstance(curve, stat.IncidenceCurve)
                lines.append(Line(name, group, k, curve))
        if test and len(set(code[here])) > 1:
            tests.append((name, stat.gray_test(x[here], kind[here], code[here])))
    look = styled(groups, words, places=asked.people.places)
    kinds = risk_words(words.get("numbers_below"))
    if words.get("size") is None:
        down = draft.grid(len(names))[1]
        draft.size, draft.grows = _size(down, lines_of(groups), kinds), True
    bars = Bars(draft, read_times(bars_at), scale.unit, level)
    chart = _Chart(draft, look, bands, bars.at)
    share = f"{main.name} (%)" if main.name else "With the event (%)"
    share = "With the event (%)" if competing_curves else share
    last = max([0.0, *(float(v.curve.time[-1]) for v in lines)])
    label = said.get(time) or asked.data.label(time)
    label = _read.time_label(label, time, scale.unit)
    for name, ax in zip(names, draft.page(names), strict=True):
        shown = [v for v in lines if v.panel == name]
        draft.axis(ax, "y", 0, chart.top(lines), share, most=6, percent=True)
        ticks = draft.axis(
            ax, "x", 0, last, label, unit=scale.unit, ends="data", grid=False
        )
        for line in shown:
            chart.draw(ax, line)
        main_curves = [(v.group, look[v.group], v.curve) for v in shown if v.kind == 1]
        bars.draw(
            ax,
            [
                (group, style, c.time, 100 * c.conf_low, 100 * c.conf_high)
                for group, style, c in main_curves
            ],
            name,
        )
        risk_rows(
            ax, {v.group: v.curve for v in shown if v.kind == 1}, ticks,
            words.get("numbers_below"),
        )  # fmt: skip
    chart.cut(lines)
    others = [other.name] if other.name else []
    draft.note(
        "Aalen-Johansen estimates"
        + (f", with {others[0]} as competing event." if others else ".")
    )
    bars.say()
    _tests(draft, tests, len(names))
    _legend(draft, lines, look, names, at, scale, level, bool(split), legend_numbers)
    if competing_curves:
        thick, thin = ({"color": INK, "linewidth": w} for w in (THICK, THIN))
        texts = (main.name or "The event", other.name or "The competing event")
        draft.legend(
            [Entry(texts[0], "line", thick), Entry(texts[1], "line", thin)], "Lines"
        )
    alt = f"Cumulative incidence of {main.name or 'the event'}, "
    alt += many(len({v.group for v in lines}), "group")
    return draft.finish(chart.rows, alt)


# ---- reading


def _what(asked: Ask, said: Any, word: str, example: Mapping[str, Any]) -> What:
    name = "cumulative_incidence(): " if said is None else ""
    if not isinstance(said, Mapping) or not said:
        more = (
            " Without competing events the right figure is survival()."
            if word == "competing="
            else ""
        )
        raise InputError(
            f"{name}{word} write the column and the value that mean it happened, "
            f"{example}.{more}"
        )
    named = [isinstance(v, Mapping) for v in said.values()]
    if any(named) and not all(named):
        raise InputError(f"{word} write a text for all events, or for none.")
    if not any(named):
        return What("", asked.data.where(said, word), _empty(asked, said))
    if word == "event=" and len(said) > 1:
        raise InputError("event=: one event. The others belong into competing=.")
    out, empty = np.zeros((2, asked.data.count), bool)
    for text, one in said.items():
        out |= asked.data.where(one, f"{word}, {text!r}")
        empty |= _empty(asked, one)
    return What(" or ".join(map(str, said)), out, empty)


def _empty(asked: Ask, said: Mapping[str, Any]) -> Mask:
    codes = [asked.data.codes(name)[0] for name in said]
    return np.logical_or.reduce(
        [np.zeros(asked.data.count, bool), *(c < 0 for c in codes)]
    )


def _kinds(asked: Ask, main: What, other: What) -> Any:
    both = np.flatnonzero(main.mask & other.mask)
    if len(both):
        subject = int(asked.rows.subject[both[0]])
        who = _read.subject_names(asked)[subject] if subject >= 0 else "?"
        raise InputError(
            f"{len(both)} rows are both event= and competing=, the first is of subject "
            f"{who}. Only one event can be the first."
        )
    return np.where(main.mask, 1, np.where(other.mask, 2, 0))


def _rows(asked: Ask, x: Floats, panel: _read.Split | None, draft: Draft) -> Mask:
    """The rows that count, one for each subject, and a note on the others."""
    subject = asked.rows.subject
    inside = _read.in_groups(asked)
    use = (subject >= 0) & inside[subject]
    good = use & ~np.isnan(x)
    if panel is not None:
        good &= panel.code[subject] >= 0
    found, often = np.unique(subject[good], return_counts=True)
    if len(often) and often.max() > 1:
        who = _read.subject_names(asked)[int(found[often.argmax()])]
        raise InputError(
            f"Subject {who} has {often.max()} rows. Choose one with where=, for "
            'example where={"outcome": "relapse"}, or name a column in panels=.'
        )
    has = np.zeros(asked.people.count, bool)
    has[subject[use]] = True
    shown = np.zeros(asked.people.count, bool)
    shown[found] = True
    reasons = {
        "with no row in the data": int((inside & ~has).sum()),
        "with missing time": int((has & ~shown).sum()),
    }
    if panel is not None and (lost := int((has & (panel.code < 0)).sum())):
        reasons["with missing time"] -= lost
        reasons[f"with missing {panel.label}"] = lost
    draft.note(_read.not_shown(int(inside.sum()), reasons))
    return good


# ---- drawing


@dataclass
class _Chart:
    draft: Draft
    look: Mapping[str, Style]
    bands: bool
    bars_at: Sequence[float] = ()
    rows: list[dict[str, Any]] = field(default_factory=list)

    def top(self, lines: Sequence[Line]) -> float:
        """The highest place that something needs, in percent."""
        most = [0.05, *(float(v.curve.incidence[-1]) for v in lines)]
        if self.bands:
            highs = [v.curve.conf_high for v in lines if v.kind == 1]
            most += [float(np.nanmax(h)) for h in highs if not np.isnan(h).all()]
        for v in lines if self.bars_at else ():
            here = np.searchsorted(v.curve.time, self.bars_at, side="right") - 1
            most += [h for h in v.curve.conf_high[here].tolist() if h == h]
        return 100 * max(most)

    def draw(self, ax: Any, line: Line) -> None:
        style, c = self.look[line.group], line.curve
        share = 100 * c.incidence
        name = "curves" if line.kind == 1 else "competing curves"
        (drawn,) = ax.plot(
            c.time, share, color=style.line, ls=style.dash,
            lw=THICK if line.kind == 1 else THIN, zorder=3, drawstyle="steps-post",
            solid_joinstyle="miter",
        )  # fmt: skip
        self.draft.tag(drawn, name, line.group)
        self.draft.count(name, len(c.time))
        if self.bands and line.kind == 1:
            band = ax.fill_between(
                c.time, 100 * held(c.conf_low), 100 * held(c.conf_high), step="post",
                color=style.line, alpha=0.16, lw=0, zorder=1.2,
            )  # fmt: skip
            self.draft.tag(band, "bands")
            self.draft.count("bands", 1)
        for i in range(len(c.time)):
            self.rows.append(
                {
                    "panel": line.panel, "group": line.group,
                    "event": "event" if line.kind == 1 else "competing",
                    "time": float(c.time[i]), "at_risk": int(c.at_risk[i]),
                    "events": int(c.events[i]), "competing": int(c.competing[i]),
                    "censored": int(c.censored[i]), "incidence": float(c.incidence[i]),
                    "conf_low": float(c.conf_low[i]),
                    "conf_high": float(c.conf_high[i]), "drawn": float(share[i]),
                }
            )  # fmt: skip

    def cut(self, lines: Sequence[Line]) -> None:
        """The user made the axis shorter: say how many events are not seen."""
        end = self.draft.x.max
        if end is None:
            return
        many = sum(
            int(v.curve.events[v.curve.time > end].sum()) for v in lines if v.kind == 1
        )
        if many:
            what = "1 event" if many == 1 else f"{many} events"
            self.draft.note(f"Not shown: {what} after {end:g}.")


def _tests(draft: Draft, tests: Sequence[tuple[str, Any]], panels: int) -> None:
    """One test stands above the plot, more than one in the note."""
    texts = []
    for name, answer in tests:
        if answer.p_value is None or answer.p_value != answer.p_value:
            draft.note(f"Gray's test not estimable{f' for {name}' * bool(name)}.")
            continue
        p = draft.local(_print.p_value(answer.p_value, ".3f"))
        texts.append((name, f"p {p}" if p[0] in "<>" else f"p = {p}"))
    if panels == 1 and texts:
        ax = draft.pages[-1].axes[0]
        pad = 7 + (12.4 if any(draft.lines["x"].values()) else 0)
        ax.set_title(
            f"Gray's test: {texts[0][1]}", loc="right", pad=pad, weight="normal"
        )
        draft.note("Gray's test: overall comparison of all groups.")
    elif texts:
        draft.note(
            "Gray's test, overall comparison of all groups in each panel: "
            + ", ".join(f"{name} {text}" for name, text in texts)
            + "."
        )


def _legend(
    draft: Draft, lines: Sequence[Line], look: Mapping[str, Style],
    names: Sequence[str], at: float | None, scale: _read.Time, level: float,
    grouped: bool, numbers: Any,
) -> None:  # fmt: skip
    """A small table: the events of both kinds, and the share at one time."""
    known = {"events": None, "competing": None, "at": "at=" if at is None else None}
    shown = legend_words(numbers, known)
    heads = {"events": "Events / N", "competing": "Competing"}
    if at is not None:
        if isinstance(at, bool) or not isinstance(at, int | float) or at < 0:
            raise InputError(f"at=: write one time, for example at=12, not {at!r}.")
        unit = f" {scale.unit}" if scale.unit else ""
        unit = unit[:-1] if at == 1 else unit
        heads["at"] = f"Until {at:g}{unit} ({100 * level:g}% CI)"
    heads = legend_heads(numbers, heads)
    for name in names:
        entries = []
        for v in (v for v in lines if v.panel == name and v.kind == 1):
            cells = {
                "events": f"{v.curve.total_events} / {v.curve.n}",
                "competing": str(int(v.curve.competing.sum())),
            }
            if at is not None and "at" in shown:
                cells["at"] = _until(draft, v.curve.at(at)[0])
            own = tuple(cells[word] for word in shown)
            style = look[v.group]
            key = {"color": style.line, "linestyle": style.dash, "linewidth": THICK}
            label = v.group if grouped else "All"
            entries.append(Entry(label, "line", key, own))
        tops = ["", *(heads[w] for w in shown)] if shown else []
        draft.legend(entries, name, tops, panel=len(names) > 1)


def _until(draft: Draft, one: Any) -> str:
    if one.estimate != one.estimate:
        draft.note("NE = not estimable (no subject was followed for that long).")
        return "NE"
    text = f"{draft.number(100 * one.estimate, 1)}%"
    if one.conf_low != one.conf_low:
        return text
    limits = draft.interval(100 * one.conf_low, 100 * one.conf_high, 1)
    return f"{text} ({limits})"
