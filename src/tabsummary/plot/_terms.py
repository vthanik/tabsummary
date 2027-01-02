"""Adverse events and other events: how many subjects of each group have which one.

`_counted` counts them. Here stand the words of the figures, and the notes.
"""

from __future__ import annotations

import re
import warnings
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from .._ask import Ask, condition, listed
from .._data import Data, is_frame
from .._errors import InputError, one_of
from .._groups import Group, levels_of, not_shown
from .._order import check_top, least_note, sort_of, top_notes
from .._package_words import FIGURE_DENOMINATORS, Word, chosen_one
from ..stat._answer import Answer
from . import _levels, _read
from ._base import Draft
from ._counted import ANY, GROUP, NO_ROWS, Counter, Rules
from ._counted import Count as Count
from ._counted import Term as Term

Triple = tuple[float, float, float]

MEASURES = {
    "difference": "Difference (percentage points)",
    "risk ratio": "Risk ratio",
    "odds ratio": "Odds ratio",
}


@dataclass
class Terms:
    """All lines, in the order of the table."""

    counter: Counter
    label: str
    panels: list[str]
    lines: list[Term]
    levels: list[str]
    """The levels of ``stack=``."""
    title: str = ""
    """What stands above the names. The bare name of a variable says nothing."""

    @property
    def asked(self) -> Ask:
        return self.counter.asked

    @property
    def groups(self) -> list[Group]:
        return self.asked.groups

    @property
    def people(self) -> int:
        """Subjects of the groups that are shown."""
        return int(_read.in_groups(self.asked).sum())

    def names(self) -> list[str]:
        """The names of the lines, in one order for all panels."""
        return self.counter.in_order(self.lines)

    def denominator(self, panel: str, group: Group, name: str) -> int:
        """What 100% is in a line, also if nobody has it."""
        for term in self.lines:
            if (term.panel, term.name) == (panel, name):
                return term.counts[group.key].denominator
        block = self.asked.blocks()[self.panels.index(panel)]
        found: dict[str, int] = self.asked.once(
            ("out of", panel, name),
            lambda: self.counter.denominator(block, [name], NO_ROWS),
        )
        return found[group.key]

    def whole(self, panel: str, group: Group) -> int | None:
        """The number that is 100% of a group, for the legend and the headings.

        ``None`` if it differs between the lines. The subjects of ``at_risk=`` do not
        count here: a note tells how many can have such an event.
        """
        if self.counter.base == GROUP:
            block = self.asked.blocks()[self.panels.index(panel)]
            return next(g.count for g in block.people.groups if g.key == group.key)
        names = {t.name for t in self.lines if t.name not in self.counter.risk}
        some = {self.denominator(panel, group, name) for name in names}
        return some.pop() if len(some) == 1 else None


