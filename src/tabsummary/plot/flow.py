"""The way of the subjects through a study: the diagram that CONSORT asks for."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Data, Mask, text_of
from .._errors import InputError, nearest
from .._groups import SINGLE, unnamed
from . import _read
from ._base import SIZE, WIDE, Draft, Figure, figure, wide
from ._canvas import (
    Line,
    arrow,
    box,
    box_height,
    fit_height,
    room,
    sheet,
    write,
)  # fmt: skip
from ._colors import STRIPE

SIDE = 15.0
"""Width of the strip with the names of the stages, in points."""
BETWEEN = 11.0
"""From one group to the next."""
DOWN = 17.0
"""Length of an arrow."""
NARROW, BROAD = 118.0, 250.0
"""Least and largest width of the box of a group."""


@dataclass(frozen=True)
class Why:
    """Some subjects, and the reason of each one."""

    who: Mask
    reasons: dict[str, Mask] = field(default_factory=dict)
    column: str | None = None

    def among(self, group: Mask, rest: str) -> list[tuple[str, int]]:
        """How many of a group for each reason. ``rest``: the text for no reason."""
        out = [(name, int((mask & group).sum())) for name, mask in self.reasons.items()]
        have = sum(n for _, n in out)
        if self.reasons and (more := int((self.who & group).sum()) - have):
            out.append((rest, more))
        return [(name, n) for name, n in out if n]


@figure(
    "pool", "total", "x_axis", "y_axis", "x_lines", "y_lines", "panels", "marks",
    "numbers_below", "legend", "per_page", "decimal_mark", "colors",
)  # fmt: skip
def flow(
    data: IntoDataFrame | None = None,
    *,
    excluded: str | Mapping[str, Any] | None = None,
    assessed: int | None = None,
    received: Mapping[str, Any] | None = None,
    not_received: str | Mapping[str, Any] | None = None,
    lost: str | Mapping[str, Any] | None = None,
    stopped: str | Mapping[str, Any] | None = None,
    analyzed: Mapping[str, Any] | None = None,
    left_out: str | Mapping[str, Any] | None = None,
    **words: Any,
) -> Figure:
    """Draw a CONSORT 2010 flow diagram of the subjects in each stage of a trial.

    All numbers are counted from the data. If they do not add up, an error names a
    subject that does not fit.

    Args:
        data: Data frame with one row for each subject. ``by`` names the column with the
            groups. A subject without a group was not randomized and counts as excluded.
            After ``ts.subject_data``, leave out ``data``, ``id`` and ``by``.
        excluded: Why subjects were not randomized. For example
            ``excluded={"Declined": 16, "Too ill": 5}``.
        assessed: Number of subjects assessed for eligibility, for example
            ``assessed=306``. Needed only if the data do not contain all of them.
            Together with ``excluded``, the numbers must add up.
        received: Condition for the subjects who received the treatment, for example
            ``received={"SAFFL": "Y"}``. The box of each group then shows how many
            received it and how many did not.
        not_received: Why subjects did not receive the treatment, written in the forms
            of ``stopped``, for example ``not_received="why_not"``. Without
            ``received``, all other subjects count as treated. With both, the two must
            agree.
        lost: Subjects lost to follow-up, usually a condition, for example
            ``lost={"DCSREAS": "Lost to follow-up"}``. All forms of ``stopped`` work. A
            subject in both ``lost`` and ``stopped`` is counted in ``lost``.
        stopped: Subjects who discontinued, and why. ``excluded``, ``not_received``,
            ``lost`` and ``left_out`` accept the same forms.
            If the column has a value such as "Completed", select the rows with a
            condition; otherwise these subjects count too.
        analyzed: Condition for the subjects in the analysis. The box also counts those
            who were excluded. For example ``analyzed={"EFFFL": "Y"}``.
        left_out: Why subjects are not in the analysis, written in the forms of
            ``stopped``. Only for a single analysis. Without ``analyzed``, all other
            subjects count as analyzed.
        **words: Parameters that all figures share, such as ``id``, ``by``, ``where``
            and ``colors``. ``help()`` lists those that this figure accepts.

    Returns:
        A `Figure`. Use ``.save()`` to write a file and ``.numbers`` to get the values
        drawn.

    Raises:
        InputError: The numbers do not add up, or a subject has two reasons.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"arm": ["A", "A", "B", None], "why": [None, None, None, "Declined"]}
        ... )
        >>> plot = ts.plot.flow(people, by="arm", excluded="why")
        >>> plot.alt
        'Flow of 4 subjects: 1 excluded, 3 randomized (A 2, B 1)'
    """
    asked = _read.question("flow", data, words)
    if not asked.people.by:
        raise InputError('flow(): name the column with the groups, by="group".')
    draft = Draft("flow", words, asked.data)
    said = _Said(asked, draft)
    top = said.top(excluded, assessed)
    stages = [
        said.allocation(received, not_received),
        said.follow_up(lost, stopped),
        said.analysis(analyzed, left_out),
    ]
    _Picture(draft, said, top, [s for s in stages if s]).draw(words.get("size"))
    return draft.finish(said.rows, said.alt(top))


# ---- who is where


@dataclass(frozen=True)
class Top:
    """What stands above the groups."""

    assessed: int
    excluded: list[tuple[str, int]]
    out: int
    randomized: int
    shown: bool
    """Is anything known about the time before the groups?"""


@dataclass(frozen=True)
class Stage:
    """One step of the trial, with a box for each group."""

    name: str
    boxes: list[list[Line]]
    """One for each group."""


class _Said:
    """Reads the words of the user, checks that they fit, and counts."""

    def __init__(self, asked: Ask, draft: Draft) -> None:
        self.asked, self.draft = asked, draft
        self.names = _read.subject_names(asked)
        groups = [g for g in asked.groups if g.kind == SINGLE]
        self.groups = [(", ".join(g.names), g.members) for g in groups]
        self.rows: list[dict[str, Any]] = []
        self.nobody = np.zeros(asked.people.count, bool)

    # ---- one step after the other

    def top(self, excluded: Any, assessed: int | None) -> Top:
        counts = _counts(excluded)
        why = None if counts else self.why(excluded, "excluded=")
        if why is not None:
            # A group such as "Screen failure" is not a group of the study.
            real = [g for g in self.groups if not g[1].any() or (g[1] & ~why.who).any()]
            self.groups = real or self.groups
        self.inside = self.nobody.copy()
        for _, members in self.groups:
            self._one_place(self.inside & members, "is in two groups of by=")
            self.inside |= members
        if not self.groups:
            raise InputError("flow(): nobody is in a group of by=.")
        if why is not None:
            self._one_place(
                why.who & self.inside, "is in a group of by=, but also in excluded="
            )
        outside = ~self.inside
        self._named_groups(outside & ~(why.who if why else self.nobody))
        randomized, out = int(self.inside.sum()), int(outside.sum())
        if counts:
            if out:
                raise InputError(
                    f"excluded=: the data already hold {out} without a group. Write "
                    "the column with their reason, not counts."
                )
            out = sum(counts.values())
        reasons = [*counts.items()]
        if why is not None:
            who = Why(outside, why.reasons)
            reasons = _largest(who.among(outside, "Reason not recorded"))
        total = randomized + out
        if assessed is not None:
            if isinstance(assessed, bool) or not isinstance(assessed, int):
                raise InputError(f"assessed=: write a number, not {assessed!r}.")
            if out and assessed != total:
                raise InputError(
                    f"The counts do not add up: {assessed} assessed, but {out} "
                    f"excluded and {randomized} randomized are {total}."
                )
            if assessed < total:
                raise InputError(
                    f"assessed=: {assessed} is less than the {total} subjects in the "
                    "data."
                )
            out, total = assessed - randomized, assessed
        shown = bool(out) or assessed is not None or excluded is not None
        if shown:
            self._row("Assessed for eligibility", "", "", total)
            self._row("Excluded", "", "", out)
            for name, n in reasons:
                self._row("Excluded", "", name, n)
        self._row("Randomized", "", "", randomized)
        return Top(total, reasons, out, randomized, shown)

    def allocation(self, received: Any, not_received: Any) -> Stage:
        got = None if received is None else self._who(received, "received=")
        why = self.why(not_received, "not_received=")
        if got is not None:
            self._randomized(got, "received=")
            if why is not None:
                self._one_place(
                    why.who & got, "received the treatment, but is in not_received="
                )
        elif why is not None:
            got = ~why.who
        boxes = []
        for name, group in self.groups:
            n = int(group.sum())
            self._row("Allocated to", name, "", n)
            lines = [_line(f"Allocated to {name}", n, bold=True)]
            if got is not None:
                lines.append(self._counted("Received it", name, group & got))
                missing = Why(~got, why.reasons if why else {})
                lines += self._with_reasons("Did not receive it", name, missing, group)
            boxes.append(lines)
        return Stage("Allocation", boxes)

    def follow_up(self, lost: Any, stopped: Any) -> Stage | None:
        gone, ended = self.why(lost, "lost="), self.why(stopped, "stopped=")
        if gone is not None and ended is not None:
            both = int((gone.who & ended.who & self.inside).sum())
            if both and gone.column != ended.column:
                self.draft.note(
                    f"{_read.people_text(both)} lost to follow-up "
                    f"{'is' if both == 1 else 'are'} not counted again under "
                    f"\N{LEFT DOUBLE QUOTATION MARK}Stopped treatment"
                    "\N{RIGHT DOUBLE QUOTATION MARK}."
                )
            only = {k: m & ~gone.who for k, m in ended.reasons.items()}
            ended = Why(ended.who & ~gone.who, only, ended.column)
        steps = [("Lost to follow-up", gone), ("Stopped treatment", ended)]
        known = [(name, why) for name, why in steps if why is not None]
        if not known:
            return None
        boxes = []
        for name, group in self.groups:
            lines = []
            for step, why in known:
                lines += self._with_reasons(step, name, why, group, bold=True)
            boxes.append(lines)
        return Stage("Follow-up", boxes)

    def analysis(self, analyzed: Any, left_out: Any) -> Stage | None:
        why = self.why(left_out, "left_out=")
        if analyzed is None:
            if why is None:
                return None
            sets = {"Analyzed": ~why.who}
        elif _by_name(analyzed):
            sets = {
                str(k): self._who(v, f"analyzed=, {k!r}") for k, v in analyzed.items()
            }
        else:
            sets = {"Analyzed": self._who(analyzed, "analyzed=")}
        if why is not None and len(sets) > 1:
            raise InputError(
                "left_out=: works with one analysis in analyzed=, not more."
            )
        for who in sets.values() if analyzed is not None else ():
            self._randomized(who, "analyzed=")
            if why is not None:
                self._one_place(why.who & who, "was analyzed, but is in left_out=")
        boxes = []
        for name, group in self.groups:
            lines = []
            for title, who in sets.items():
                self._row(
                    "Analyzed",
                    name,
                    title if len(sets) > 1 else "",
                    (group & who).sum(),
                )
                lines.append(_line(title, int((group & who).sum()), bold=True))
                missing = Why(~who, why.reasons if why else {})
                lines += self._with_reasons(
                    "Left out of the analysis", name, missing, group,
                    title if len(sets) > 1 else "",
                )  # fmt: skip
            boxes.append(lines)
        return Stage("Analysis", boxes)

    # ---- lines

    def _row(self, step: str, group: str, reason: str, count: Any) -> None:
        self.rows.append(
            {"step": step.removesuffix(" to"), "group": group, "reason": reason,
             "subjects": int(count)}
        )  # fmt: skip

    def _counted(self, step: str, group: str, who: Mask) -> Line:
        self._row(step, group, "", who.sum())
        return _line(step, int(who.sum()), 8)

    def _with_reasons(
        self, step: str, name: str, why: Why, group: Mask, title: str = "",
        bold: bool = False,
    ) -> list[Line]:  # fmt: skip
        """How many, and below it how many for each reason."""
        n = int((why.who & group).sum())
        self._row(step, name, title, n)
        lines = [_line(step, n, 0 if bold else 8, bold)]
        # The same order in every group: the most frequent reason of all first.
        everybody = why.among(self.inside, "Reason not recorded")
        order = [k for k, _ in _largest(everybody)]
        have = dict(why.among(group, "Reason not recorded"))
        if sum(have.values()) not in (0, n):
            raise InputError(f"{step}: the reasons do not add up to {n}.")
        for reason in order:
            if reason in have:
                self._row(step, name, reason, have[reason])
                lines.append(_line(reason, have[reason], 8 if bold else 16))
        return lines

    # ---- reading

    def why(self, said: Any, word: str) -> Why | None:
        """Who, and why: a column, a condition, or a text for each condition."""
        if said is None:
            return None
        if isinstance(said, Mapping) and not said:
            raise InputError(f"{word}: the dictionary is empty.")
        if isinstance(said, str) or _long(said):
            return self._column(said, word)
        if not isinstance(said, Mapping):
            raise InputError(
                f'{word}: write a column, or who it was, {{"treated": "yes"}}, '
                f"not {said!r}."
            )
        if not _by_name(said):
            only = next(iter(said)) if len(said) == 1 else None
            return Why(self._who(said, word), {}, only)
        reasons: dict[str, Mask] = {}
        who = self.nobody.copy()
        for name, one in said.items():
            mask = self._who(one, f"{word}, {name!r}")
            self._one_place(who & mask, f"has two reasons in {word}")
            reasons[str(name)] = mask
            who |= mask
        return Why(who, reasons)

    def _column(self, said: Any, word: str) -> Why:
        long = {"value": said} if isinstance(said, str) else dict(said)
        for key in long:
            if key not in _read.COLOR_KEYS:
                raise InputError(
                    f"{word}: {key!r} is not known. "
                    + nearest(key, _read.COLOR_KEYS, "Words are")
                )
        name = long["value"]
        if long.get("data") is not None:
            table, subject = _read.other_table(
                self.asked, long["data"], long.get("id"), long, word
            )
            table.need(name, word)
        else:
            table, subject = _read._table_with(self.asked, name, word)
            keep = table.where(long.get("where"), word)
            table, subject = table.keep(keep), subject[keep]
        levels = _read.values_in_order(self.asked, table, name)
        lost = unnamed(table, name, levels) & (subject >= 0) if levels else None
        if lost is not None and lost.any():
            more = sorted({text_of(v) for v in table.keep(lost).codes(name)[1]})
            raise InputError(
                f"levels=: {name} also holds {', '.join(map(repr, more[:5]))}. Name "
                "all reasons, because every subject must be counted."
            )
        who, reasons = self.nobody.copy(), {}
        for level in levels:
            mask = self.nobody.copy()
            rows = subject[level.mask]
            mask[rows[rows >= 0]] = True
            self._one_place(who & mask, f"has two reasons in {name}")
            reasons[level.label] = mask
            who |= mask
        if long.get("where") is not None:  # chosen, but the reason is empty
            who[subject[subject >= 0]] = True
        return Why(who, reasons, name)

    def _who(self, said: Any, word: str) -> Mask:
        """The subjects for whom this is true."""
        if not isinstance(said, Mapping):
            raise InputError(
                f'{word}: write who it was, {{"treated": "yes"}}, not {said!r}.'
            )
        table, subject = self._table(said)
        rows = subject[table.where(said, word)]
        out = self.nobody.copy()
        out[rows[rows >= 0]] = True
        return out

    def _table(self, said: Mapping[str, Any]) -> tuple[Data, Any]:
        people = self.asked.people
        first = all(k in people.table.names for k in said)
        if not first and all(k in self.asked.data.names for k in said):
            return self.asked.data, self.asked.rows.subject
        return people.table, people.subject

    # ---- does it fit?

    def _one_place(self, wrong: Mask, what: str) -> None:
        if wrong.any():
            self._stop(wrong, what)

    def _randomized(self, who: Mask, word: str) -> None:
        if (who & ~self.inside).any():
            self._stop(who & ~self.inside, f"is in {word}, but in no group of by=")

    def _stop(self, wrong: Mask, what: str) -> None:
        first = self.names[int(np.flatnonzero(wrong)[0])]
        n = int(wrong.sum())
        more = f" The same is true for {n - 1} more." if n > 1 else ""
        raise InputError(f"The counts do not add up: subject {first} {what}.{more}")

    def _named_groups(self, outside: Mask) -> None:
        """Who has a value in ``by=`` that ``levels=`` does not name?"""
        people = self.asked.people
        for name, levels in zip(people.by, people.by_levels, strict=True):
            rows = unnamed(people.table, name, levels) & outside[people.subject]
            if rows.any():
                value = text_of(people.table.keep(rows).codes(name)[1][0])
                raise InputError(
                    f"The counts do not add up: {int(rows.sum())} with {name} "
                    f"{value!r} are in no group. Name it in levels=, or in excluded=: "
                    f'{{"{name}": "{value}"}}.'
                )

    def alt(self, top: Top) -> str:
        what = f"Flow of {_read.people_text(top.assessed)}: "
        if top.shown:
            what += f"{top.out} excluded, "
        groups = ", ".join(f"{name} {int(m.sum())}" for name, m in self.groups)
        return f"{what}{top.randomized} randomized ({groups})"


def _long(said: Any) -> bool:
    """``{"value": "DCSREAS", "where": {...}}``, and not a condition."""
    return (
        isinstance(said, Mapping)
        and isinstance(said.get("value"), str)
        and (len(said) == 1 or bool({"data", "where", "id"} & set(said)))
    )


def _by_name(said: Any) -> bool:
    """``{"Adverse event": {"DCSREAS": "ADVERSE EVENT"}}``: a text, then who."""
    return isinstance(said, Mapping) and any(
        isinstance(v, Mapping) for v in said.values()
    )


def _counts(said: Any) -> dict[str, int]:
    """``{"Declined": 16}``: numbers that the user knows from elsewhere."""
    if not isinstance(said, Mapping) or not said:
        return {}
    if not all(isinstance(v, int) and not isinstance(v, bool) for v in said.values()):
        return {}
    if any(v < 0 for v in said.values()):
        raise InputError("excluded=: a count is below 0.")
    return {str(k): int(v) for k, v in said.items()}


def _largest(reasons: Sequence[tuple[str, int]]) -> list[tuple[str, int]]:
    """The most frequent first, "Other" and "not recorded" last."""

    def last(name: str) -> bool:
        return name.casefold().startswith(("other", "reason not recorded"))

    return sorted(reasons, key=lambda r: (last(r[0]), -r[1]))


def _line(text: str, n: int, indent: float = 0, bold: bool = False) -> Line:
    return Line(f"{text} (n\N{NO-BREAK SPACE}=\N{NO-BREAK SPACE}{n})", indent, bold)


# ---- drawing


def _overhang(
    names: Sequence[str], heights: Sequence[float]
) -> list[tuple[float, float]]:
    """How far the name of each stage reaches above and below its boxes.

    The first one has no room above, and the last one none below.
    """
    out = []
    for i, (name, high) in enumerate(zip(names, heights, strict=True)):
        more = max(wide(name, size=SIZE) + 4 - high, 0.0)
        share = 0.0 if i == 0 else 1.0 if i == len(names) - 1 else 0.5
        out.append((share * more, (1 - share) * more))
    return out


class _Picture:
    def __init__(
        self, draft: Draft, said: _Said, top: Top, stages: Sequence[Stage]
    ) -> None:
        self.draft, self.said, self.top, self.stages = draft, said, top, stages

    def draw(self, size: Any) -> None:
        draft, many = self.draft, len(self.said.groups)
        left = SIDE + 9
        if size is None:
            need = left + many * NARROW + (many - 1) * BETWEEN + 10
            draft.size = (max(WIDE, need / 72), draft.size[1])
        width = room(draft) - left
        column = min((width - (many - 1) * BETWEEN) / many, BROAD)
        if column < 60:
            raise InputError(
                f"size=: {draft.size[0]:g} inches is too narrow for {many} groups."
            )
        middle = left + width / 2
        start = middle - (many * column + (many - 1) * BETWEEN) / 2
        centers = [start + column / 2 + i * (column + BETWEEN) for i in range(many)]
        first = [_line("Assessed for eligibility", self.top.assessed, bold=True)]
        out = [_line("Excluded", self.top.out, bold=True)]
        out += [_line(name, n, 8) for name, n in self.top.excluded]
        second = [_line("Randomized", self.top.randomized, bold=True)]
        trunk = min(170.0, width)
        beside = min(width / 2 - 22, 260.0)
        heights = [
            max(box_height(lines, column) for lines in stage.boxes)
            for stage in self.stages
        ]
        h_first = box_height(first, trunk)
        h_out, h_second = box_height(out, beside), box_height(second, trunk)
        before = h_first + h_out + 18 if self.top.shown else 0
        names = ["Enrollment", *(s.name for s in self.stages)]
        over = _overhang(names, [before + h_second, *heights])
        down = [
            max(DOWN + (9 if many > 1 and not i else 0), a[1] + b[0] + 3)
            for i, (a, b) in enumerate(pairwise(over))
        ]
        fork = down[0]
        need = before + h_second + sum(heights) + sum(down) + 2
        height = fit_height(draft, need, size)
        # A page that is higher than needed gets longer arrows.
        extra = (height - need) / (len(heights) + (2 if self.top.shown else 0))
        ax = sheet(draft, height)
        y = height - 1
        strips: list[tuple[float, float]] = []
        if self.top.shown:
            box(draft, ax, first, middle - trunk / 2, y - h_first, trunk, h_first)
            low = y - before - 2 * extra
            side = low + (before - h_first + 2 * extra - h_out) / 2
            box(draft, ax, out, middle + 22, side, beside, h_out)
            arrow(ax, (middle, y - h_first), (middle, low))
            arrow(ax, (middle, side + h_out / 2), (middle + 22, side + h_out / 2))
            strip_top, y = y, low
        else:
            strip_top = y
        box(draft, ax, second, middle - trunk / 2, y - h_second, trunk, h_second)
        y -= h_second
        strips.append((strip_top, y))
        bus = y - (fork + extra) / 2
        arrow(ax, (middle, y), (middle, bus), head=False)
        if many > 1:
            arrow(ax, (centers[0], bus), (centers[-1], bus), head=False)
        for x in centers:
            arrow(ax, (x, bus), (x, y - fork - extra))
        y -= fork + extra
        for i, (stage, high) in enumerate(zip(self.stages, heights, strict=True)):
            for x, lines in zip(centers, stage.boxes, strict=True):
                if i:
                    arrow(ax, (x, y + down[i] + extra), (x, y))
                box(draft, ax, lines, x - column / 2, y - high, column, high)
            strips.append((y, y - high))
            y -= high + (down[i + 1] + extra if i + 1 < len(down) else 0)
        for name, (a, b), (above, below) in zip(names, strips, over, strict=True):
            self._strip(ax, name, a + above, b - below)

    def _strip(self, ax: Any, name: str, top: float, low: float) -> None:
        """The name of the stage, turned, at the left edge."""
        from matplotlib.patches import Rectangle

        ax.add_patch(
            Rectangle((0, low), SIDE, top - low, facecolor=STRIPE, edgecolor="none")
        )
        write(
            ax,
            name,
            SIDE / 2,
            (top + low) / 2,
            rotation=90,
            va="center",
            rotation_mode="default",
        )
