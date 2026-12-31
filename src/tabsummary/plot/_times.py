"""What the figures of a time to an event share: the question, the rows, the marks."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import numpy as np

from .. import _survival as tables
from .._data import Floats
from .._errors import InputError, warn
from .._result import Result
from . import _read
from ._base import AT_RISK as AT_RISK
from ._colors import INK, Style
from ._spec import Axis, Entry, Mark

OF_CURVE = ("Median", "Kaplan-Meier", "NE =", "Hazard ratio", "p-value", "Abbrev")
"""How the notes start that are about a table of `ts.survival`, not its subjects."""


NE = "Abbreviation: NE, not estimable."
"""The layout writes it only where NE is printed."""


def asked(name: str, data: Any, said: Mapping[str, Any]) -> Result:
    """The table of `ts.survival` with these words. All others have the value None.

    It finds the subjects, their groups and times, and writes the notes on those that
    are left out.
    """
    from .._subject_data import SubjectData

    said = {k: v for k, v in said.items() if v is not None}
    if isinstance(data, str | Mapping) or not {"time", "event"} <= said.keys():
        raise InputError(
            f'{name}(): name the columns, time="months", event={{"died": 1}}. 1 means '
            "here: it happened."
        )
    subjects = said.get("out_of")
    if data is None and not isinstance(subjects, SubjectData):
        raise InputError(f"{name}(): give your data first.")
    try:
        if isinstance(subjects, SubjectData):
            del said["out_of"]
            result = subjects.survival(*(() if data is None else (data,)), **said)
        else:
            result = tables.survival(data, **said)
        _read.some_rows(result._ask, said)
        _ = result._board  # finds a subject with several rows
    except InputError as problem:
        raise InputError(str(problem).replace("within=", "panels=")) from None
    return result


def subject_notes(result: Result) -> list[str]:
    """The notes on the subjects, without those on a curve that is not drawn."""
    return [n for n in result.notes if not n.startswith(OF_CURVE)]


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
        f"at=: {len(out)} times are too many to stand beside the names. Choose some of "
        f'them with .stats("{next(iter(out))}"). plot.results has all.'
    )
    return out, {}


NEEDS_TIME = (
    'a time, at=12 where the figure is made. The statistic is then called "at 12"'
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
    own = {"color": color, "marker": "|", "thin": True}
    return [Mark("censored", "points", c.time[here], share[here], group=group, own=own)]


def held(limit: Floats) -> Floats:
    """A curve has no limits where it ends at 0% or 100%.

    The last ones hold until then, as in R and SAS.
    """
    out = limit.copy()
    if len(out) > 1 and out[-1] != out[-1]:
        out[-1] = out[-2]
    return out


def intervals(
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
                Mark("intervals", "segments", t, low[k], t, high[k], group=group,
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