def read_terms(
    name: str, data: Any, column: Any, words: Mapping[str, Any], *,
    heading: str | None = None, stack: str | None = None,
    at_least: Any = None, top: Any = None,
    sort: Any = None, ascending: Any = None, at_risk: Any = None,
    sort_by: Any = None, denominator: Any = None, denominator_by: Any = None,
    confidence: float = 0.95, line: str = "line",
    known_order: bool = False,
) -> tuple[Terms, Draft]:  # fmt: skip
    """Count the subjects.

    ``stack``: each one once, at its highest level there. ``line``: what the figure has
    for a line of the table, for the notes. ``known_order``: CR stands before PR,
    even if PR is more frequent.
    """
    from ..stat._input import confidence_level

    check_top(name, top)
    data, column = _read.split_first(data, column)
    sort = sort_of(sort, sort_by, what="a variable or a treatment")
    whole = chosen_one(
        denominator, denominator_by, FIGURE_DENOMINATORS, "denominator"
    )
    whole = Word.COLUMN_N if whole is None else whole
    has_people = words.get("subject_data") is not None
    if whole is not Word.COLUMN_N:
        words = _with_people(data, words)
    asked = _read.question(name, data, words, events=True, counts=True)
    asked.confidence = confidence_level(confidence)
    column = _read.column(asked, column, 'the events, such as "term".')
    if words.get("subject_data") is None and asked.people.id and asked.people.twice:
        raise InputError(
            f"{name}(): subject_data=: give the table with all subjects. The data have "
            "several rows for a subject, and nobody without an event is in them, so "
            "100% is not known." + _ONLY_ROWS * (name == "bars")
        )
    columns = [c for c in (heading, column, stack) if c is not None]
    for one, word in ((heading, "row_groups="), (stack, "stack=")):
        if one is not None:
            asked.data.need(one, word)
    if stack is not None and stack not in asked.levels:
        # Mild, moderate, severe: nobody has to write this order.
        found = _levels.in_order(asked, asked.data, stack)
        if found and all(_levels.severity(v.label) is not None for v in found):
            asked.levels = {**asked.levels, stack: [v.label for v in found]}
    if known_order and sort is None and column not in asked.levels:
        if order := _levels.known_order(asked.data, column):
            if isinstance(ascending, bool):
                raise InputError(
                    f"ascending=: {column} has a known order, {order[0]} to "
                    f'{order[-1]}. To sort it, write sort= too: sort="frequency".'
                )
            asked.levels = {**asked.levels, column: order}
    if len(set(columns)) < len(columns):
        raise InputError(f"{name}(): {column} is listed twice.")
    _read.split(asked, words.get("panels"))
    asked.options |= {
        "columns": {c: asked.data.label(c) for c in columns}, "sort": sort,
        "ascending": ascending, "at_least": at_least, "top": top, "at_risk": at_risk,
        "whole": whole,
    }  # fmt: skip
    path = [c for c in columns if c != stack]
    _check_order_words(asked, path)
    counter = Counter(asked, path, stack)
    panels = [b.label for b in asked.blocks()] or [""]
    tops = [
        term
        for panel, block in zip(panels, asked.blocks(), strict=False)
        for term in counter.lines(panel, block)
    ]
    lines = [one for top in tops for one in (top, *top.below)]
    counter.check_no_line(lines, people=has_people)
    levels: list[str] = []
    if stack is not None:
        seen = {level for one in lines for level in one.parts}
        levels = [x.label for x in counter.all_levels(stack) if x.label in seen]
    label = asked.data.label(column)
    title = "" if label == column else label
    notes = _notes(counter, tops, line)
    return Terms(counter, label, panels, lines, levels, title), Draft(notes)


def read_panels(
    name: str, data: Any, column: Any, words: Mapping[str, Any], *,
    at_least: Any, top: Any, **said: Any,
) -> tuple[Terms, Draft, list[str]]:  # fmt: skip
    """The lines of a figure with one axis for all panels, their notes and names.

    What is frequent in one panel has its percent in all of them.
    """
    terms, draft = read_terms(
        name, data, column, words, at_least=at_least, top=top, **said
    )
    shown = {t.name for t in terms.lines}
    if (at_least, top) != (None, None) and len(terms.panels) > 1:
        terms, _ = read_terms(name, data, column, words, **said)
    return terms, draft, [n for n in terms.names() if n in shown]


def _check_order_words(asked: Ask, path: Sequence[str]) -> None:
    """Stop if ``ascending=`` or ``levels=`` say what cannot happen."""
    sort, ascending = asked.options["sort"], asked.options["ascending"]
    if isinstance(ascending, bool) and sort is None and path[-1] in asked.levels:
        raise InputError(
            f"ascending=: levels= gives the order of {path[-1]}. To sort it, write "
            f'sort= too, for example sort={Word.ALPHABETICAL}.'
        )
    for name in ascending if isinstance(ascending, Mapping) else ():
        if name in asked.levels and not (isinstance(sort, Mapping) and name in sort):
            raise InputError(
                f"ascending=: levels= gives the order of {name}. To sort it, name it "
                f"in sort= too: sort={{{name!r}: {Word.ALPHABETICAL}}}."
            )
    said = asked.levels.get(path[-1])
    if len(path) < 2 or path[-1] in asked.below or not isinstance(said, Mapping):
        return
    above = {one.label for one in levels_of(asked.data, path[0], asked.levels)}
    for text, values in said.items():
        if text in above and isinstance(values, list | tuple):
            own = ", ".join(f"{str(v)!r}: {v!r}" for v in values)
            raise InputError(
                f"levels=: {text!r} is a row above {path[-1]}. For the levels below it "
                f"write a dictionary: {{{path[-1]!r}: {{{text!r}: {{{own}}}}}}}. A "
                "list joins its values in one row."
            )


