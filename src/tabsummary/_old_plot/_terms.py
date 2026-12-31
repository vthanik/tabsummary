"""Adverse events and other events: how many subjects of each group have which one.

They are counted by the code of `ts.counts`, so a figure shows what the table prints.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from functools import partial
from typing import Any

import numpy as np

from .. import _counts
from .._ask import Ask
from .._data import Data, is_frame
from .._errors import InputError, one_of
from .._groups import Group
from .._steps import Look
from ..stat._answer import Answer
from . import _axes, _levels, _read
from ._base import Draft

Triple = tuple[float, float, float]

MEASURES = {
    "difference": "Difference (percentage points)",
    "risk ratio": "Risk ratio",
    "odds ratio": "Odds ratio",
}


@dataclass(frozen=True)
class Count:
    """So many subjects of so many."""

    n: int
    out_of: int

    @property
    def percent(self) -> float:
        return 100 * self.n / self.out_of if self.out_of else float("nan")


@dataclass
class Term:
    """One line of the table: an adverse event, or a class of them."""

    name: str
    heading: str = ""
    """The class that it belongs to."""
    panel: str = ""
    is_heading: bool = False
    counts: dict[str, Count] = field(default_factory=dict)
    """By key of the group."""
    parts: dict[str, dict[str, int]] = field(default_factory=dict)
    """For ``stack=``: level, then key of the group."""


@dataclass
class Terms:
    """All lines, in the order of the table."""

    asked: Ask
    label: str
    panels: list[str]
    lines: list[Term]
    levels: list[str]
    """The levels of ``stack=``."""
    title: str = ""
    """What stands above the names. The bare name of a column tells a reader nothing."""

    @property
    def groups(self) -> list[Group]:
        return self.asked.groups

    @property
    def people(self) -> int:
        """Subjects of the groups that are shown."""
        return int(_read.in_groups(self.asked).sum())

    def out_of(self, panel: str, group: Group, name: str) -> int:
        """What 100% is in a line, also if nobody has it. As in the table."""
        asked = self.asked
        for term in self.lines:
            if (term.panel, term.name) == (panel, name):
                return term.counts[group.key].out_of
        block = asked.blocks()[self.panels.index(panel)]
        counter = asked.once(
            ("counter", block.text), partial(_counts.Counter, asked, block)
        )
        column = next(iter(asked.options["columns"]))
        levels = _counts._path_levels(asked, column)
        rows = np.any([v.mask for v in levels if v.label == name], axis=0)
        risk = _counts._risk(asked, (name,))
        line = _counts.Line(name, column, name, 0, "level", rows, {}, {}, risk=risk)
        return _counts._out_of(asked, counter, line, group.key)

    def whole(self, panel: str, group: Group) -> int | None:
        """The number that is 100% of a group, for the legend and the headings.

        ``None`` if it differs between the lines. The subjects of ``at_risk=`` do not
        count here: a note tells how many can have such an event.
        """
        if self.asked.options["percent_of"] == "group":
            block = self.asked.blocks()[self.panels.index(panel)]
            return next(g.count for g in block.people.groups if g.key == group.key)
        risk = self.asked.memo["risk"]
        some = {
            self.out_of(panel, group, t.name) for t in self.lines if t.name not in risk
        }
        return some.pop() if len(some) == 1 else None


def read_terms(
    name: str, data: Any, column: Any, words: Mapping[str, Any], *,
    heading: str | None = None, stack: str | None = None, at_least: Any = None,
    sort: Any = None, ascending: Any = None, at_risk: Any = None,
    percent_of: str = "group",
    missing: bool | str = "Missing", confidence: float = 0.95, line: str = "line",
    known_order: bool = False,
) -> tuple[Terms, Draft]:  # fmt: skip
    """Count the subjects.

    ``stack``: each one once, at its highest level there. ``line``: what the figure has
    for a line of the table, for the notes. ``known_order``: CR stands before PR,
    even if PR is more frequent.
    """
    from ..stat._input import confidence_level

    data, column = _read.split_first(data, column)
    if percent_of != "group":
        words = _with_people(data, words)
    asked = _read.question(name, data, words, events=True)
    asked.confidence = confidence_level(confidence)
    column = _read.column(asked, column, 'the events, such as "term".')
    if words.get("out_of") is None and asked.people.id and asked.people.twice:
        raise InputError(
            f"{name}(): out_of=: give the table with all subjects. The data have "
            "several rows for a subject, and nobody without an event is in them, so "
            "100% is not known." + _ONLY_ROWS * (name == "bars")
        )
    columns = [c for c in (heading, column, stack) if c is not None]
    for one, word in ((heading, "heading="), (stack, "stack=")):
        if one is not None:
            asked.data.need(one, word)
    if stack is not None and stack not in asked.levels:
        # Mild, moderate, severe: nobody has to write this order.
        found = _levels.in_order(asked, asked.data, stack)
        if found and all(_levels.severity(v.label) is not None for v in found):
            asked.levels = {**asked.levels, stack: [v.label for v in found]}
    if known_order and sort is None and column not in asked.levels:
        if order := _levels.known_order(asked.data, column):
            asked.levels = {**asked.levels, column: order}
    if len(set(columns)) < len(columns):
        raise InputError(f"{name}(): {column} is listed twice.")
    if (panels := words.get("panels")) is not None:
        if not isinstance(panels, str):
            raise InputError("panels=: write one column.")
        if panels not in asked.people.table.names:
            asked.data.need(panels, "panels=")
        asked.within = [panels]
    asked.options |= {
        "columns": {c: asked.data.label(c) for c in columns}, "flags": None,
        "highest": stack, "lowest": None, "top_rows": None, "sort": sort,
        "ascending": ascending, "missing_first": False,
        "at_least": at_least, "keep": None, "percent_of": percent_of,
        "at_risk": at_risk, "time_at_risk": None, "until": None, "time_unit": None,
        "per": 100, "missing": missing, "across": None,
    }  # fmt: skip
    try:
        board = _counts.make(asked, Look())
    except InputError as error:  # within= is a word of the tables
        text, hint, _ = str(error).partition(" Write within=")
        if not hint:
            raise
        raise InputError(
            f"{text} Write panels={percent_of!r}: then each value has its own panel."
        ) from None
    # The notes are those of the table, with the words of a figure.
    notes = [n.replace("Rows with", f"{line.capitalize()}s with") for n in board.notes]
    if stack is not None:
        label = asked.data.label(stack)
        most = f"Each subject is counted at the highest {label}."
        own = f"Each subject is counted at the highest {_read.in_text(label)}."
        several = _several(asked, column, stack)
        notes = [own if n == most else n for n in notes if several or n != most]
    draft = Draft(name, words, asked.data, notes=notes)
    return _lines(asked, board, column, heading), draft


def _several(asked: Ask, column: str, stack: str) -> bool:
    """Has a subject several levels in one bar? If not, no level is the highest."""
    subject = asked.rows.subject
    bar, level = asked.data.codes(column)[0], asked.data.codes(stack)[0]
    use = (subject >= 0) & (bar >= 0) & (level >= 0)
    pairs = np.unique(np.column_stack([subject, bar, level])[use], axis=0)
    return len(pairs) > len(np.unique(pairs[:, :2], axis=0))


_ONLY_ROWS = (
    ' If only subjects with a row count, write percent_of="any event", or the column '
    'that tells 100% apart, such as percent_of="visit".'
)


def _with_people(data: Any, words: Mapping[str, Any]) -> Mapping[str, Any]:
    """If only subjects with a row are 100%, the data have all of them."""
    id, by = words.get("id"), words.get("by")
    if id is None or words.get("out_of") is not None or not is_frame(data):
        return words
    table = Data(data)
    names = [id, *([by] if isinstance(by, str) else by or ())]
    if any(name not in table.names for name in names):
        return words  # the message comes later
    each = table.frame.select(dict.fromkeys(names)).unique(maintain_order=True)
    if len(each) > each[id].n_unique():
        return words  # a subject in two groups
    return {**words, "out_of": each.to_native()}


def _lines(asked: Ask, board: Any, column: str, heading: str | None) -> Terms:
    panels = [", ".join(b.labels) for b in asked.blocks()] or [""]
    deep = 1 if asked.within else 0
    panel, head = panels[0], ""
    out: list[Term] = []
    levels: list[str] = []
    for row in board.rows:
        if row.kind == "any":  # a table without events. The figure says "No events"
            continue
        if row.kind == "part":
            if out:
                out[-1].parts[row.label] = {
                    k: asked.rows.subjects(mask()) for k, mask in row.behind.items()
                }
            levels += [row.label] * (row.label not in levels)
        elif row.source is None:
            if deep and row.indent == 0:
                panel, head = row.label, ""
        else:
            is_heading = heading is not None and row.source.column == heading
            head = row.label if is_heading else head
            counts = {g.key: Count(*map(int, row.source.of(g))) for g in asked.groups}
            out.append(Term(row.label, head, panel, is_heading, counts))
    label = asked.data.label(column)
    return Terms(asked, label, panels, out, levels, "" if label == column else label)


def effect(
    measure: str, a: Count, b: Count, confidence: float, method: str | None = None
) -> Answer:
    """First against second, from the functions of the tables."""
    from ..stat import shares  # it loads scipy, so not at the top

    one_of(measure, tuple(MEASURES), "measure")
    what = {
        "difference": shares.risk_difference, "risk ratio": shares.risk_ratio,
        "odds ratio": shares.odds_ratio,
    }[measure]  # fmt: skip
    more = {} if method is None else {"method": method}
    return what([a.n, b.n], [a.out_of, b.out_of], confidence=confidence, **more)


def drawn_effect(measure: str, a: Count, b: Count, found: Answer) -> Triple:
    """Estimate and interval as they stand on the axis: percent, or a ratio.

    A ratio with nobody in one group is 0 or infinite, with nobody in both nan.
    """
    by = 100.0 if measure == "difference" else 1.0
    three = (found.estimate, found.conf_low, found.conf_high)
    middle, low, high = (float("nan") if v is None else by * v for v in three)
    if measure != "difference" and (not np.isfinite(middle) or middle <= 0):
        middle = float("nan") if a.n == b.n == 0 else 0.0 if a.n == 0 else np.inf
    return middle, low, high


def axis_of_effects(
    said: _axes.Axis, measure: str, middles: Sequence[float], ends: Sequence[float] = ()
) -> tuple[_axes.Axis, tuple[float, float]]:
    """The axis for a difference or a ratio, and its limits.

    A ratio stands on a log axis, with marks at powers of 2 as long as they fit.
    """
    ratio = measure != "difference"
    null = 1.0 if ratio else 0.0
    if ratio and "scale" not in said.said:
        said = replace(said, scale="log")
    middles = [v for v in middles if np.isfinite(v) and (v or not ratio)]
    ends = [e for e in ends if np.isfinite(e)]
    low, high = min([null, *middles, *ends]), max([null, *middles, *ends])
    if not said.log:
        room = 0.03 * (high - low)
        return said, (float(low - room), float(high + room))
    # Very long intervals would leave no room for the rest.
    low = max(low, min([null, *middles]) / 4)
    high = min(high, max([null, *middles]) * 4)
    powers = np.log2(high) - np.log2(low) <= 9
    if powers and "base" not in said.said:
        said = replace(said, base=2)
    low, high = min(low, 0.5), max(high, 2.0)
    if powers and not said.said & {"base", "ticks"}:
        a, b = int(np.floor(np.log2(low))), int(np.ceil(np.log2(high)))
        step = 1 if b - a < 8 else 2
        a, b = step * (a // step), step * -(-b // step)
        ticks = {_fraction(k): 2.0**k for k in range(a, b + 1, step)}
        least = -np.inf if said.min is None else said.min
        most = np.inf if said.max is None else said.max
        ticks = {k: v for k, v in ticks.items() if least <= v <= most}
        said = replace(said, ticks=ticks)
    return said, (float(low), float(high))


def _fraction(power: int) -> str:
    return str(2**power) if power >= 0 else f"1/{2**-power}"


def effect_label(measure: str, reference: str, others: Sequence[str]) -> str:
    if measure == "difference":
        return f"Difference to {reference} (percentage points)"
    if len(others) == 1:
        return f"{MEASURES[measure]}, {others[0]} / {reference}"
    return f"{MEASURES[measure]} to {reference}"


def reference_group(terms: Terms, compare: str) -> tuple[Group, list[Group]]:
    """The group of ``compare=``, and those that share no subject with it."""
    ref = terms.asked.people.group(compare, "compare=")
    others = [g for g in terms.groups if not (g.members & ref.members).any()]
    if not others:
        raise InputError(f"compare=: no group can be compared with {compare!r}.")
    return ref, others
