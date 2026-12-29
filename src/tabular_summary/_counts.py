"""``ts.counts``: how many had an event, a medicine, a reason."""

from __future__ import annotations

import warnings
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import partial
from typing import TYPE_CHECKING, Any, Literal

import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from ._ask import (
    Ask,
    Block,
    ask,
    block_levels,
    check_flags,
    columns_of,
    missing_line,
    named,
    note_empty,
    one_table,
)  # fmt: skip
from ._board import Board, Row, RowsBehind, columns_for
from ._compare import Source
from ._data import Codes, Mask, text_of
from ._errors import InputError, nearest, one_of
from ._groups import Group, Level, levels_of, many, natural, not_shown
from ._order import (
    check_sort,
    frequent,
    least_of,
    note_least,
    others_of,
    single_groups,
    weight,
    words_of,
)
from ._rates import RATES, WORDS, Exposure, exposure, rate_words, years_of
from ._result import Result
from ._steps import Look
from ._summary import add_up, no_same_whole, only_counts, share_of
from ._words import CUMULATIVE, Pattern, read_all

if TYPE_CHECKING:
    from ._subject_data import SubjectData

BASES = ("group", "any event", "row")
TOP = {
    "any": "one or more",
    "events": "number of events",
    "none": "nobody",
    "n": "the number of subjects, without a percent",
}
ONE_NUMBER = ("events", "n", "distinct")
"""Lines at the top with a number only: no percent, no levels below, no comparison."""


def counts(
    data: IntoDataFrame,
    columns: str | Sequence[str] | Mapping[str, str] | None = None,
    *,
    by: str | Sequence[str] | None = None,
    id: str | None = None,
    out_of: IntoDataFrame | SubjectData | None = None,
    flags: Mapping[str, Mapping[str, Any]] | None = None,
    where: Mapping[str, Any] | None = None,
    within: str | Sequence[str] | None = None,
    highest: str | None = None,
    lowest: str | None = None,
    top_rows: Mapping[str, Any] | None = None,
    sort: str | Sequence[str] | Mapping[str, str | Sequence[str]] | None = None,
    at_least: int | str | None = None,
    others: str | None = None,
    keep: Callable[[Any], Any] | None = None,
    percent_of: str | Sequence[str] = "group",
    at_risk: Mapping[str, Mapping[str, Any]] | None = None,
    time_at_risk: str | None = None,
    until: str | None = None,
    time_unit: Literal["days", "weeks", "months", "years"] | None = None,
    per: float = 100,
    levels: Mapping[str, Any] | None = None,
    pool: Mapping[str, Sequence[str]] | None = None,
    total: bool | str = False,
    missing: bool | str = "Missing",
    across: Literal["stats", "levels"] | None = None,
    labels: Mapping[str, str] | None = None,
    confidence: float = 0.95,
) -> Result:
    """Count subjects with an event, such as an adverse event or a medication.

    Use it for data with several rows for each subject. A subject with the same event
    three times is counted once in its row, and the percentages refer to all subjects of
    the group.

    Args:
        data: Data frame with one row for each event, such as an adverse event, a
            medication or a laboratory result. A subject can have many rows.
        columns: Columns that define the rows of the table, from the broadest to the
            most detailed. You can leave it out if you use ``flags``.
            - ``{"AEDECOD": "Adverse event"}``: one row for each term. The value is the
              heading.
            - ``{"AEBODSYS": "Class", "AEDECOD": "Adverse event"}``: the terms are
              nested in their class.
            - ``["AEBODSYS", "AEDECOD"]``: a list. The heading is the label of the
              column, or its name.
        by: Column that defines the groups, for example the treatment. It is a column of
            the subjects in ``out_of``, not of the events. A list of two columns gives
            two levels of headings. Default: one column with all subjects.
        id: Column that identifies the subject, in both data frames: ``id="USUBJID"``.
        out_of: Data frame with all subjects, also those without an event. N, the groups
            and the percentages are based on it.
        flags: Rows that count the subjects with an event that meets a condition:
            ``flags={"Serious": {"AESER": "Y"}}``. The key is the label of the row. An
            empty condition, ``{"Any": {}}``, counts any event. If you name several
            columns, the same event must meet all conditions.
        where: Selects events: ``where={"TRTEMFL": "Y"}``. N and the denominator do not
            change. Default: all events.
        within: Column that splits the table into blocks, one below the other. For a
            column of the subjects, the denominator is the subjects of the block. For a
            column of the events, it is all subjects of the group.
        highest: Counts each subject once, at the highest value of this column, for
            example the worst severity: ``highest="AESEV"``. For text, set the order in
            ``levels``, from the lowest to the highest.
        lowest: Same as ``highest``, but at the lowest value. You can use only one of
            the two.
        top_rows: Rows above the list. The key is the label, for example ``{"Any adverse
            event": "any", "Number of events": "events"}``. The value is one of:
            - ``"any"``: subjects with at least one event.
            - ``"events"``: number of events.
            - ``"none"``: subjects without an event.
            - ``"n"``: number of subjects without a percent.
            - ``{"SITEID": "distinct"}``: number of distinct values of a column.
        sort: Order of the rows. Default: most subjects first, over all groups.
            - ``"High Dose"``, the name of a group: most subjects in this group first.
            - ``"events"``: most events first.
            - ``"alphabet"``: alphabetical.
            - The name of a numeric column: the smallest value first.
            - ``["High Dose", "events"]``: a list. The second rule breaks ties of the
              first.
            - ``{"AEBODSYS": "alphabet"}``: a dictionary with a rule for each column.
        at_least: Shows only rows that reach this frequency in at least one group: a
            percent, ``at_least="5%"``, or a number of subjects, ``at_least=10``. A note
            states the limit.
        others: Label of a row that combines the rows excluded by ``at_least`` or
            ``keep``: ``others="Other"``. A subject with two of them is counted once.
        keep: Function that decides which rows are shown: ``keep=lambda row:
            row.n["Placebo"] > 0``. A row has ``label``, and ``n``, ``percent`` and
            ``events`` for each group.
        percent_of: Denominator of the percentages.
            - ``"group"``: all subjects of the group, also those without an event.
            - ``"any event"``: the subjects of the group with at least one event.
            - ``"row"``: all subjects of the row, so that the groups of a row add up to
              100%.
            - The name of a column, ``"PARAM"``: the subjects of the group with the same
              value in this column.
            - Several columns, ``["PARAM", "AVISIT"]``: the subjects of the group with a
              row for the same laboratory test at the same visit.
        at_risk: Restricts the denominator of single rows to the subjects who can have
            the event: ``at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}}``. A
            note names the restriction.
        time_at_risk: Column of the subjects with the time under observation, the
            denominator of a rate: ``time_at_risk="TRTDURD"``. Also set ``time_unit``,
            and ask for a rate, for example with ``.stats("event rate (ci)")``.
        until: Column of the events with the day of the event, counted from the start of
            the observation. With it, ``.stats("rate (ci)")`` gives subjects with an
            event, divided by the time to the first event.
        time_unit: Unit of ``time_at_risk`` and ``until``: ``"days"``, ``"weeks"``,
            ``"months"`` or ``"years"``.
        per: Number of years that a rate refers to: ``per=100`` gives events per 100
            years.
        levels: Order and names of the values of a column, for the rows, the groups and
            the blocks. A value that you do not list is excluded, and a note counts it.
            - ``{"AESEV": ["MILD", "MODERATE", "SEVERE"]}``: a list sets the order.
            - ``{"AESEV": {"Mild": "MILD", "Severe": "SEVERE"}}``: a dictionary also
              renames. The new name comes first, then the value in the data.
            - ``{"AEDECOD": {"Itching": ["Pruritus", "Pruritus generalised"]}}``: a list
              on the right combines values.
        pool: Adds a column that combines groups: ``pool={"Any dose": ["Low Dose", "High
            Dose"]}``. The original groups stay in the table. To replace them, use
            ``levels``.
        total: Adds a column with all subjects at the right. ``True`` labels it "Total";
            a string is your own heading.
        missing: Label of the row that counts events with an empty cell in ``columns``.
            The row appears only if there are empty cells. ``False``: no such row; a
            note then counts them.
        across: Places statistics or categories in columns of their own below each
            group. Default: everything is in rows.
            - ``"stats"``: one column for each statistic, such as subjects and events.
            - ``"levels"``: one column for each value of the last of the ``columns``,
              such as the severities.
        labels: Labels for your columns: ``labels={"AEDECOD": "Adverse event"}``. Not
            needed if the data frame has its labels in ``data.attrs["labels"]``.
        confidence: Confidence level of the intervals, between 0 and 1:
            ``confidence=0.90`` gives 90% intervals. It has an effect only if the table
            shows an interval, for example with ``.stats("n (%) (ci)")``.

    Returns:
        A `Result`, the table. ``.stats()`` and ``.precision()`` change its cells, and
        ``.compare()`` and ``.p_values()`` compare the groups.

    Raises:
        InputError: A column, a group or a value does not exist, the number of all
            subjects is not known because ``out_of`` is missing, or two parameters do
            not fit together.

    Examples:
        >>> import pandas as pd, tabular_summary as ts
        >>> people = pd.DataFrame({"id": [1, 2, 3, 4], "arm": ["A", "A", "B", "B"]})
        >>> effects = pd.DataFrame(
        ...     {"id": [1, 1, 3], "effect": ["Headache", "Headache", "Nausea"]}
        ... )
        >>> table = ts.counts(effects, "effect", id="id", by="arm", out_of=people)
        >>> table.cell("Headache", "A")
        '1 (50.0)'
    """
    table, people = one_table(
        data, id=id, by=by, out_of=out_of, where=where, levels=levels, pool=pool,
        total=total, labels=labels,
    )  # fmt: skip
    if out_of is None and id is not None and people.twice:
        raise InputError(
            "out_of=: give the table with all subjects. The data have several rows for "
            "a subject, and nobody without an event is in them, so 100% is not known."
        )
    question = ask(
        "counts", table, people, id=id, within=within, levels=levels,
        confidence=confidence, columns=columns, flags=flags, highest=highest,
        lowest=lowest, top_rows=top_rows, sort=sort, at_least=at_least, others=others,
        percent_of=percent_of, at_risk=at_risk, missing=missing, across=across,
        keep=keep, time_at_risk=time_at_risk, until=until, time_unit=time_unit, per=per,
    )  # fmt: skip
    return Result(make, question, Look())