# ---- notes


def _notes(counter: Counter, tops: Sequence[Term], line: str) -> list[str]:
    """What a reader must know about the counts."""
    asked, column, stack = counter.asked, counter.columns[-1], counter.stack
    notes = asked.notes()
    if asked.people.id is None:
        notes.append("Each row of the data is counted as one subject.")
    elif stack is not None:
        if _several(asked, column, stack):
            bare = re.sub(WORST, "", asked.data.label(stack).strip()) or "level"
            bare = _read.in_text(bare)
            notes.append(f"Each subject is counted at the highest {bare}.")
    elif _in_several(counter, tops):
        notes.append(
            "Each subject is counted once in each row and can be in more than one row."
        )
    if said := _base_text(asked, counter.base):
        notes.append(f"Percentages are based on {said}.")
    counter.warn_at_risk()
    notes += _risk_notes(asked, counter.risk)
    classes = asked.panels or len(counter.columns) > 1
    least = least_note(asked, asked.data.label(column) if classes else None)
    if asked.panels:
        where = " of any panel" if asked.people.by else " in any panel"
        least = least.replace(" are shown.", f"{where} are shown.")
    notes.append(least)
    if counter.hides:
        label = asked.data.label
        outer = label(counter.columns[0]) if len(counter.columns) > 1 else None
        panel = label(asked.panels) if asked.panels else None
        notes += top_notes(
            label(column), counter.top or 0, outer, counter.more, panel
        )
    for name in asked.options["columns"]:
        if name in asked.levels:
            notes.append(_not_shown(counter, name))
    start = f"{line.capitalize()}s with"
    texts = [text.replace("Rows with", start) for text in dict.fromkeys(notes) if text]
    return [text.replace(": rows with", f": {line}s with") for text in texts]


WORST = re.compile(r"^(highest|maximum|minimum|worst)\s+", re.IGNORECASE)
"""The start of a label. "At the highest worst grade" would say it twice."""


def _not_shown(counter: Counter, name: str) -> str:
    """The note on values that ``levels=`` does not name."""
    asked, label = counter.asked, counter.asked.data.label(name)
    levels = levels_of(asked.data, name, asked.levels)
    also = counter.elsewhere.get(name)
    text = not_shown(asked, name, levels, counter.grouped, label, also=also)
    if text and name == counter.stack:
        text += (
            " A subject whose highest value is one of them is not shown at a lower one."
        )
    return text or ""


def _in_several(counter: Counter, tops: Sequence[Term]) -> bool:
    """Is a subject in two lines of a panel? The classes above do not count here."""
    for panel in {top.panel for top in tops}:
        own = [top for top in tops if top.panel == panel]
        lines = [one for top in own for one in top.below] or own
        each = [
            np.unique(counter.subject[one.rows[counter.grouped[one.rows]]])
            for one in lines
        ]
        together = np.concatenate(each)
        if len(np.unique(together)) < len(together):
            return True
    return False


def _base_text(asked: Ask, base: Any) -> str:
    """What 100% is, if it is not the whole group."""
    label = asked.data.label
    if base == GROUP:
        return ""
    if base == ANY:
        # A panel of the data, such as one test, has its own
        own = asked.panels
        said = "subjects with at least one record in the data"
        if own is None or asked.of_subject(own):
            return said
        return f"{said} for the same {label(own)}"
    cut = [] if asked.of_subject(base) else _cut_whole(asked, base)
    return f"subjects with the same {listed([label(base), *cut])}"


def _cut_whole(asked: Ask, base: str) -> list[str]:
    """The conditions of ``where=`` that also took subjects out of the 100%."""
    who = asked.options.get("id") or asked.people.id
    if asked.data.before is None or who is None:
        return []
    full, rules = asked.data.before
    if base not in full.names:
        return []
    whole = full.codes(base)[0]
    pairs = np.unique(
        np.stack([whole, full.codes(who)[0]]), axis=1, return_inverse=True
    )[1].reshape(-1)
    said = []
    for name, want in rules.items():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            kept = full.where({name: want})
        same = np.isin(whole, whole[kept])
        if len(np.unique(pairs[same])) > len(np.unique(pairs[kept])):
            said.append(condition(asked.data.label(name), want))
    return said


