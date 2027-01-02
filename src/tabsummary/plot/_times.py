"""What the figures of a time to an event share: the question, the rows, the marks."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from .. import _survival as tables
from .._add_survival import every_condition
from .._ask import Ask, Block, ask, group_masks, one_table
from .._data import Floats, text_of
from .._errors import InputError, warn
from .._print import rounded
from ..stat._answer import Answer
from . import _read
from ._base import AT_RISK as AT_RISK
from ._colors import INK, Style
from ._comparison import P
from ._decimals import p_printed
from ._spec import Axis, Entry, Mark

NE = "Abbreviation: NE, not estimable."
"""The layout writes it only where NE is printed."""


def asked(name: str, data: Any, said: Mapping[str, Any]) -> Ask:
    """The subjects, their groups and the times. A word that is None was not said.

    It stops if a subject has several rows.
    """
    from .._subject_data import SubjectData

    said = {k: v for k, v in said.items() if v is not None}
    where = said.get("where")
    if isinstance(data, str | Mapping) or not {"time", "event"} <= said.keys():
        raise InputError(
            f'{name}(): name the variables, time="months", event={{"died": 1}}. 1 '
            "means here: it happened."
        )
    said |= {
        k: _read.unit_of(said[k]) for k in ("time_unit", "display_unit") if k in said
    }
    if "times" in said and not said.get("time_unit"):
        raise InputError(
            f"{name}(): times= needs time_unit=, the unit of the time in your data, "
            'time_unit="days". The times of times= are in the same unit, or in that of '
            "display_unit=."
        )
    subjects, panels = said.pop("subject_data", None), said.pop("panels", None)
    if data is None and not isinstance(subjects, SubjectData):
        raise InputError(f"{name}(): give your data first.")
    said = {**WORDS, **said}
    if isinstance(subjects, SubjectData):
        out = subjects._question(name, data, said)
    else:
        own = {k: said.pop(k, None) for k in ("by", "where", "levels", "labels")}
        table, people = one_table(
            data, id=said.get("id"), subject_data=subjects,
            total=said.pop("total", False), **own,
        )  # fmt: skip
        out = ask(name, table, people, levels=own["levels"], **said)
    _read.split(out, panels)
    _read.some_rows(out, {"where": where})
    times = tables.times_of(out)
    for block in out.blocks():
        _one_row_each(out, block, times)
    return out


WORDS: Mapping[str, Any] = {
    "time": None, "event": None, "empty": None, "times": None, "time_unit": None,
    "display_unit": None, "method": "log-log",
}  # fmt: skip
"""The words about the time, and what they are if nobody says them."""


def _one_row_each(ask: Ask, block: Block, times: tables.Times) -> None:
    """A curve needs one time for each subject."""
    if ask.people.id is None or (ask.same_table and not ask.people.twice):
        return
    for g, rows in zip(ask.groups, ask.rows.groups, strict=True):
        found = ask.rows.subject[rows & block.mask & times.known]
        kinds, counts = np.unique(found, return_counts=True)
        if len(counts) and counts.max() > 1:
            who = text_of(
                ask.people.table.codes(str(ask.people.id))[1][
                    int(kinds[counts.argmax()])
                ]
            )
            more = " in both groups" if g.kind == "joined" else ""
            raise InputError(
                f"{times.column}: subject {who!r} has {int(counts.max())} values{more}"
                f"{f' ({block.text})' if block.text else ''}. Keep one row for each "
                "subject: use where=, or make a plot for each value with panels=."
            )


def subject_notes(ask: Ask) -> list[str]:
    """The notes on the subjects, and on those that are left out."""
    times = tables.times_of(ask)
    notes = [tables._repeated(ask, times), *ask.notes()]
    inside = np.zeros(ask.data.count, bool)
    for block in ask.blocks():
        for rows in group_masks(ask, block).values():
            inside |= rows
    if (gone := inside & ~times.known).any():
        what = "time" if ask.options["empty"] else "time or event status"
        notes.append(f"Excluded: {ask.who(gone, records=True)} with missing {what}.")
    if not ask.same_table and not ask.panels:
        block = ask.blocks()[0]
        lost = [
            f"{n} in {', '.join(g.names)}"
            for g in ask.groups
            if (n := g.count - len(tables._pair(ask, block, g)[0])) > 0
        ]
        if lost:
            notes.append(
                "Percentages are based on subjects with a time. No time: "
                f"{', '.join(lost)}."
            )
    if (unit := ask.options["display_unit"]) in ("months", "years"):
        notes.append(f"1 {unit[:-1]} = {tables.DAYS[unit]:g} days.")
    notes += every_condition(ask.data, ask.options["event"])
    return [n for n in notes if n]


def in_order(notes: Sequence[str]) -> tuple[str, ...]:
    """``1 month = 30.4375 days.`` stands last, as in the tables."""
    return tuple(sorted(notes, key=lambda n: n.startswith("1 ")))


def time_axis(times: tables.Times, last: float) -> Axis:
    label = _read.time_label(
        times.label.removesuffix(f", {times.unit}"), times.column, times.unit
    )
    return Axis(label, low=0.0, high=last, exact=True, unit=times.unit)


MOST = 4
"""More times than this have no room beside the names of the groups."""


def at_times(
    at: Sequence[float], unit: str, head: str, level: str
) -> tuple[dict[str, str], dict[str, str]]:  # fmt: skip
    """The statistics ``at 12`` with their headings, and those that are shown."""
    out = {}
    for t in at:
        time = f"{t:g} {unit.removesuffix('s') if t == 1 else unit}".rstrip()
        out[f"at {t:g}"] = f"{head} {time} ({level})"
    if len(out) <= MOST:
        return out, out
    warn(
        f"times=: {len(out)} times are too many to stand beside the names. Choose some "
        f'of them with .add_stats("{next(iter(out))}"). plot.results has all.'
    )
    return out, {}


NEEDS_TIME = (
    'a time, times=12 where the figure is made. The statistic is then called "at 12"'
)


def line_look(look: Style) -> dict[str, Any]:
    """The look of the curve of a group, also of its sample in the legend."""
    return {"color": look.line, "linestyle": look.linestyle, "linewidth": 1.6}


CENSORED = Entry("Censored", "censored", "", {"color": INK, "thin": True})
"""The mark of the censored in the legend."""


def censored(c: Any, share: Floats, group: str, color: str) -> list[Mark]:
    """A mark on the curve wherever somebody was last seen without an event."""
    here = c.censored > 0
    if not here.any():
        return []
    own = {"color": color, "marker": "P", "thin": True}
    return [Mark("censored", "points", c.time[here], share[here], group=group, own=own)]


def held(limit: Floats) -> Floats:
    """A curve has no limits where it ends at 0% or 100%.

    The last ones hold until then, as in R and SAS.
    """
    out = limit.copy()
    if len(out) > 1 and out[-1] != out[-1]:
        out[-1] = out[-2]
    return out


def error_bars(
    curves: Mapping[str, tuple[Floats, Floats, Floats]], colors: Mapping[str, str],
    at: Sequence[float],
) -> list[Mark]:  # fmt: skip
    """The intervals of some curves at some times. The groups stand beside each other.

    ``curves``: by group the times, and the lower and upper limits in percent.
    """
    out = []
    for i, (group, (time, low, high)) in enumerate(curves.items()):
        t = np.array([v for v in at if 0 <= v <= time[-1]], float)
        k = np.searchsorted(time, t, side="right") - 1
        known = low[k] < high[k]  # not where it is unknown, or from 100% to 100%
        t, k = t[known], k[known]
        if len(t):
            aside = 5.0 * (i - (len(curves) - 1) / 2)
            own = {"color": colors[group]}
            out.append(
                Mark("error_bars", "segments", t, low[k], t, high[k], group=group,
                     own=own, caps=4.5, aside=aside)
            )  # fmt: skip
    return out


def counted(curve: Any, word: str, at: Sequence[float]) -> list[str]:
    """At risk: still followed just before this time. The others: until this time."""
    first, _, more = word.rstrip(")").partition(" (")
    if more:
        both = zip(counted(curve, first, at), counted(curve, more, at), strict=True)
        return [f"{a} ({b})" for a, b in both]
    if curve is None:  # nobody of this group is in this panel
        return ["0"] * len(at)
    t = np.asarray(at, float)
    if word == "at risk":
        here = np.searchsorted(curve.time, t - 1e-9, side="left")
        many = np.append(curve.at_risk, 0.0)[here]
    else:
        here = np.searchsorted(curve.time, t + 1e-9, side="right")
        many = np.append(0.0, np.cumsum(getattr(curve, word)))[here]
    return [str(int(v)) for v in many]


class Statistics:
    """All that is calculated: once as text for the legend, once as rows."""

    def __init__(self) -> None:
        self.texts: dict[tuple[str, str], dict[str, str]] = {}
        self.whole: dict[str, dict[str, str]] = {}
        self.rows: list[dict[str, Any]] = []

    def add(
        self, at: tuple[str, str], name: str, value: float | None, text: str,
        versus: str | None = None, method: str | None = None,
    ) -> None:  # fmt: skip
        """One row. ``at``: the panel and the group."""
        self.rows.append(
            {
                "panel": at[0], "group": at[1], "statistic": name,
                "value": np.nan if value is None else float(value), "text": text,
                "versus": versus, "method": method,
            }
        )  # fmt: skip

    def show(self, at: tuple[str, str], name: str, text: str) -> None:
        """Let the legend print a text."""
        self.texts.setdefault(at, {})[name] = text

    def estimate(
        self, at: tuple[str, str], name: str, found: Answer, decimals: int, *,
        percent: bool = False, sign: str = "", most: float = np.inf,
        versus: str | None = None, method: str | None = None, shown: bool = True,
    ) -> None:  # fmt: skip
        """An estimate with its limits: ``23.8% (11.6, 38.4)``."""
        parts = [
            np.nan if v is None else v * (100 if percent else 1)
            for v in (found.estimate, found.conf_low, found.conf_high)
        ]
        head, low, high = (_text(v, decimals, most) for v in parts)
        both = low if low == high == "NE" else f"{low}, {high}"
        self.add(at, name, parts[0], head, versus, method or found.method)
        how = ", ".join(
            filter(None, (method or found.method, found.conf_method))
        ) or None  # fmt: skip
        for end, value in zip(("ci low", "ci high"), parts[1:], strict=True):
            self.add(at, f"{name} {end}", value, both, versus, how)
        if shown:
            known = head != "NE"
            self.show(at, name, f"{head}{sign} ({both})" if known else head)

    def p_value(
        self, at: tuple[str, str], value: float | None, versus: str | None, method: str
    ) -> None:
        text = p_text(value)
        self.show(at, P, text)
        self.add(at, P, value, text, versus, method if text != "NE" else None)


def p_text(value: float | None) -> str:
    known = value is not None and value == value
    return p_printed(value) if known and value is not None else "NE"


def _text(value: float, decimals: int, most: float) -> str:
    if value != value:
        return "NE"
    return f">{most - 0.01:.2f}" if value >= most else rounded(value, decimals)


HUGE = 1000.0
"""A ratio from here on prints ``>999.99``."""
