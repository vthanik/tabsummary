"""``ts.survival``: how long until it happens."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import product
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from . import _print
from ._ask import Ask, Block, ask, event_of, named, one_table
from ._board import Board, Have, Row, columns_for
from ._compare import Source
from ._data import Floats, Mask
from ._errors import InputError, one_of
from ._groups import Group, many
from ._over_time import tell_apart
from ._result import Result
from ._steps import Look
from ._summary import Item, _all_of, _group_masks, _lazy, _one_row_each, share_of
from ._words import Pattern, Slot, ci, read_times
from .stat._answer import Answer

if TYPE_CHECKING:
    from ._subject_data import SubjectData
    from .stat.survival import Curve

ROWS = ("events (%)", "censored (%)", "median (ci)", "q1, q3", "event-free (ci)")
"""The rows if nothing is written."""
COUNTED = {"n", "N", "events", "censored", "percent"}
TIMED = {"median", "q1", "q3", "min", "max", "range", "follow-up", "mean time"}
AT = {"at risk", "event-free"}
DAYS = {"days": 1.0, "weeks": 7.0, "months": 30.4375, "years": 365.25}


def survival(
    data: IntoDataFrame,
    *,
    time: str | Mapping[str, str],
    event: Mapping[str, Any],
    empty: Literal["no"] | None = None,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    out_of: IntoDataFrame | SubjectData | None = None,
    where: Mapping[str, Any] | None = None,
    within: str | Sequence[str] | None = None,
    at: float | Sequence[float] | str | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    show_in: Literal["days", "weeks", "months", "years"] | None = None,
    method: Literal["log-log", "log", "plain"] = "log-log",
    levels: Mapping[str, Any] | None = None,
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str = False,
    labels: Mapping[str, str] | None = None,
    confidence: float = 0.95,
) -> Result:
    """Summarize the time to an event with the Kaplan-Meier method.

    The table shows the number of events and censored subjects, the median, the
    quartiles and, with ``at``, the percent without the event at given times. To choose
    the rows, use ``.stats()`` with ``events``, ``censored``, ``median``, ``q1``,
    ``q3``, ``range``, ``follow-up``, ``"mean time to 12 (ci)"``, ``event-free`` or
    ``at risk``.

    Args:
        data: Data frame with one row for each subject. If it contains several endpoints
            for a subject, such as survival and progression, select one with ``where``,
            or use ``within`` for one block each, and pass ``id``. A subject that would
            be counted twice then raises an error.
        time: Column with the time to the event, or to the last contact for subjects
            without the event. It must contain numbers from 0 upwards, not dates. For
            example ``time="days"``.
        event: Condition that defines the event: ``event={"died": 1}``. All other
            subjects are censored.
        empty: Meaning of an empty cell in the column of ``event``.
        by: Column that defines the groups, for example the treatment. Each of its
            values becomes a column of the table, with N in the heading.
        id: Column that identifies the subject. Required with ``out_of``, and for data
            with several rows for a subject.
        out_of: Data frame with all subjects, one row each. Use it if ``data`` does not
            contain every subject, or does not contain the groups. N and the groups are
            then taken from this data frame. Both data frames need the ``id`` column.
        where: Selects rows of ``data``. Default: all rows.
        within: Column that splits the table into blocks, one below the other. A list
            nests the blocks. For example ``within="PARAM"``.
        at: Times at which the table shows the percent without the event. In a study of
            survival, this is the percent alive. For example ``at=[180, 365]``.
        time_unit: Unit of the time in the data: ``time_unit="days"``. It appears in the
            labels, such as "At 180 days", and does not change a number. Any text works,
            but ``show_in`` needs ``"days"``, ``"weeks"``, ``"months"`` or ``"years"``.
        show_in: Unit to convert the times to. Requires ``time_unit``. One of
            ``"weeks"``, ``"months"`` or ``"years"``.
        method: Transformation used for the confidence intervals of the curve and the
            median. The estimates do not change. One of ``"log-log"``, ``"log"`` or
            ``"plain"``.
        levels: Order and names of the groups in ``by`` and of the blocks in ``within``.
        pool: Adds a column that combines groups:
            ``pool={"ECOG 0 or 1": ["ECOG 0", "ECOG 1"]}``. The key is the heading of
            the new column. Use the names of the groups as the table shows them. The
            original groups stay in the table.
        total: Adds a column with all subjects at the right, with its own curve and
            median.
            - ``True``: with the heading "Total".
            - A string: with your own heading, ``total="All patients"``.
            - ``False``: no such column.
        labels: Labels for your columns: ``labels={"days": "Survival (days)"}``. One
            dictionary can serve all tables, because names that a table does not use are
            ignored. A label in ``time`` takes precedence.
        confidence: Confidence level of the intervals, between 0 and 1:
            ``confidence=0.90`` gives 90% intervals. It applies to the median, the curve
            and the hazard ratio.

    Returns:
        A `Result`. ``.compare()`` adds hazard ratios, ``.p_values()`` the log-rank
        test, and ``.plot()`` draws the curves. ``.tables["curve"]`` contains the curve.

    Raises:
        InputError: A column does not exist, a time is negative or not a number, no row
            has the event value, or a subject would be counted twice.

    Examples:
        >>> import pandas as pd, tabular_summary as ts
        >>> people = pd.DataFrame({"months": [2, 4, 5, 9], "died": [1, 1, 0, 1]})
        >>> table = ts.survival(people, time="months", event={"died": 1})
        >>> table.cell("Median (95% CI)")
        '6.5 (2.0, 9.0)'
    """
    table, people = one_table(
        data, id=id, by=by, out_of=out_of, where=where, levels=levels, pool=pool,
        total=total, labels=labels,
    )  # fmt: skip
    question = ask(
        "survival", table, people, id=id, within=within, levels=levels,
        confidence=confidence, time=time, event=event, empty=empty, at=at,
        time_unit=time_unit, show_in=show_in, method=method,
    )  # fmt: skip
    return Result(make, question, look_of(Look()))


def look_of(look: Look) -> Look:
    """The rows of this question, and how many steps were there before it."""
    return Look(look.steps, {"numbers": ROWS, "inherited": len(look.steps)})


# ---- what was asked


@dataclass(frozen=True)
class Times:
    """The two columns, read and checked."""

    column: str
    label: str
    time: Floats
    """In the unit that prints, ``nan`` where there is none."""
    happened: Mask
    known: Mask
    """Rows with a time, and with an answer to: did it happen?"""
    at: tuple[float, ...]
    unit: str
    places: _print.Places
    """Decimals of the times, as the data have them."""


def times_of(ask: Ask) -> Times:
    """What the question means. Read once."""
    out: Times = ask.once("times", lambda: _read(ask))
    return out


def _read(ask: Ask) -> Times:
    from .stat.survival import CONF_TYPES

    data, said = ask.data, ask.options
    if said["time"] is None:
        raise InputError('time=: name the column with the time: time="months".')
    one_of(said["method"], CONF_TYPES, "method")
    found = named(said["time"], data, "time=")
    if len(found) != 1:
        raise InputError("time=: name one column.")
    column, label = next(iter(found.items()))
    time = data.times(column)
    unit, factor = _units(said["time_unit"], said["show_in"])
    happened, known, _ = event_of(data, said["event"], said["empty"])
    known &= ~np.isnan(time)
    time = np.where(known, time / factor, np.nan)
    if unit and unit.casefold() not in label.casefold():
        label = f"{label}, {unit}"
    last = float(np.nanmax(time)) if known.any() else 0.0
    own = _print.places(time[known])
    moments = _moments(said["at"], last)
    if factor != 1 and known.any() and moments and min(moments) > last:
        raise InputError(
            f"at=: the last time is {last:.3g} {unit}, before {min(moments):g}. "
            f"at= counts in {unit}, because show_in={unit!r}."
        )
    return Times(
        column, label, time, happened & known, known, moments,
        unit, _print.Places(own.same, own.same),
    )  # fmt: skip


def _units(have: str | None, want: str | None) -> tuple[str, float]:
    if want is None:
        return have or "", 1.0
    if have is None:
        raise InputError('show_in= needs the unit of the data: time_unit="days".')
    one_of(have, DAYS, "time_unit")
    one_of(want, DAYS, "show_in")
    return want, DAYS[want] / DAYS[have]


def _moments(at: Any, last: float) -> tuple[float, ...]:
    out = () if at is None else read_times(at, last)
    if any(not t >= 0 for t in out):
        raise InputError("at=: a time is negative. Times start at 0.")
    return tuple(dict.fromkeys(out))


# ---- the curves


@dataclass(frozen=True)
class GroupCurve:
    """One line of a figure, and all that belongs to it."""

    within: str
    group: Group
    curve: Curve
    """``.time``, ``.survival``, ``.conf_low``, ``.conf_high``, ``.steps()``,
    ``.at_risk_at([0, 6, 12])``."""


def curves(ask: Ask) -> list[GroupCurve]:
    """All curves of a question, block by block, in the order of the columns."""
    return [
        GroupCurve(block.text, g, curve_of(ask, block, g))
        for block in ask.blocks()
        for g in ask.groups
    ]


def _pair(ask: Ask, block: Block, g: Group) -> tuple[Floats, Floats]:
    """Times and events of one group."""
    t = times_of(ask)
    rows = _group_masks(ask, block)[g.key] & t.known
    return t.time[rows], t.happened[rows].astype(np.float64)


def curve_of(ask: Ask, block: Block, g: Group) -> Curve:
    from .stat.survival import kaplan_meier

    out: Curve = ask.once(
        ("curve", block.text, g.key),
        lambda: kaplan_meier(
            *_pair(ask, block, g),
            conf_type=ask.options["method"],
            confidence=ask.confidence,
        ),
    )
    return out


# ---- the table


def make(ask: Ask, look: Look) -> Board:
    """Fill the board."""
    board = ask.board(look)
    times = times_of(ask)
    board.columns = columns_for(ask.groups, {g.key: g.count for g in ask.groups})
    item = Item(times.column, times.label, "numbers")
    for block in ask.blocks():
        if block.labels:
            board.block_heading(block.labels, block.text)
        _one_row_each(ask, block, item, times.known)
        _block(ask, board, look, block, times)
    _notes(ask, board, times)
    _tables(ask, board, times)
    return board


def _patterns(ask: Ask, look: Look, block: Block, times: Times) -> list[Pattern]:
    """The rows. A general step from before this question counts only if it fits."""
    before = int(look.defaults.get("inherited", 0))
    own = look.steps[before:]
    if any(s.kind == "categories" for s in own):
        raise InputError(
            ".stats(categories=): a time to an event has none. Write the rows, for "
            'example .stats(["events (%)", "median (ci)"]).'
        )
    context = ask.behind(block)
    patterns: list[Pattern] = []
    wrong = ""
    for skip in (0, before):
        only = Look(look.steps[skip:], look.defaults)
        found = only.patterns("numbers", times.column, context)
        patterns = [_owners(p) for p in found or ()]
        wrong = next((w for w in map(_unfit, patterns) if w), "")
        if not wrong:
            look.used.update((i + skip, path) for i, path in only.used)
            break
    if wrong:
        raise InputError(
            f".stats(): {wrong!r} does not fit a time to an event, because some "
            "subjects are still without it. Use events, censored, median, q1, q3, "
            "range, follow-up, 'mean time to 12', event-free or at risk."
        )
    patterns = [_until(p) for p in patterns]
    for p in patterns:
        if len({_kind_of(s.base) for s in p.slots}) > 1:
            raise InputError(
                f".stats({p.text!r}): write {p.slots[0].base} and {p.slots[-1].base} "
                "in two rows."
            )
    if times.at:
        return patterns
    if any(_kind(p) == "at" for p in patterns) and any(
        s.kind in ("numbers", "stats by column") for s in own
    ):
        raise InputError(
            ".stats(): event-free and at risk need times. Write at=[6, 12] in the "
            "question."
        )
    return [p for p in patterns if _kind(p) != "at"]


def _owners(pattern: Pattern) -> Pattern:
    """``"q1 (ci)"``: here a quartile has an interval of its own."""
    parts: list[str | Slot] = []
    owner = "median"
    for part in pattern.parts:
        if isinstance(part, Slot):
            if part.base != part.name:
                part = Slot(owner + part.name[len(part.base) :], part.precision)
            elif part.name in TIMED | AT | {"percent"}:
                owner = part.name
        parts.append(part)
    return replace(pattern, parts=tuple(parts))


_END = re.compile(r"mean[ _]time\s+to\s+(\d+(?:\.\d+)?)", re.IGNORECASE)


def _end(pattern: Pattern) -> float | None:
    """The 12 of ``"mean time to 12 (ci)"``."""
    found = _END.search(pattern.text)
    return float(found[1]) if found else None


def _until(pattern: Pattern) -> Pattern:
    """``"mean time to 12 (ci)"``: the 12 belongs to the name, not to the cell."""
    if "mean time" not in pattern.names:
        return pattern
    if _end(pattern) is None:
        raise InputError(
            ".stats(): a mean time needs its end, because not everybody had the "
            "event. Write for example 'mean time to 12 (ci)'."
        )
    parts = [
        re.sub(r"^\s+to\s+\d+(\.\d+)?", "", p) if isinstance(p, str) else p
        for p in pattern.parts
    ]
    return replace(pattern, parts=tuple(p for p in parts if p != ""))


def _unfit(pattern: Pattern) -> str:
    """The first word that makes no sense here, or ``""``."""
    if pattern.call is not None:
        return pattern.text
    words = [s.base for s in pattern.slots]
    if "percent" in words and not {"events", "censored"} & {*words}:
        return "%"
    return next((w for w in words if not _kind_of(w)), "")


def _kind_of(word: str) -> str:
    kinds = {"count": COUNTED, "time": TIMED, "at": AT}
    return next((k for k, words in kinds.items() if word in words), "")


def _kind(pattern: Pattern) -> str:
    return _kind_of(pattern.slots[0].base)


def _label(ask: Ask, pattern: Pattern, times: Times) -> str:
    """The name of the row: ``Events, n (%)``, ``Mean time to 12 months (95% CI)``."""
    if pattern.own_label is not None:
        return pattern.own_label
    if _kind(pattern) == "count" and "percent" in pattern.names:
        what = "Events" if "events" in pattern.names else "Censored"
        both = {"events": Slot("n"), "censored": Slot("n")}
        parts = [
            both.get(p.name, p) if isinstance(p, Slot) else p for p in pattern.parts
        ]
        return f"{what}, {replace(pattern, parts=tuple(parts)).label(ask.confidence)}"
    text = pattern.label(ask.confidence).replace("free %", "free, %")
    if (end := _end(pattern)) is not None:
        unit = f" {times.unit}" if times.unit else ""
        text = text.replace("Mean time", f"Mean time to {end:g}{unit}")
    return text


def _block(ask: Ask, board: Board, look: Look, block: Block, times: Times) -> None:
    masks = _group_masks(ask, block)
    name = f"{block.text}|{times.column}"
    deep, before = len(block.labels), ""
    start = len(board.rows)
    home: Row | None = None
    for p in _patterns(ask, look, block, times):
        kind, label = _kind(p), _label(ask, p, times)
        line = "" if kind == "count" else f"{name}|{p.text}"
        if kind == "at":
            _at_rows(ask, board, block, p, times, Row(label, {}, deep, "heading", name))
            before = kind
            continue
        if kind == "time" and before != "time":
            board.rows.append(Row(times.label, {}, deep, "heading", name))
            home = home or board.rows[-1]
        before = kind
        cell = _count_cell if kind == "count" else _time_cell
        cells = {g.key: cell(ask, board, block, g, p, times) for g in ask.groups}
        behind: dict[str, Callable[[], Mask]] = {}
        if {"events", "censored"} & {*p.names}:
            want = times.happened if "events" in p.names else ~times.happened
            behind = {
                g.key: _lazy(masks[g.key] & times.known & want) for g in ask.groups
            }
        row = Row(label, cells, deep + (kind == "time"), "value", name, None, behind)
        row.line = line
        board.rows.append(row)
    if len(board.rows) == start:
        board.rows.append(Row(times.label, {}, deep, "heading", name))
    (home or board.rows[start]).source = Source(
        "survival",
        lambda g: _pair(ask, block, g),
        column=times.column,
        within=block.text,
        behind=ask.behind(block),
        places=replace(times.places, centre=times.places.data + 1),
        rows=lambda g: masks[g.key] & times.known,
        hit=times.happened,
        label=times.label,
        time=times.time,
    )


def _at_rows(
    ask: Ask, board: Board, block: Block, p: Pattern, times: Times, heading: Row
) -> None:
    board.rows.append(heading)
    unit = f" {times.unit}" if times.unit else ""
    for t in times.at:
        cells = {g.key: _at_cell(ask, board, block, g, p, t, times) for g in ask.groups}
        row = Row(f"At {t:g}{unit}", cells, heading.indent + 1, "value", heading.block)
        row.line = f"{heading.block}|{p.text}"
        board.rows.append(row)


def _count_cell(
    ask: Ask, board: Board, block: Block, g: Group, p: Pattern, times: Times
) -> str:
    _, d = _pair(ask, block, g)
    events = int(d.sum())
    gone = len(d) - events
    count = gone if "events" not in p.names and "censored" in p.names else events
    have = share_of(count, len(d), ask.confidence)
    whole = _all_of(ask, block, g, _group_masks(ask, block)[g.key])
    have.values |= {"n": len(d), "N": whole, "events": events, "censored": gone}
    return _write(ask, board, block, g, p, have, times)


def _write(
    ask: Ask, board: Board, block: Block, g: Group, p: Pattern, have: Have,
    times: Times, level: str | None = None,
) -> str:  # fmt: skip
    return board.write(
        p, have, ask.behind(block), table="survival", column=times.column,
        level=level, within=block.text, group=g.key,
    )  # fmt: skip


def _limits(answer: Answer) -> tuple[float | None, float | None]:
    return answer.conf_low, answer.conf_high


def _time_cell(
    ask: Ask, board: Board, block: Block, g: Group, p: Pattern, times: Times
) -> str:
    curve = curve_of(ask, block, g)
    t, d = _pair(ask, block, g)
    bases = {s.base for s in p.slots}
    values: dict[str, Any] = {}
    marks: dict[str, str] = {}
    for word, share in (("median", 0.5), ("q1", 0.25), ("q3", 0.75)):
        if word in bases:
            found = curve.quantile(share)
            values |= {word: found.estimate, f"{word} ci": _limits(found)}
    if "follow-up" in bases:
        from .stat.survival import follow_up

        found = follow_up(t, d, conf_type=curve.conf_type, confidence=ask.confidence)
        values |= {"follow-up": found.estimate, "follow-up ci": _limits(found)}
    if {"min", "max", "range"} & bases and len(t):
        low, high = float(t.min()), float(t.max())
        values |= {"min": low, "max": high, "range": (low, high)}
        # A plus: this one was still without the event.
        marks = {
            word: "+"
            for word, end in (("min", low), ("max", high), ("range", high))
            if not d[t == end].any()
        }
    end = _end(p)
    places = times.places
    if end is not None:
        found = curve.mean_until(end)
        values |= {"mean time": found.estimate, "mean time ci": _limits(found)}
    if end is not None or _needs_more(ask, places):
        places = replace(places, centre=places.data + 1)
    own = {"mean time": "area under the curve", "follow-up": "reverse Kaplan-Meier"}
    how = "Wald" if end is not None else curve.conf_type
    have = Have(
        values,
        places=places,
        methods={w: own.get(w, "Kaplan-Meier") for w in bases}
        | {f"{w} ci": f"{own.get(w, 'Kaplan-Meier')}, {how}" for w in bases},
        confidence=ask.confidence,
        marks=marks,
    )
    return _write(ask, board, block, g, p, have, times)


def _needs_more(ask: Ask, places: _print.Places) -> bool:
    """A median between two days, 33.5, needs one decimal more than the days.

    All blocks have the same decimals.
    """

    def look() -> bool:
        step = 10.0**-places.data
        for block, g in product(ask.blocks(), ask.groups):
            curve = curve_of(ask, block, g)
            for share in (0.25, 0.5, 0.75):
                a = curve.quantile(share)
                for v in (a.estimate, a.conf_low, a.conf_high):
                    if v is None or v != v or np.isclose(curve.time, v).any():
                        continue
                    if abs(v / step - round(v / step)) > 1e-6:
                        return True
        return False

    out: bool = ask.once("half", look)
    return out


def _at_cell(
    ask: Ask, board: Board, block: Block, g: Group, p: Pattern, t: float, times: Times
) -> str:
    curve = curve_of(ask, block, g)
    found = curve.at(t)[0]
    low, high = _limits(found)
    have = Have(
        {
            "at risk": int(curve.at_risk_at(t)[0]),
            "event-free": _percent(found.estimate),
            "event-free ci": (_percent(low), _percent(high)),
        },
        methods={
            "event-free": "Kaplan-Meier",
            "event-free ci": f"Kaplan-Meier, {curve.conf_type}",
        },
        confidence=ask.confidence,
    )
    return _write(ask, board, block, g, p, have, times, level=f"{t:g}")


def _percent(share: float | None) -> float | None:
    return None if share is None else 100 * share


# ---- what the reader must know, and the tables inside


def _repeated(ask: Ask, times: Times) -> str:
    """The note about rows that look like several for each subject, without ``id=``.

    A column that names the subject has many values. It is unique for each value of
    another column, and nearly every subject has nearly all of those.
    """
    data = ask.data
    known = {times.column, *ask.options["event"], *ask.people.by, *ask.within}
    if ask.people.id is not None:
        return ""
    for block in ask.blocks():
        rows = np.flatnonzero(block.mask & np.any(ask.rows.groups, axis=0))
        for name in (n for n in data.names if n not in known):
            codes, values = data.codes(name)
            own = codes[rows]
            kinds = len(np.unique(own))
            number = data.is_number(name)
            if kinds < (20 if number else 10) or len(rows) < 1.5 * kinds:
                continue
            whole = not number or all(float(v).is_integer() for v in values)
            if own.min() < 0 or not whole:
                continue
            found = tell_apart(ask, rows, own, {name, *known})
            if found is None:
                continue
            each = len(np.unique(data.codes(found[0])[0][rows]))
            if len(rows) >= 0.75 * kinds * each:
                return (
                    f"Each row counts as one subject, but {name} repeats, once for "
                    f"each {found[0]}. Write id={name!r}, or choose one with "
                    f"where={{{found[0]!r}: {found[1][0]!r}}}."
                )
    return ""


def _notes(ask: Ask, board: Board, times: Times) -> None:
    if said := ask.once("repeated", lambda: _repeated(ask, times)):
        board.note(said)
    made = {str(r["statistic"]) for r in board.numbers}
    cells = [c for r in board.rows for c in r.cells.values()]
    if made & {"median", "q1", "q3", "event-free"}:
        limits = any(m.endswith((" ci low", " ci high")) for m in made)
        level = ci(ask.confidence)
        how = f", {level} by the {ask.options['method']} method" if limits else ""
        board.note(f"Kaplan-Meier estimates{how}.")
    if "mean time" in made:
        board.note("Mean time: area under the Kaplan-Meier curve, Wald interval.")
    if "follow-up" in made:
        board.note(
            "Follow-up: Kaplan-Meier with events and censoring exchanged (reverse)."
        )
    if made & {"min", "max", "range"} and any("+" in c for c in cells):
        board.note("+: still without the event at that time.")
    board.note_no_value(cells)
    inside = np.zeros(ask.data.count, bool)
    for block in ask.blocks():
        for rows in _group_masks(ask, block).values():
            inside |= rows
    gone = int((inside & ~times.known).sum())
    if gone:
        verb = "is" if gone == 1 else "are"
        what = f"{many(gone, 'row')} without a time or an event status"
        board.note(f"{what} {verb} left out.")
    if not ask.same_table and not ask.within:
        block = ask.blocks()[0]
        lost = [
            f"{g.count - n} in {g.key}"
            for g in ask.groups
            if g.count > (n := len(_pair(ask, block, g)[0]))
        ]
        if lost:
            board.note(
                f"100% is everybody with a time. Without one: {', '.join(lost)}."
            )
    if (unit := ask.options["show_in"]) in ("months", "years"):
        board.note(f"A {unit[:-1]} is {DAYS[unit]:g} days.")


def _tables(ask: Ask, board: Board, times: Times) -> None:
    curve: list[dict[str, Any]] = []
    middle: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    free: list[dict[str, Any]] = []
    for one in curves(ask):
        k = one.curve
        head: dict[str, Any] = {"within": one.within, "group": one.group.key}
        curve += [
            head
            | {
                "time": float(k.time[i]),
                "at_risk": int(k.at_risk[i]),
                "events": int(k.events[i]),
                "censored": int(k.censored[i]),
                "estimate": float(k.survival[i]),
                "std_error": float(k.std_error[i]),
                "conf_low": float(k.conf_low[i]),
                "conf_high": float(k.conf_high[i]),
            }
            for i in range(len(k.time))
        ]
        gone = k.n - k.total_events
        percent = 100 * gone / k.n if k.n else np.nan
        events.append(
            head
            | {"subjects": k.n, "events": k.total_events, "censored": gone}
            | {"percent_censored": percent}
        )
        for share, name in ((0.25, "q1"), (0.5, "median"), (0.75, "q3")):
            middle.append(head | {"measure": name} | _columns(k.quantile(share)))
        for t in times.at:
            risk = {"time": t, "at_risk": int(k.at_risk_at(t)[0])}
            free.append(head | risk | _columns(k.at(t)[0]))
    board.tables |= {
        "curve": {
            "what": "The Kaplan-Meier curve: the share without the event over time",
            "rows": curve, "sas": "ProductLimitEstimates", "r": "tidy()",
        },
        "medians": {
            "what": "Median and quartiles of the time", "rows": middle,
            "sas": "Quartiles", "r": "quantile()",
        },
        "events": {
            "what": "How many had the event", "rows": events,
            "sas": "CensoredSummary", "r": "glance()",
        },
    }  # fmt: skip
    if times.at:
        board.tables["event-free"] = {
            "what": "The share without the event at the times of at=", "rows": free,
        }  # fmt: skip
    else:
        board.not_made["event-free"] = ("", "at=[...]")


def _columns(answer: Answer) -> dict[str, Any]:
    """The names that all tables share."""
    names = ("estimate", "std_error", "conf_low", "conf_high", "conf_method")
    return {name: getattr(answer, name) for name in names}