def _risk_notes(asked: Ask, risk: Mapping[str, Rules]) -> list[str]:
    """Who 100% is in the lines of ``at_risk=``: one note for all that are alike."""

    def label(name: str) -> str:
        table = asked.data if name in asked.data.names else asked.people.table
        return table.label(name)

    alike: dict[Any, list[str]] = {}
    for line, rules in risk.items():
        said = tuple((label(name), want) for name, want in rules.items())
        text = ", ".join(condition(name, want) for name, want in said)
        alike.setdefault(text, []).append(line.strip())
    return [
        f"{_some(lines)}: percentages are based only on subjects with {text}."
        for text, lines in alike.items()
    ]


def _some(names: Sequence[str]) -> str:
    """``"A, B and C"``, and not more than five."""
    if len(names) > 5:
        return f"{', '.join(names[:4])} and {len(names) - 4} more rows"
    return listed(names)


def _several(asked: Ask, column: str, stack: str) -> bool:
    """Has a subject several levels in one bar? If not, no level is the highest."""
    subject = asked.rows.subject
    bar, level = asked.data.codes(column)[0], asked.data.codes(stack)[0]
    use = (subject >= 0) & (bar >= 0) & (level >= 0)
    pairs = np.unique(np.column_stack([subject, bar, level])[use], axis=0)
    return len(pairs) > len(np.unique(pairs[:, :2], axis=0))


_ONLY_ROWS = (
    ' If only subjects with a row count, write denominator="with_record", or '
    'the variable that tells 100% apart, such as denominator_by="visit".'
)


def _with_people(data: Any, words: Mapping[str, Any]) -> Mapping[str, Any]:
    """If only subjects with a row are 100%, the data have all of them."""
    id, by = words.get("id"), words.get("by")
    if id is None or words.get("subject_data") is not None or not is_frame(data):
        return words
    table = Data(data)
    names = [id, *([by] if isinstance(by, str) else by or ())]
    if any(name not in table.names for name in names):
        return words  # the message comes later
    each = table.frame.select(dict.fromkeys(names)).unique(maintain_order=True)
    if len(each) > each[id].n_unique():
        return words  # a subject in two groups
    return {**words, "subject_data": each.to_native()}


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
    return what(
        [a.n, b.n], [a.denominator, b.denominator], confidence=confidence, **more
    )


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


def limits_of_effects(
    measure: str, middles: Sequence[float], ends: Sequence[float] = ()
) -> tuple[float, float]:
    """The lowest and highest value of the axis for a difference or a ratio."""
    ratio = measure != "difference"
    null = 1.0 if ratio else 0.0
    middles = [v for v in middles if np.isfinite(v) and (v or not ratio)]
    ends = [e for e in ends if np.isfinite(e)]
    low, high = min([null, *middles, *ends]), max([null, *middles, *ends])
    if not ratio:
        room = 0.03 * (high - low)
        return float(low - room), float(high + room)
    # Very long intervals would leave no room for the rest.
    low = max(low, min([null, *middles]) / 4)
    high = min(high, max([null, *middles]) * 4)
    return float(min(low, 0.5)), float(max(high, 2.0))


def effect_label(measure: str, reference: str, others: Sequence[str]) -> str:
    if measure == "difference":
        return f"Difference to {reference} (percentage points)"
    if len(others) == 1:
        return f"{MEASURES[measure]}, {others[0]} / {reference}"
    return f"{MEASURES[measure]} to {reference}"


def reference_group(terms: Terms, to: str) -> tuple[Group, list[Group]]:
    """The group of ``reference=``, and those that share no subject with it."""
    ref = terms.asked.people.group(to)
    others = [g for g in terms.groups if not (g.members & ref.members).any()]
    if not others:
        raise InputError(f"reference=: no group can be compared with {to!r}.")
    return ref, others
