"""The way of the subjects through a study: the diagram that CONSORT asks for."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise
from typing import Any

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from .._ask import Ask
from .._data import Data, Mask, text_of
from .._errors import InputError, nearest
from .._groups import SINGLE, unnamed
from .._missing import note_on_codes
from . import _read
from ._colors import INK
from ._layout import Box, Layout, Page, Text, TooSmall, middle, readable
from ._measure import Font, Run, width
from ._parts import parts_of
from ._spec import Mark, Spec
from .figure import Figure, of_study

REST = "Reason not recorded"


@of_study
def flow(
    data: IntoDataFrame | None = None,
    *,
    by: str | Sequence[str] | None = None,
    excluded: str | Mapping[str, Any] | None = None,
    assessed: int | None = None,
    received: Mapping[str, Any] | None = None,
    not_received: str | Mapping[str, Any] | None = None,
    lost: str | Mapping[str, Any] | None = None,
    stopped: str | Mapping[str, Any] | None = None,
    analyzed: Mapping[str, Any] | None = None,
    excluded_from_analysis: str | Mapping[str, Any] | None = None,
    id: str | None = None,
    one_row_per_subject: bool = False,
    where: Mapping[str, Any] | None = None,
    na_values: Mapping[str, Any] | None = None,
    pages: str | Sequence[str] | None = None,
    subject_data: Any = None,
    levels: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Figure:
    """Draw a CONSORT flow diagram: how many subjects reached each stage of a trial.

    All numbers are counted from the data. If they do not add up, an error names a
    subject that does not fit. To change a part, call the method with its name:
    ``.boxes(linewidth=0.5)``, ``.group("Placebo", color="#CFE0F3")``,
    ``.replace_text({"Randomized": "Randomised"})``.

    Args:
        data: Data frame with one row for each subject. After ``ts.subject_data``, leave
            out ``data``, ``id`` and ``by``.
        by: Variable with the groups, for example ``by="arm"``. A subject without a
            group was not randomized and counts as excluded.
        excluded: The reason why subjects were not randomized: a variable, for example
            ``excluded="why_not_included"``, a condition for each reason, or counts that
            you know, for example ``excluded={"Declined": 16, "Too ill": 5}``.
        assessed: Number of subjects assessed for eligibility, for example
            ``assessed=306``. Needed only if the data do not hold all of them.
        received: Condition for the subjects who received the treatment, for example
            ``received={"treated": "yes"}``.
        not_received: The reason why subjects did not receive the treatment, in the
            forms of ``stopped``, for example ``not_received="why_not"``. Without
            ``received``, all others count as treated.
        lost: Subjects lost to follow-up, for example
            ``lost={"why_ended": "Lost to follow-up"}``. A subject in both ``lost`` and
            ``stopped`` counts in ``lost``.
        stopped: Subjects who stopped the treatment, and the reason: a variable that is
            empty for all others, for example ``stopped="why_stopped"``, a condition, or
            a condition for each reason, for example
            ``stopped={"Adverse event": {"why": "AE"}, "Death": {"why": "died"}}``. If
            the variable has a value for those who completed, select the rows:
            ``stopped={"value": "why", "where": {"completed": "no"}}``.
        analyzed: Condition for the subjects in the analysis, for example
            ``analyzed={"in_analysis": "yes"}``. For several analyses, a name and a
            condition for each.
        excluded_from_analysis: The reason why subjects are not in the analysis, in the
            forms of ``stopped``, for example
            ``excluded_from_analysis="why_not_analyzed"``. Only for one analysis.
        id: Variable that identifies the subject, for example ``id="patient"``.
        one_row_per_subject: ``True`` in place of ``id``, if each row of the data is one
            subject and no variable identifies the subject.
        where: Selects rows, for example ``where={"country": "France"}``.
        na_values: Values that stand for a missing one, by variable: ``{"AVAL": [-9]}``.
            They become empty before every ``where=``, and a note says how many.
        pages: One picture for each value of this variable, or for each combination of a
            list of variables: ``pages=["SEX", "AGEGR1"]``.
        subject_data: Data frame with all subjects, or ``ts.subject_data(...)``.
        levels: Order and names of the groups, for example
            ``levels={"arm": ["Placebo", "Drug"]}``.
        labels: Labels for your variables, for example ``labels={"arm": "Treatment"}``.

    Returns:
        A `Figure`. ``.numbers`` has a row for each count.

    Raises:
        InputError: The numbers do not add up, or a subject has two reasons.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"arm": ["A", "A", "B", None], "why": [None, None, None, "Declined"]}
        ... )
        >>> plot = ts.plot.flow(
        ...     people, one_row_per_subject=True, by="arm", excluded="why"
        ... )
        >>> plot.alt
        'Flow of 4 subjects: 1 excluded, 3 randomized (A 2, B 1)'
    """
    words = {
        "id": id, "by": by, "where": where, "subject_data": subject_data,
        "levels": levels, "labels": labels,
        "one_row_per_subject": one_row_per_subject,
    }  # fmt: skip
    asked = _read.question("flow", data, words, counts=True)
    if not asked.people.by:
        raise InputError('flow(): name the variable with the groups, by="group".')
    said = _Said(asked)
    top = said.top(excluded, assessed)
    stages = [
        said.allocation(received, not_received),
        said.follow_up(lost, stopped),
        said.analysis(analyzed, excluded_from_analysis),
    ]
    groups = tuple(name for name, _ in said.groups)
    picture = _Picture(groups, top, [s for s in stages if s])
    return Figure._of(
        Spec(
            "flow", parts_of("flow"), (), groups=groups, notes=tuple(said.notes),
            alt=said.alt(top), numbers=tuple(said.rows), data=asked.data,
            statistics=tuple(
                {k: r[k] for k in ("step", "group", "reason")}
                | {"statistic": "n", "value": float(r["subjects"])} for r in said.rows
            ),
            sheet=picture.page,
        )
    )  # fmt: skip


# ---- who is where


@dataclass(frozen=True)
class Line:
    """One line of a box, and how many."""

    text: str
    count: int
    indent: int = 0
    bold: bool = False
    group: str = ""
    """Stands after the text. ``.replace_text()`` changes each, or both together."""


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

    def __init__(self, asked: Ask) -> None:
        self.asked = asked
        self.notes = note_on_codes(asked.data, asked.people.table)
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
                    "the variable with their reason, not counts."
                )
            out = sum(counts.values())
        reasons = [*counts.items()]
        if why is not None:
            who = Why(outside, why.reasons)
            reasons = _largest(who.among(outside, REST))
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
            lines = [Line("Allocated to", n, bold=True, group=name)]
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
                self.notes.append(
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
        why = self.why(left_out, "excluded_from_analysis=")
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
                "excluded_from_analysis=: works with one analysis in analyzed=, not "
                "more."
            )
        for who in sets.values() if analyzed is not None else ():
            self._randomized(who, "analyzed=")
            if why is not None:
                self._one_place(
                    why.who & who, "was analyzed, but is in excluded_from_analysis="
                )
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
                lines.append(Line(title, int((group & who).sum()), bold=True))
                missing = Why(~who, why.reasons if why else {})
                lines += self._with_reasons(
                    "Excluded from analysis", name, missing, group,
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
        return Line(step, int(who.sum()), 1)

    def _with_reasons(
        self, step: str, name: str, why: Why, group: Mask, title: str = "",
        bold: bool = False,
    ) -> list[Line]:  # fmt: skip
        """How many, and below it how many for each reason."""
        n = int((why.who & group).sum())
        self._row(step, name, title, n)
        lines = [Line(step, n, 0 if bold else 1, bold)]
        # The same order in every group: the most frequent reason of all first.
        everybody = why.among(self.inside, REST)
        order = [k for k, _ in _largest(everybody)]
        have = dict(why.among(group, REST))
        if sum(have.values()) not in (0, n):
            raise InputError(f"{step}: the reasons do not add up to {n}.")
        for reason in order:
            if reason in have:
                self._row(step, name, reason, have[reason])
                lines.append(Line(reason, have[reason], 1 if bold else 2))
        return lines

    # ---- reading

    def why(self, said: Any, word: str) -> Why | None:
        """Who, and why: a variable, a condition, or a text for each condition."""
        if said is None:
            return None
        if isinstance(said, Mapping) and not said:
            raise InputError(f"{word}: the dictionary is empty.")
        if isinstance(said, str) or _long(said):
            return self._column(said, word)
        if not isinstance(said, Mapping):
            raise InputError(
                f'{word}: write a variable, or who it was, {{"treated": "yes"}}, '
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
                    + nearest(key, _read.COLOR_KEYS)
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


# ---- the picture


@dataclass(frozen=True)
class _Row:
    """One printed line of a box."""

    x: float
    line: tuple[Run, ...]
    font: Font


class _Picture:
    """Finds a place for every box. In points, from the lower left corner."""

    def __init__(self, groups: Sequence[str], top: Top, stages: Sequence[Stage]):
        self.groups, self.top, self.stages = groups, top, stages

    def page(self, layout: Layout, wide: float, room: float | None) -> Page:
        self.layout, looks = layout, layout.looks
        size = looks.font("data_labels", own=PLAIN).size
        self.inset, down = 0.75 * size, 2.1 * size
        self.out = Page(wide, 0.0)
        # A group that is hidden has no column.
        arms = [
            (i, g) for i, g in enumerate(self.groups)
            if looks.visible("boxes", g) or looks.visible("data_labels", g)
        ]  # fmt: skip
        many, stages = max(len(arms), 1), self.stages if arms else ()
        names = ["Enrollment", *(s.name for s in stages)]
        head = looks.font("panel_labels")
        lines = [layout.lines(n, head)[0] for n in names]
        strip = head.line + 4 if looks.visible("panel_labels") else 0.0
        left, between = strip + (9 if strip else 1), 1.4 * size
        column = (wide - 1 - left - (many - 1) * between) / many
        longest = max((self.word(s.boxes[i], g) for s in stages for i, g in arms),
                      default=0.0)  # fmt: skip
        self.fits(longest, column, many)
        column = min(column, max(31 * size, longest))
        middle_ = (left + wide - 1) / 2
        step = column + between
        centers = [middle_ + (k - (many - 1) / 2) * step for k in range(len(arms))]

        # How high everything is.
        first = [Line("Assessed for eligibility", self.top.assessed, bold=True)]
        second = [Line("Randomized", self.top.randomized, bold=True)]
        out = [Line("Excluded", self.top.out, bold=True)]
        out += [Line(name, n, 1) for name, n in self.top.excluded]
        whole = max(self.widest(v, "") for v in (first, second)) + 2 * self.inset + 1
        trunk = min(max(whole, column), wide - 1 - left)
        aside = 2.75 * size
        beside = (wide - 1 - left) / 2 - aside
        for lines_, space, share in ((first + second, trunk, 1), (out, beside, 2)):
            self.fits(self.word(lines_, ""), space, share)
        edge = (step * (many - 1) + column) / 2 - aside  # it ends with the last arm
        beside = min(beside, max(edge, 24 * size, self.word(out, "")))
        cells = [[self.rows(s.boxes[i], g, column) for i, g in arms] for s in stages]
        highs = [max(map(self.height, row)) for row in cells]
        top_rows = [self.rows(v, "", trunk) for v in (first, second)]
        out_rows = self.rows(out, "", beside)
        h_first, h_second = map(self.height, top_rows)
        h_out = self.height(out_rows)
        before = h_first + h_out + 2 * size if self.top.shown else 0.0
        highs = [before + h_second, *highs]
        over = _overhang([width(v, head) + 6 if strip else 0.0 for v in lines], highs)
        gaps = [
            max(down + (size if many > 1 and not i else 0), a[1] + b[0] + 3)
            for i, (a, b) in enumerate(pairwise(over))
        ]
        need = sum(highs) + sum(gaps) + 2
        if room is not None and room < need - 0.5:
            raise TooSmall(
                "the boxes have no room below each other", more_height=need - room
            )
        # A page that is higher than needed gets longer arrows.
        extra = max((room or need) - need, 0.0)
        extra /= max(len(gaps) + 2 * self.top.shown, 1)
        gaps = [g + extra for g in gaps]
        before += 2 * extra if self.top.shown else 0.0
        highs[0] = before + h_second
        self.out.height = room or need

        # From top to bottom.
        y = self.out.height - 1
        if self.top.shown:
            self.box(top_rows[0], "", middle_ - trunk / 2, y - h_first, trunk, h_first)
            side = y - h_first - (before - h_first) / 2
            self.box(out_rows, "", middle_ + aside, side - h_out / 2, beside, h_out)
            self.arrow((middle_, y - h_first), (middle_, y - before))
            self.arrow((middle_, side), (middle_ + aside, side))
        low = y - before - h_second
        self.box(top_rows[1], "", middle_ - trunk / 2, low, trunk, h_second)
        ends = [(y, low)]
        if many > 1 and gaps:
            bus = low - gaps[0] / 2
            self.arrow((middle_, low), (middle_, bus), head=False)
            self.arrow((centers[0], bus), (centers[-1], bus), head=False)
        for i, (row, high) in enumerate(zip(cells, highs[1:], strict=True)):
            start = bus if many > 1 and not i else low
            y = low - gaps[i]
            low = y - high
            ends.append((y, low))
            for (_, g), x, rows in zip(arms, centers, row, strict=True):
                self.arrow((x, start), (x, y))
                self.box(rows, g, x - column / 2, low, column, high)
        for line, (a, b), (up, more) in zip(lines, ends, over, strict=True):
            if strip:
                self.strip(line, head, a + up, b - more, strip)
        return self.out

    # ---- texts

    def font(self, one: Line, group: str) -> Font:
        own = {**PLAIN, "bold": one.bold}
        font = self.layout.looks.font("data_labels", group, own=own)
        if not (look := self.look(group)):
            return font
        if font.color == look["color"]:  # the color of a group is for its boxes
            font = replace(font, color=self.layout.looks.base().color)
        return readable(font, look["color"])

    def text(self, one: Line) -> str:
        text = self.layout.own(one.text)
        if one.group:
            whole = f"{one.text} {one.group}"
            own = self.layout.own(whole)
            text = f"{text} {self.layout.own(one.group)}" if own == whole else own
        return f"{text} (n = {one.count})"

    def widest(self, lines: Sequence[Line], group: str) -> float:
        return max(width(self.text(v), self.font(v, group)) for v in lines)

    def word(self, lines: Sequence[Line], group: str) -> float:
        """How wide a box has to be for its longest word."""
        rows = self.rows(lines, group, 1.0)
        return max(r.x + width(r.line, r.font) for r in rows) + 2 * self.inset

    def fits(self, need: float, space: float, share: int) -> None:
        """``share``: how many boxes stand side by side in the width of the page."""
        if need > space + 0.01:
            raise TooSmall(
                "the boxes have no room for their words", share * (need - space)
            )

    def rows(self, lines: Sequence[Line], group: str, wide: float) -> list[_Row]:
        """The printed lines of a box. The second line of a reason stands further in."""
        out = []
        for one in lines:
            font = self.font(one, group)
            x, room = one.indent * font.size, wide - 2 * self.inset
            found = self.layout.lines(self.text(one), font, room - x)
            more = 0.8 * font.size if one.indent else 0.0
            if len(found) > 1:
                found = self.layout.lines(self.text(one), font, room - x - more)
            out += [_Row(x + more * (i > 0), v, font) for i, v in enumerate(found)]
        return out

    def height(self, rows: Sequence[_Row]) -> float:
        return sum(r.font.line for r in rows) + 2 * self.inset

    # ---- what is drawn

    def look(self, group: str) -> dict[str, Any]:
        """Empty if the boxes are hidden."""
        looks = self.layout.looks
        own = {"color": "white", "edgecolor": INK, "linewidth": 0.8}
        shown = looks.visible("boxes", group)
        return looks.look("boxes", group, own=own) if shown else {}

    def box(
        self, rows: Sequence[_Row], group: str, x: float, y: float, w: float, h: float
    ) -> None:
        if look := self.look(group):
            self.out.boxes.append(Box(x, y, w, h, look, part="boxes"))
        if not self.layout.looks.visible("data_labels", group):
            return
        at = y + h - self.inset
        for row in rows:
            place = middle(at - row.font.line / 2, row.font)
            left = x + self.inset + row.x
            self.out.texts.append(Text(left, place, row.line, row.font, "data_labels"))
            at -= row.font.line

    def arrow(
        self, start: tuple[float, float], end: tuple[float, float], head: bool = True
    ) -> None:
        if self.layout.looks.visible("arrows"):
            x, y = np.array([start, end], float).T
            own = {"color": INK, "linewidth": 0.8}
            caps = 5.0 if head else 0.0
            self.out.marks.append(Mark("arrows", "line", x, y, own=own, caps=caps))

    def strip(
        self, line: tuple[Run, ...], font: Font, top: float, low: float, wide: float
    ) -> None:
        """The name of the stage, turned, at the left edge."""
        looks = self.layout.looks
        if looks.visible("stripes"):
            look = looks.look("stripes")
            self.out.boxes.append(Box(0, low, wide, top - low, look, part="stripes"))
        x, y = wide / 2 + 0.36 * font.size, (top + low - width(line, font)) / 2
        self.out.texts.append(Text(x, y, line, font, "panel_labels", 90.0))


PLAIN = {"fontsize": 1.0}
"""The texts of the boxes are the figure, so they have the full size."""


def _overhang(
    names: Sequence[float], heights: Sequence[float]
) -> list[tuple[float, float]]:
    """How far the name of each stage reaches above and below its boxes.

    The first one has no room above, and the last one none below.
    """
    out = []
    for i, (name, high) in enumerate(zip(names, heights, strict=True)):
        more, share = max(name - high, 0.0), i / max(len(names) - 1, 1)
        out.append((share * more, (1 - share) * more))
    return out