# ---- the lines


@dataclass
class Line:
    """One row before it is written: which rows of the data it counts."""

    label: str
    column: str | None
    level: str | None
    depth: int
    kind: str
    rows: Mask
    """Rows of the data, of all groups."""
    n: dict[str, int]
    events: dict[str, int]
    keys: tuple[str, ...] = ()
    """The levels above and its own, the outermost first."""
    inside: Mask | None = None
    """The rows of the line above."""
    risk: Mapping[str, Any] | None = None
    """Rows or subjects that can have it."""
    top: bool = False
    others: bool = False
    """Is it the line of ``others=``?"""
    above: Mask | None = None
    """For cumulative numbers: its rows and those of the lines above it. Only where a
    subject is in one line."""


class Counter:
    """Counts of one block, for all groups at once."""

    def __init__(self, ask: Ask, block: Block) -> None:
        self.ask, self.block = ask, block
        pairs = zip(ask.groups, ask.rows.groups, strict=True)
        self.groups = {g.key: rows & block.mask for g, rows in pairs}
        self.subject = ask.rows.subject
        self.size = ask.people.count
        self.people = {g.key: g.members for g in block.people.groups}
        self.single = single_groups(ask)

    def of(self, rows: Mask) -> tuple[dict[str, int], dict[str, int]]:
        """Subjects and events."""
        n, events = {}, {}
        for key, mask in self.groups.items():
            found = self.subject[mask & rows]
            n[key], events[key] = len(np.unique(found)), len(found)
        return n, events

    def by_code(self, codes: Codes, size: int) -> tuple[dict[str, Any], dict[str, Any]]:
        """The same for each code at once: fast for many terms."""
        n, events = {}, {}
        for key, mask in self.groups.items():
            rows = mask & (codes >= 0)
            code, who = codes[rows], self.subject[rows]
            pairs = np.unique(code.astype(np.int64) * self.size + who)
            n[key] = np.bincount(pairs // max(self.size, 1), minlength=size)
            events[key] = np.bincount(code, minlength=size)
        return n, events


def make(ask: Ask, look: Look) -> Board:
    board = ask.board(look)
    options = ask.options
    columns = columns_of(ask, options["columns"])
    flags = check_flags(options["flags"])
    if not columns and not flags:
        raise InputError("Name at least one column, or a line with flags=.")
    if options["across"] is not None:
        one_of(options["across"], ("stats", "levels"), "across")
    extreme = _extreme(ask, columns)
    if extreme is not None and not extreme.shown and not flags:
        word = "highest" if options["highest"] is not None else "lowest"
        names = [*columns, extreme.column]
        raise InputError(
            f"{word}=: {extreme.column} is not one of the columns of the table, so "
            f"{word}= changes nothing. Make it the last one: {names}."
        )
    path = [c for c in columns if extreme is None or c != extreme.column]
    _check_words(ask, path, flags)
    counts = {g.key: g.count for g in ask.groups}
    time: Exposure | None = ask.once("time", partial(exposure, ask))
    last = path[-1] if path else None
    patterns = look.patterns("categories", last, _all(ask), True) or ()
    inner = None
    if options["across"] == "stats":
        inner = [(p.label(ask.confidence), p.label(ask.confidence)) for p in patterns]
    elif options["across"] == "levels":
        inner = [(x.label, x.label) for x in _levels_beside(ask, path, extreme)]
    board.columns = columns_for(ask.groups, counts, inner)
    rows = [*columns][:-1] if options["across"] == "levels" else [*columns]
    board.stub = "\n".join("  " * i + columns[c] for i, c in enumerate(rows))
    board.heads = [columns[c] for c in rows]
    joined = False
    for block in ask.blocks():
        counter = ask.once(("counter", block.text), partial(Counter, ask, block))
        lines = ask.once(
            ("lines", block.text),
            partial(_lines, ask, counter, path, flags, extreme),
        )
        shown = _sorted(ask, board, counter, lines, path)
        _look_above(ask, shown, path)
        joined |= any(line.others for line in shown)
        if block.labels and (shown or not lines):
            board.block_heading(block.labels, block.text)
        for line in shown:
            _write(ask, board, look, counter, line, extreme, time)
    _notes(ask, board, columns, patterns, extreme, joined)
    if time is not None:
        _note_rates(ask, board, time, patterns)
    if not any(r.cells for r in board.rows):
        board.rows.append(Row("No subjects with an event", {}, 0, "empty"))
    return board


def _all(ask: Ask) -> RowsBehind:
    return RowsBehind(ask.data, np.ones(ask.data.count, bool))


def _check_words(ask: Ask, path: list[str], flags: Mapping[str, Any]) -> None:
    options = ask.options
    missing_line(ask)
    if not isinstance(options["top_rows"] or {}, Mapping):
        raise InputError('top_rows=: write {"Any event": "any", "Events": "events"}.')
    for what in (options["top_rows"] or {}).values():
        if isinstance(what, Mapping):
            what = _check_distinct(ask, what)
        elif what == "distinct":
            raise InputError(
                "top_rows=: say which column has the distinct values: "
                '{"Countries": {"country": "distinct"}}.'
            )
        else:
            one_of(what, TOP, "top_rows")
        if options["across"] == "levels" and what != "any":
            raise InputError(
                f"top_rows=: {what!r} is one number for a group, and with "
                'across="levels" each group has a column for each level. Only "any" '
                'works there. Leave out the line, or across="levels".'
            )
    options["percent_of"] = _read_base(options["percent_of"])
    if options["percent_of"] not in BASES:
        for name in _base_columns(options["percent_of"]):
            _check_base(ask, path, name)
    ask.once("risk", partial(_risks, ask, path, flags))


def _check_distinct(ask: Ask, what: Mapping[str, Any]) -> str:
    """``{"SITEID": "distinct"}``: a column of the data or of the subjects."""
    if len(what) != 1:
        raise InputError(
            "top_rows=: a line counts the distinct values of one column: "
            '{"Countries": {"country": "distinct"}}.'
        )
    ((name, word),) = what.items()
    if name not in ask.people.table.names:
        ask.data.need(name, "top_rows=")
    if word != "distinct":
        raise InputError(f"top_rows=: behind a column stands 'distinct', not {word!r}.")
    return "distinct"


def _distinct(ask: Ask, counter: Counter, label: str, name: str, inside: Mask) -> Line:
    """Count the different values of a column.

    In the counted rows of the data, or in the table of the subjects if only that one
    has the column.
    """
    if name in ask.data.names:
        codes = ask.data.codes(name)[0]
        rows = inside & (codes >= 0)
        found = {k: codes[mask & rows] for k, mask in counter.groups.items()}
    else:
        people = ask.people
        codes, rows = people.table.codes(name)[0], inside
        found = {
            k: codes[mask[people.subject] & (codes >= 0)]
            for k, mask in counter.people.items()
        }
    values = {k: len(np.unique(own)) for k, own in found.items()}
    n = counter.of(rows)[0]
    return Line(label, name, None, 0, "distinct", rows, n, values, top=True)


def _read_base(base: Any) -> Any:
    """One column in a list is that column. Several are kept together."""
    if not isinstance(base, list | tuple):
        return base
    if not base:
        raise InputError("percent_of=: name at least one column.")
    if len(base) == 1:
        return base[0]
    for name in base:
        if name in BASES:
            raise InputError(
                f"percent_of=: {name!r} stands alone. A list holds only columns: "
                'percent_of=["test", "visit"].'
            )
    return tuple(dict.fromkeys(base))


def _base_columns(base: Any) -> tuple[str, ...]:
    return base if isinstance(base, tuple) else (base,)


def _joined_base(ask: Ask, names: tuple[str, ...]) -> Codes:
    """One number for each combination of these columns, -1 if one is empty."""
    each = []
    for name in names:
        mine = _base_of_rows(ask, name)
        each.append(ask.data.codes(name)[0] if mine is None else mine)
    table = np.stack(each, axis=1)
    out: Codes = np.unique(table, axis=0, return_inverse=True)[1].reshape(-1)
    return np.where((table < 0).any(axis=1), -1, out)


def _check_base(ask: Ask, path: list[str], base: Any) -> None:
    """100% is everybody with the same test: then a line needs one test, not two."""
    known = [*BASES, *ask.data.names, *ask.people.table.names]
    if base not in known:
        raise InputError(
            f"percent_of=: {base!r} is not known. Write 'group', 'any event', "
            "'row', or a column of the data. " + nearest(base, known)
        )
    if base in path or base in ask.within:
        return
    mine = _base_of_rows(ask, base)
    if mine is None:
        mine = ask.data.codes(base)[0]
    lines, names = ask.data.codes(path[-1]) if path else (np.zeros_like(mine), [""])
    ok = (ask.rows.subject >= 0) & (lines >= 0)
    pairs = np.unique(np.stack([lines[ok], mine[ok]]), axis=1)[0]
    twice = pairs[1:][pairs[1:] == pairs[:-1]]
    if len(twice):
        what = f"{text_of(names[twice[0]])!r} has" if path else "The lines have"
        raise InputError(
            f"percent_of=: {what} more than one {base}, so 100% is not clear. Write "
            f"within={base!r}, or make {base} the first of the columns."
        )


def _base_of_rows(ask: Ask, base: str) -> Codes | None:
    """What the subject of each row has in this column of the subjects."""
    people = ask.people
    if base not in people.table.names:
        return None
    of_subject = np.full(people.count + 1, -1)
    of_subject[people.subject] = people.table.codes(base)[0]
    out: Codes = of_subject[ask.rows.subject]
    return out


# ---- the highest level


@dataclass(frozen=True)
class Extreme:
    """``highest=`` or ``lowest=``."""

    column: str
    levels: list[Level]
    rank: Codes
    """For each row; -1 without a value. The larger one counts."""
    shown: bool
    """Is it one of the columns of the table?"""


def _extreme(ask: Ask, columns: Mapping[str, str]) -> Extreme | None:
    high, low = ask.options["highest"], ask.options["lowest"]
    if high is None and low is None:
        return None
    if high is not None and low is not None:
        raise InputError("Write highest= or lowest=, not both.")
    word, name = ("highest=", high) if high is not None else ("lowest=", low)
    ask.data.need(name, word)
    shown = name in columns
    if shown and [*columns][-1] != name:
        raise InputError(f"{word}: {name} must be the last of the columns.")
    codes, values = ask.data.codes(name)
    order = _ranked(ask, name, word, values, shown)
    position = {v: i for i, v in enumerate(order)}
    ranks = np.array([position.get(v, -1) for v in values] + [-1])
    if low is not None:
        ranks = np.where(ranks >= 0, len(order) - ranks, -1)
    levels = _path_levels(ask, name) if shown else []
    return Extreme(name, levels, ranks[codes], shown)


def _ranked(
    ask: Ask, name: str, word: str, values: list[Any], shown: bool
) -> list[Any]:
    """The values from the lowest to the highest."""
    both = False  # below and above 0: is -3 or 2 the worst grade?
    if all(isinstance(v, int | float) for v in values):
        both = shown and any(v < 0 for v in values) and any(v > 0 for v in values)
        if both and name not in ask.levels:
            raise InputError(
                f"{word}: {name} has values below and above 0, so it is not clear "
                "which one is the highest. Write the order from the lowest to the "
                f'highest: levels={{{name!r}: {{"Up to 30": "<=30", "Above 30": '
                '">30"}}.'
            )
        if not both:
            return sorted(values)
    data = ask.data
    if name in ask.levels:
        said = ask.levels[name]
        rules = [*(said.values() if isinstance(said, Mapping) else said)]
        hits = [one.hits[:-1] for one in levels_of(data, name, ask.levels)]
        out = [values[i] for i in _by_class(hits)]
        # A class that holds another one, such as "Any", says nothing about the order
        narrow = [
            str(rule).strip()[:1]
            for rule, own in zip(rules, hits, strict=True)
            if not any(x.any() and (x <= own).all() and (x < own).any() for x in hits)
        ]
        if both and narrow and (narrow[0], narrow[-1]) == (">", "<"):
            raise InputError(
                f"{word}: levels= starts with the highest values of {name}. Write "
                "them from the lowest to the highest."
            )
        ranges = both and all(str(x).strip().startswith((">", "<")) for x in rules)
        if (ranges or not both) and all(_number(v) is not None for v in out):
            out.sort(key=lambda v: _number(v) or 0.0)
        return out
    ordered = (
        data.declared(name) is not None or data.partner(name, strict=True) is not None
    )
    numbers = all(_number(v) is not None for v in values)
    if not ordered and not numbers:
        listed = [repr(text_of(v)) for v in sorted(values, key=natural)]
        more = ", ..." if len(listed) > 12 else ""
        raise InputError(
            f"{word}: the order of {name} is not known, because it is text. It holds "
            f"{', '.join(listed[:12])}{more}. Write all of them in "
            f"levels={{{name!r}: [...]}}, the lowest first."
        )
    levels = levels_of(data, name)
    return [
        v for one in levels for v, hit in zip(values, one.hits, strict=False) if hit
    ]


def _by_class(hits: list[Mask]) -> list[int]:
    """The places of the values, class after class.

    A value that is in several classes belongs to the narrowest: 3 to "Grade 3" and not
    to "Any grade".
    """
    if not hits:
        return []
    size = np.array([own.sum() for own in hits])
    table = np.array(hits)
    of = np.where(table, size[:, None], table.shape[1] + 1).argmin(axis=0)
    return [
        int(i) for k in range(len(hits)) for i in np.flatnonzero(table[k] & (of == k))
    ]


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _chosen(extreme: Extreme, key: Codes, subject: Codes, size: int) -> Mask:
    """Rows at the highest level of their subject, for each line."""
    ok = (key >= 0) & (subject >= 0)
    out = np.zeros(len(key), bool)
    if not ok.any():
        return out
    pair = key[ok].astype(np.int64) * max(size, 1) + subject[ok]
    _, where = np.unique(pair, return_inverse=True)
    top = np.full(where.max() + 1, -1)
    np.maximum.at(top, where, extreme.rank[ok])
    out[ok] = extreme.rank[ok] == top[where]
    return out


def _levels_beside(ask: Ask, path: list[str], extreme: Extreme | None) -> list[Level]:
    if extreme is not None and extreme.shown:
        return extreme.levels
    if len(path) < 2:
        raise InputError(
            'across="levels" puts the levels of the last column beside each other, '
            "so it needs one more column for the rows."
        )
    return _path_levels(ask, path[-1])


# ---- all lines of a block


def _lines(
    ask: Ask,
    counter: Counter,
    path: list[str],
    flags: Mapping[str, Mapping[str, Any]],
    extreme: Extreme | None,
) -> list[Line]:
    data, block = ask.data, counter.block
    out: list[Line] = []
    inside = block.mask & (ask.rows.subject >= 0)
    path = path[:-1] if _beside(ask, extreme) else path
    for text, what in (ask.options["top_rows"] or {}).items():
        if isinstance(what, Mapping):
            (name,) = what
            out.append(_distinct(ask, counter, text, name, inside))
            continue
        n, events = counter.of(inside)
        if what == "none":
            n = {k: int(counter.people[k].sum()) - v for k, v in n.items()}
        out.append(Line(text, what, None, 0, what, inside, n, events, top=True))
    base = inside
    if extreme is not None and not extreme.shown:
        base = inside & _chosen(
            extreme, np.where(inside, 0, -1), ask.rows.subject, counter.size
        )
    if not flags and not path and extreme is not None and extreme.shown:
        name = extreme.column
        text = named(ask.options["columns"], data)[name]
        whole = Line(text, name, None, 0, "level", inside, *counter.of(inside), (text,))
        if ask.options["across"] == "levels":
            return [*out, whole]
        for label, rows in _parts(ask, counter, whole, extreme, False):
            found = counter.of(rows)
            out.append(Line(label, name, label, 0, "part", rows, *found, (label,)))
        return out
    if not flags:
        out += _tree(ask, counter, path, inside, (), 0)
        return out
    for text, rules in flags.items():
        rows = base & data.where(rules, "flags=")
        risk = _risk(ask, text)
        if risk is not None:
            rows = rows & _risk_rows(ask, risk)
        n, events = counter.of(rows)
        line = Line(text, None, text, 0, "flag", rows, n, events, (text,), base, risk)
        out.append(line)
        out += _tree(ask, counter, path, rows, (text,), 1)
    return out


def _beside(ask: Ask, extreme: Extreme | None) -> bool:
    """Is the last column of the path shown as columns?"""
    across = ask.options["across"] == "levels"
    return across and (extreme is None or not extreme.shown)


def _tree(
    ask: Ask,
    counter: Counter,
    path: list[str],
    rows: Mask,
    above: tuple[str, ...],
    depth: int,
) -> list[Line]:
    """Class, and below it its terms, as one flat list."""
    if not path:
        return []
    levels, codes, fast = ask.once(
        ("levels", path[0], counter.block.text),
        lambda: _coded(ask, counter.block, path[0]),
    )
    codes = np.where(rows, codes, -1)
    n, events = counter.by_code(codes, len(levels)) if fast else ({}, {})
    out = []
    named = path[0] in ask.levels
    missing = levels[-1].label if levels and levels[-1].hits[-1] else None
    if not named and missing is not None and len(np.unique(codes[codes >= 0])) == 1:
        if codes.max() == len(levels) - 1:
            return []  # nothing is known below this line, so there is no line
    for i, one in enumerate(levels):
        own_n = {k: int(v[i]) for k, v in n.items()}
        own_events = {k: int(v[i]) for k, v in events.items()}
        if fast and not named and not any(own_events.values()):
            continue  # before the mask, which looks at every row of the data
        mask = codes == i if fast else rows & one.mask
        if not fast:
            own_n, own_events = counter.of(mask)
        risk = _risk(ask, one.label)
        if risk is not None:
            mask = mask & _risk_rows(ask, risk)
            own_n, own_events = counter.of(mask)
        keys = (*above, one.label)
        kind = "outer" if len(path) > 1 else "level"
        out.append(
            Line(
                one.label,
                path[0],
                one.label,
                depth,
                kind,
                mask,
                own_n,
                own_events,
                keys,
                rows,
                risk,
            )
        )
        out += _tree(ask, counter, path[1:], mask, keys, depth + 1)
    return out


def _coded(ask: Ask, block: Block, name: str) -> tuple[list[Level], Codes, bool]:
    """The levels of a column in this block, and the level of each row.

    Also says whether each row has one level only.
    """
    levels = block_levels(ask, block, _path_levels(ask, name))
    codes, values = ask.data.codes(name)
    level = np.full(len(values) + 1, -1)
    often = np.zeros(len(values) + 1, int)
    for i, one in enumerate(levels):
        level[one.hits] = i
        often += one.hits
    return levels, level[codes], often.max() <= 1


def _path_levels(ask: Ask, name: str) -> list[Level]:
    levels = levels_of(ask.data, name, ask.levels)
    codes, values = ask.data.codes(name)
    label = missing_line(ask)
    known = any(one.hits[-1] for one in levels)
    if (codes < 0).any() and label is not None and not known:
        hits = np.zeros(len(values) + 1, bool)
        hits[-1] = True
        levels = [*levels, Level(label, hits, codes)]
    return levels


# ---- who can have it


def _risks(ask: Ask, path: list[str], flags: Mapping[str, Any]) -> dict[str, Any]:
    """``at_risk=`` by the name that the line prints.

    A value of the data that has another name in ``levels=`` also finds its line.
    """
    said = ask.options["at_risk"] or {}
    if not isinstance(said, Mapping):
        raise InputError('at_risk=: write {"Pregnancy": {"sex": "female"}}.')
    if not said:
        return {}
    lines = dict.fromkeys(flags)
    values: dict[str, tuple[str, bool]] = {}  # the line of a value; is it alone there?
    for name in path:
        known = ask.data.codes(name)[1]
        for one in _path_levels(ask, name):
            lines[one.label] = None
            own = [text_of(v) for v, hit in zip(known, one.hits, strict=False) if hit]
            if len({*own}) == 1:
                values[own[0]] = (one.label, True)
            for text in own:
                values.setdefault(text, (one.label, False))
    out: dict[str, Any] = {}
    names: dict[str, str] = {}
    for name, rules in said.items():
        line, alone = (name, True) if name in lines else values.get(name, (None, True))
        if line is None:
            raise InputError(
                f"at_risk=: there is no line {name!r}. "
                + nearest(name, sorted(lines), "The lines are")
            )
        if not alone:
            raise InputError(
                f"at_risk=: {name!r} stands in the line {line!r} together with other "
                f"values. Write the name of the line: at_risk={{{line!r}: ...}}."
            )
        if line in out:
            raise InputError(
                f"at_risk=: {names[line]!r} and {name!r} are the same line. Write one."
            )
        out[line], names[line] = rules, name
    return out


def _risk(ask: Ask, label: str) -> Any:
    return ask.memo["risk"].get(label)


def _risk_rows(ask: Ask, rules: Mapping[str, Any]) -> Mask:
    """The rows of the data where it is true.

    The table of the subjects comes first: it also has the men without an event.
    """
    if not _of_people(ask, rules):
        return ask.data.where(rules, "at_risk=")
    out: Mask = np.append(_risk_people(ask, rules), False)[ask.rows.subject]
    return out


def _of_people(ask: Ask, rules: Mapping[str, Any]) -> bool:
    return all(name in ask.people.table.names for name in rules)


def _risk_people(ask: Ask, rules: Mapping[str, Any]) -> Mask:
    """The subjects for whom it is true, from the table of the subjects."""
    people = ask.people
    rows = people.table.where(rules, "at_risk=")
    out = np.zeros(people.count, bool)
    out[people.subject[rows]] = True
    return out


def _who(ask: Ask, counter: Counter, line: Line, key: str) -> Mask:
    """The subjects that can have it, for the time at risk."""
    who = counter.people[key]
    if line.risk is None:
        return who
    if _of_people(ask, line.risk):
        return who & _risk_people(ask, line.risk)
    rows = ask.data.where(line.risk, "at_risk=") & counter.groups[key]
    out = np.zeros(ask.people.count, bool)
    out[ask.rows.subject[rows]] = True
    return who & out


def _out_of(ask: Ask, counter: Counter, line: Line, key: str) -> int:
    """What 100% is in this cell."""
    data, base = ask.data, ask.options["percent_of"]
    block, group = counter.block, counter.groups[key]
    if line.risk is not None:
        if not _of_people(ask, line.risk):
            rows = data.where(line.risk, "at_risk=") & group
            return ask.rows.subjects(rows)
        return int((_risk_people(ask, line.risk) & counter.people[key]).sum())
    if line.top or base == "group":
        return int(counter.people[key].sum())
    if base == "row":
        return sum(line.n[k] for k in counter.single)
    if base == "any event":
        return ask.rows.subjects(group)
    rows = line.rows
    names = _base_columns(base)
    if not rows.any() and line.inside is not None and line.column not in names:
        rows = line.inside  # nobody has it: 100% is that of the line above
    if len(names) > 1:
        both = ask.once(("base", names), partial(_joined_base, ask, names))
        return ask.rows.subjects(
            group & np.isin(both, np.unique(both[rows & (both >= 0)]))
        )
    mine = _base_of_rows(ask, base)
    if mine is None:
        codes = data.codes(base)[0]
        return ask.rows.subjects(group & np.isin(codes, np.unique(codes[rows])))
    if base in block.names:
        return int(counter.people[key].sum())
    table = ask.people.table.codes(base)[0]
    who = np.zeros(ask.people.count, bool)
    who[ask.people.subject[np.isin(table, np.unique(mine[rows]))]] = True
    return int((counter.people[key] & who).sum())


# ---- the order


def _sorted(
    ask: Ask, board: Board, counter: Counter, lines: list[Line], path: list[str]
) -> list[Line]:
    top = [line for line in lines if line.top]
    rest = [line for line in lines if not line.top]
    last = path[-1] if path else None
    if _beside_path(ask):
        last = path[-2] if len(path) > 1 else None
    rest = _frequent_ones(ask, board, counter, rest, last)
    sort = ask.options["sort"]
    check_sort(sort, path)
    order = {name: words_of(ask, name) for name in path}
    fixed = {n for n in ask.levels if not (isinstance(sort, Mapping) and n in sort)}
    by_keys = {line.keys: line for line in rest}
    place = {line.keys: i for i, line in enumerate(rest)}

    def position(line: Line) -> list[Any]:
        out: list[Any] = []
        for i in range(1, len(line.keys) + 1):
            one = by_keys[line.keys[:i]]
            if one.column not in order or one.column in fixed:
                end = 1 if one.others else 2 if _is_added_line(ask, one) else 0
                out.append((end, [place[one.keys]], natural("")))
                continue
            empty = one.rows.any() and _is_missing(ask, one)
            end = 1 if one.others else 2 if empty else 0
            how = [weight(ask, one, w) for w in order[str(one.column)]]
            out.append((end, how, natural(one.label)))
        return out

    return [*top, *sorted(rest, key=position)]


def _frequent_ones(
    ask: Ask, board: Board, counter: Counter, lines: list[Line], last: str | None
) -> list[Line]:
    """The lines that ``at_least=`` and ``keep=`` let stand, and that of ``others=``."""
    rule, others = ask.options["keep"], others_of(ask)
    if rule is not None and not callable(rule):
        raise InputError(
            'keep=: write a rule for a row: keep=lambda row: row.n["Placebo"] > 0.'
        )
    least = least_of(ask.options["at_least"])
    if least is None and rule is None:
        return lines
    keep: set[tuple[str, ...]] = set()
    gone: list[str] = []
    # Below these stands somebody. A line without that is judged itself
    inner = {line.keys[:-1] for line in lines if any(line.events.values())}
    for line in lines:
        above = {line.keys[:i] for i in range(1, len(line.keys) + 1)}
        out_of = partial(_out_of, ask, counter, line)
        fits = least is None or frequent(ask, line.n, out_of, least)
        if line.kind == "flag" and last is not None:
            keep.add(line.keys)  # this line was asked for by name
        elif line.keys not in inner:
            if others is not None and _is_missing(ask, line):
                keep |= above  # an empty value is not another term
            elif fits and (rule is None or rule(_facts(ask, counter, line))):
                keep |= above
            elif fits:
                gone.append(line.label)  # the note of `at_least=` tells the others
        elif others is not None and least is not None and fits:
            keep |= above  # a frequent class stays, also if all its terms are rare
    if gone:
        names = ", ".join(gone[:5]) + (" and more" if len(gone) > 5 else "")
        where = f", {counter.block.text}" if counter.block.text else ""
        what = "Not shown:" if others is None else f"{others} includes"
        board.note(f"{what} {names} ({many(len(gone), 'row')}{where}).")
    joined = [] if others is None else _joined(ask, counter, lines, keep, others)
    return [line for line in lines if line.keys in keep] + joined


def _joined(
    ask: Ask,
    counter: Counter,
    lines: list[Line],
    keep: set[tuple[str, ...]],
    others: str,
) -> list[Line]:
    """One line for all that would be left out, for each class and for the table.

    A value of the data with the same name goes into it.
    """
    rare: dict[tuple[str, ...], list[Line]] = {}
    inner = {line.keys[:-1] for line in lines}
    for line in lines:
        above = line.keys[:-1]
        if above and above not in keep:
            continue
        if line.keys in keep and line.label == others:
            if line.keys in inner:
                raise InputError(
                    f"others=: the data have a line {others!r} already, with lines "
                    'below it. Write another name, for example others="All others".'
                )
            keep.discard(line.keys)
        if line.keys not in keep:
            rare.setdefault(above, []).append(line)
    out = []
    for above, some in rare.items():
        rows = np.any([line.rows for line in some], axis=0)
        first = some[0]
        kind = "level" if first.kind == "outer" else first.kind
        out.append(
            Line(
                others, first.column, others, first.depth, kind, rows,
                *counter.of(rows), (*above, others), first.inside, others=True,
            )
        )  # fmt: skip
    keep |= {line.keys for line in out}
    return [line for line in out if any(line.events.values())]


def _look_above(ask: Ask, lines: list[Line], path: list[str]) -> None:
    """For cumulative numbers: join each line with those above it, in the printed order.

    Only where no subject can be in two lines.
    """
    together: dict[tuple[str, ...], Mask] = {}
    for line in lines:
        single = line.column in path and _one_line_each(ask)
        if line.top or not (single or line.kind == "part"):
            continue
        above = line.keys[:-1]
        rows = line.rows
        if above in together:
            rows = rows | together[above]
        together[above] = line.above = rows


def _one_line_each(ask: Ask) -> bool:
    """Has every subject one row, and so one line?"""
    return ask.same_table and not ask.people.twice


def _beside_path(ask: Ask) -> bool:
    return ask.options["across"] == "levels" and not (
        ask.options["highest"] or ask.options["lowest"]
    )


def _is_missing(ask: Ask, line: Line) -> bool:
    if line.column not in ask.data.names or not line.rows.any():
        return False
    codes = ask.data.codes(line.column)[0]
    return bool(codes[int(np.argmax(line.rows))] < 0)


def _is_added_line(ask: Ask, line: Line) -> bool:
    """Is it the line of the missing values, which nobody named in ``levels=``?"""
    own = ask.levels.get(str(line.column))
    said = own if isinstance(own, Mapping) else map(text_of, own or ())
    return _is_missing(ask, line) and line.label not in said


class _ByGroup(dict[str, float]):
    """One number for each group. A wrong name stops with help."""

    def __missing__(self, key: str) -> float:
        raise InputError(
            f"keep=: there is no group {key!r}. " + nearest(key, self, "The groups are")
        )


@dataclass(frozen=True)
class Facts:
    """What ``keep=`` sees of a row."""

    label: str
    n: Mapping[str, float]
    percent: Mapping[str, float]
    events: Mapping[str, float]


def _facts(ask: Ask, counter: Counter, line: Line) -> Facts:
    whole = {key: _out_of(ask, counter, line, key) for key in counter.groups}
    percent = {k: 100 * line.n[k] / v if v else 0.0 for k, v in whole.items()}

    def named(values: Mapping[str, float]) -> _ByGroup:
        return _ByGroup(values)

    return Facts(line.label, named(line.n), named(percent), named(line.events))


# ---- writing


def _cells(
    look: Look, line: Line, behind: RowsBehind, time: Exposure | None
) -> tuple[Pattern, ...] | None:
    """What stands in the cells. A mean, or a rate without a time, stops with help."""
    found = look.patterns("categories", line.column, behind, True)
    words = rate_words(found or ())
    if words and time is None:
        raise InputError(
            f".stats(): {sorted(words)[0]!r} needs the time of each subject: "
            'time_at_risk="days_followed", time_unit="days".'
        )
    if "rate" in words and time is not None and time.day is None:
        raise InputError(
            '.stats(): "rate" counts the time until the first event, so it needs its '
            'day: until="day". For all events over all time write "event rate".'
        )
    only_counts(
        tuple(
            p
            for p in found or ()
            if p.call is not None or not {s.base for s in p.slots} & {*WORDS}
        ),
        line.column or line.label,
    )
    return found


def _write(
    ask: Ask,
    board: Board,
    look: Look,
    counter: Counter,
    line: Line,
    extreme: Extreme | None,
    time: Exposure | None,
) -> None:
    block, deep = counter.block, len(counter.block.labels) + line.depth
    behind = ask.behind(block, line.rows)
    patterns = _cells(look, line, behind, time)
    if line.kind in ONE_NUMBER:
        patterns = read_all(line.kind, "percent")
    if line.kind == "none" and patterns and rate_words(patterns):
        # Who has no event has no rate
        plain = tuple(p for p in patterns if not rate_words([p]))
        patterns = plain or read_all("n")
    across = ask.options["across"]
    inside = patterns  # of the levels inside the line
    if patterns and any(p.has(CUMULATIVE) for p in patterns):
        _check_cumulative(ask, counter, patterns, extreme)
        if line.above is None:
            patterns = tuple(p for p in patterns if not p.has(CUMULATIVE))
    together = None if line.above is None else counter.of(line.above)[0]
    name = line.keys[0] if line.keys else line.label
    name = f"{block.text}|{name}"
    whole = {k: _out_of(ask, counter, line, k) for k in counter.groups}

    def rates(key: str, rows: Mask) -> dict[str, Any]:
        assert time is not None
        who = _who(ask, counter, line, key)
        return time.of(counter, replace(line, rows=rows), key, who)

    def write(
        p: Pattern, g: Group, n: int, events: int, level: str | None, part: str = "",
        rows: Mask | None = None, so_far: Mapping[str, int] | None = together,
    ) -> str:  # fmt: skip
        """Fill one cell.

        ``part``: the column whose levels stand inside the line. ``so_far``: the
        subjects of this line and of those above it.
        """
        have = share_of(n, whole[g.key], ask.confidence)
        have.values["events"] = have.values["distinct"] = events
        if so_far is not None:
            add_up(have, so_far[g.key], whole[g.key])
        words = rate_words([p])
        found: dict[str, Any] = {}
        if time is not None and words and line.kind != "none":
            found = rates(g.key, line.rows if rows is None else rows)
            years = years_of(p, patterns or (), time) if "years" in words else None
            time.add(have, found, ask.confidence, years)
        text = board.write(
            p, have, behind, table="counts", column=part or line.column, level=level,
            within=_where(block, line, bool(part)), group=g.key,
        )  # fmt: skip
        for word in sorted(words & RATES) if found else ():
            # What is behind a rate does not print, but stands in the numbers
            for name, value in zip(("events", "years"), found[word], strict=True):
                entry = {"statistic": f"{name} of the {word}", "value": float(value)}
                blank = {"text": "", "method": None, "confidence": None}
                board.numbers.append(board.numbers[-1] | entry | blank)
        return text

    cells: dict[str, str] = {}
    beside = across == "levels"
    if patterns is not None and not beside:
        for g in ask.groups:
            for i, p in enumerate(patterns):
                key = g.key
                if across == "stats":
                    key = _inner(ask, board, g, p, line.kind)
                elif i:
                    break
                n, events = line.n[g.key], line.events[g.key]
                cells[key] = write(p, g, n, events, line.level)
    source = Source(
        "share", lambda g: (line.n[g.key], whole[g.key]), column=line.column,
        level=line.level, within=_where(block, line), behind=behind,
        rows=lambda g: counter.groups[g.key] & line.rows, hit=line.rows,
        label=line.label if line.top else "",
    )  # fmt: skip
    rows_behind: dict[str, Callable[[], Mask]] = {
        g.key: partial(np.logical_and, counter.groups[g.key], line.rows)
        for g in ask.groups
    }
    usable = source if line.kind not in ONE_NUMBER and patterns is not None else None

    def of_rates(p: Pattern) -> Source | None:
        """A row with a rate compares rates."""
        words = rate_words([p]) & RATES
        if not words or time is None or line.kind == "none":
            return None
        word = "rate" if "rate" in words else "event rate"

        def of(g: Group) -> tuple[int, float]:
            events, years = rates(g.key, line.rows)[word]
            return events, years * 100 / time.per  # a difference prints for ``per``

        return replace(source, kind="rate", of=of)

    if usable is not None and patterns:
        first = patterns[0]
        if across == "stats" and not any(
            s.base == "percent" for p in patterns for s in p.slots
        ):
            first = next((p for p in patterns if rate_words([p]) & RATES), first)
        usable = of_rates(first) or usable
    row = Row(line.label, cells, deep, line.kind, name, usable, rows_behind)
    if line.top:
        row.kind = "any"
    board.rows.append(row)
    more = patterns[1:] if patterns and across is None else ()
    for p in more:
        cells = {
            g.key: write(p, g, line.n[g.key], line.events[g.key], line.level)
            for g in ask.groups
        }
        text = p.label(ask.confidence)
        board.rows.append(Row(text, cells, deep + 1, "value", name, of_rates(p)))
    if beside:
        _beside_cells(ask, counter, line, extreme, inside or (), row, write)
    elif (
        extreme is not None
        and extreme.shown
        and line.kind not in (*ONE_NUMBER, "none", "part")
    ):
        _below_cells(ask, board, counter, line, extreme, inside or (), name, write)


def _check_cumulative(
    ask: Ask, counter: Counter, patterns: Sequence[Pattern], extreme: Extreme | None
) -> None:
    """Lines can be added up only if nobody stands in two of them."""
    in_levels = extreme is not None and extreme.shown
    if not in_levels and (not _one_line_each(ask) or not ask.options["columns"]):
        raise InputError(
            ".stats(): a cumulative number adds up the lines, and here a subject can "
            "stand in several lines, so it would count twice. It works where each "
            "subject is in one line: with highest= or lowest=, or in ts.summary()."
        )
    base = ask.options["percent_of"]
    whole = ("group", "any event", *counter.block.names)
    same = all(name in whole for name in _base_columns(base))
    same &= in_levels or not ask.memo["risk"]
    if any(p.has(["cumulative percent"]) for p in patterns) and not same:
        raise InputError(no_same_whole(base))


def _where(block: Block, line: Line, inside: bool = False) -> str:
    above = " > ".join(line.keys if inside else line.keys[:-1])
    return " | ".join(x for x in (block.text, above) if x)


def _inner(ask: Ask, board: Board, g: Group, p: Pattern, kind: str) -> str:
    """The column of this statistic. A line with its own ``.stats()`` can add one."""
    label = p.label(ask.confidence)
    own = [c for c in board.columns if c.group is not None and c.group.key == g.key]
    found = next((c for c in own if c.label == label), None)
    if found is not None:
        return found.key
    if kind in ONE_NUMBER:  # its name says what it counts
        return next((c for c in own if c.label.startswith(f"{kind} ")), own[0]).key
    new = replace(own[-1], key=f"{g.key} | {label}", label=label)
    place = next(i for i, c in enumerate(board.columns) if c is own[-1])
    board.columns.insert(place + 1, new)
    return new.key


def _parts(
    ask: Ask, counter: Counter, line: Line, extreme: Extreme | None, beside: bool
) -> list[tuple[str, Mask]]:
    """The levels inside a line, each subject once if ``highest=``."""
    if extreme is not None and extreme.shown:
        key = np.where(line.rows, 0, -1)
        chosen = _chosen(extreme, key, ask.rows.subject, counter.size)
        return [
            (one.label, chosen & one.mask)
            for one in block_levels(ask, counter.block, extreme.levels)
            if beside or not _is_added(ask, extreme.column, one, chosen)
        ]
    levels = _path_levels(ask, _last(ask))
    return [(o.label, line.rows & o.mask) for o in levels]


def _is_added(ask: Ask, name: str, one: Level, rows: Mask) -> bool:
    """Is it the line of the missing values, which nobody asked for, and empty?"""
    own = ask.levels.get(name)
    said = own if isinstance(own, Mapping) else map(text_of, own or ())
    return bool(one.hits[-1]) and one.label not in said and not (rows & one.mask).any()


def _last(ask: Ask) -> str:
    return [*named(ask.options["columns"], ask.data)][-1]


def _beside_cells(
    ask: Ask,
    counter: Counter,
    line: Line,
    extreme: Extreme | None,
    patterns: Sequence[Pattern],
    row: Row,
    write: Callable[..., str],
) -> None:
    if not patterns:
        return
    part, above = _last(ask), np.zeros(ask.data.count, bool)
    for label, rows in _parts(ask, counter, line, extreme, True):
        n, events = counter.of(rows)
        above |= rows
        so_far = counter.of(above)[0]
        for g in ask.groups:
            row.cells[f"{g.key} | {label}"] = write(
                patterns[0], g, n[g.key], events[g.key], label, part, rows, so_far
            )


def _below_cells(
    ask: Ask,
    board: Board,
    counter: Counter,
    line: Line,
    extreme: Extreme,
    patterns: Sequence[Pattern],
    name: str,
    write: Callable[..., str],
) -> None:
    if not patterns:
        return
    deep = len(counter.block.labels) + line.depth + 1
    stats = ask.options["across"] == "stats"
    above = np.zeros(ask.data.count, bool)
    for label, rows in _parts(ask, counter, line, extreme, False):
        n, events = counter.of(rows)
        above |= rows
        so_far = counter.of(above)[0]
        cells: dict[str, str] = {}
        below: list[Row] = []
        for i, p in enumerate(patterns):
            own = {
                g.key: write(
                    p, g, n[g.key], events[g.key], label, extreme.column, rows, so_far
                )
                for g in ask.groups
            }
            if stats:
                cells |= {
                    _inner(ask, board, g, p, "part"): own[g.key] for g in ask.groups
                }
            elif i:
                text = p.label(ask.confidence)
                below.append(Row(text, own, deep + 1, "value", name))
            else:
                cells = own
        where = np.flatnonzero(rows)  # a mask for each part would fill the memory
        behind: dict[str, Callable[[], Mask]] = {
            g.key: partial(_only, counter.groups[g.key], where) for g in ask.groups
        }
        board.rows.append(Row(label, cells, deep, "part", name, None, behind))
        board.rows += below


def _only(group: Mask, rows: Codes) -> Mask:
    out = np.zeros(len(group), bool)
    out[rows] = group[rows]
    return out


# ---- notes


ROWS_COUNT = ("events", "event rate", "years")
"""Words that count every row, so nobody is counted once."""


def _notes(
    ask: Ask,
    board: Board,
    columns: Mapping[str, str],
    patterns: Sequence[Pattern],
    extreme: Extreme | None,
    joined: bool,
) -> None:
    options = ask.options
    words = {s.base for p in patterns for s in p.slots}
    people = extreme is not None or not words or words - {*ROWS_COUNT}
    if people and (not ask.same_table or ask.people.twice):
        text = "Each subject is counted once per row"
        if extreme is not None:
            word = "highest" if options["highest"] else "lowest"
            name = extreme.column
            label = ask.data.label(name)
            if len(columns) > 1:
                label = columns.get(name, label)
            elif label == name and columns.get(name, name) != name:
                label = "level"  # "Worst grade" is a title, not the name of a grade
            text += f", at the {word} {label}"
        board.note(f"{text}.")
    elif ask.people.id is None:
        board.note("Each row of the data is counted as one subject.")
    names = {s.name for p in patterns for s in p.slots}
    if "events" in names:
        board.note(
            "Events = all recorded events, including repeated events in a subject."
        )
    base = options["percent_of"]
    if base == "any event":
        board.note("Percentages are based on subjects with at least one event.")
    elif base == "row":
        board.note("Percentages are based on all subjects in the row.")
    elif base != "group":
        names_of = (columns.get(b, ask.data.label(b)) for b in _base_columns(base))
        text = " and ".join([*names_of, *_cut_whole(ask, _base_columns(base))])
        board.note(f"Percentages are based on subjects with the same {text}.")
    note_empty(ask, board, check_flags(options["flags"]))
    for label, rules in ask.memo["risk"].items():
        what = ", ".join(f"{k} = {_said(v)}" for k, v in rules.items())
        board.note(f"{label}: percentages are based only on subjects with {what}.")
    note_least(board, ask, joined)
    counted = np.any([*ask.rows.groups], axis=0)
    for name in columns:
        codes = ask.data.codes(name)[0]
        gone = int((counted & (codes < 0)).sum())
        if gone and options["missing"] is False:
            board.note(f"{columns[name]}: missing in {many(gone, 'row')}.")
        if name in ask.levels:
            levels = levels_of(ask.data, name, ask.levels)
            if said := not_shown(ask.data, name, levels, counted, columns[name]):
                board.note(said)
    if any(n.startswith("percent ci") for n in names):
        board.note_percent_ci(ask.confidence)


def _note_rates(
    ask: Ask, board: Board, time: Exposure, patterns: Sequence[Pattern]
) -> None:
    words = rate_words(patterns)
    if words:
        rows = np.any([block.mask for block in ask.blocks()], axis=0)
        names = {name for p in patterns for name in p.names}
        interval = any(f"{word} ci" in name for word in words for name in names)
        with_years = [p for p in patterns if p.has(["years"])]
        years = {years_of(p, patterns, time) for p in with_years}
        time.note(board, words, rows, interval, years)
        return
    word = "event rate" if time.day is None else "rate"
    board.note(f'No cell shows a rate. Write .stats("{word} (ci)").')


def _cut_whole(ask: Ask, base: Sequence[str]) -> list[str]:
    """The conditions of ``where=`` that also took subjects out of the 100%."""
    who = ask.options.get("id") or ask.people.id
    if ask.data.before is None or who is None:
        return []
    full, rules = ask.data.before
    if any(name not in full.names for name in base):
        return []
    codes = np.c_[tuple(full.codes(name)[0] for name in (*base, who))]
    _, pair = np.unique(codes, axis=0, return_inverse=True)
    _, whole = np.unique(codes[:, :-1], axis=0, return_inverse=True)
    pair, whole = pair.ravel(), whole.ravel()
    said = []
    for name, want in rules.items():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            kept = full.where({name: want})
        same = np.isin(whole, whole[kept])
        if len(np.unique(pair[same])) > len(np.unique(pair[kept])):
            said.append(f"{ask.data.label(name)} = {_said(want)}")
    return said


def _said(value: Any) -> str:
    if value is None:
        return "no value"
    if isinstance(value, list | tuple):
        return " or ".join(_said(v) for v in value)
    return text_of(value)
