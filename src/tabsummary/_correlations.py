"""``ts.correlations``: how strongly measurements go together, two at a time."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import replace
from typing import TYPE_CHECKING, Any, Literal

import narwhals.stable.v2 as nw
import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from . import _stars
from ._ask import Ask, ask, columns_of, one_table
from ._board import Board, Column, Have, Row
from ._data import Floats, Mask, text_of
from ._errors import InputError, one_of
from ._groups import many
from ._result import Result
from ._steps import Look
from ._words import Pattern, beside_name, ci

if TYPE_CHECKING:
    from .stat._answer import Answer

METHODS = {"pearson": "Pearson", "spearman": "Spearman", "kendall": "Kendall tau-b"}
SHOWN: dict[str, Callable[[int, int], bool]] = {
    "lower": lambda row, column: column <= row,
    "upper": lambda row, column: column >= row,
    "both": lambda row, column: True,
}
"""Which cells each word of ``triangle=`` prints."""
WORDS = ("r", "p", "n")


def correlations(
    data: IntoDataFrame,
    columns: Sequence[str] | Mapping[str, str],
    *,
    method: Literal["pearson", "spearman", "kendall"] = "pearson",
    triangle: Literal["lower", "upper", "both"] = "lower",
    stars: bool = False,
    where: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
    confidence: float = 0.95,
) -> Result:
    """Show the correlation of each pair of numeric columns.

    The rows have the names of the columns, each with a number, and the headings have
    only the numbers. A correlation is between -1 and 1; 0 means no relation. Each pair
    uses the rows that have both values.

    Args:
        data: Data frame with one row for each subject and one column for each
            measurement.
        columns: Two or more numeric columns, in the order of the table.
            - A list of columns, for example ``["age", "weight"]``. The row label is the
              label of the column, or its name.
            - A dictionary with your own labels, for example ``{"age": "Age (years)"}``.
        method: Correlation coefficient. One of ``"pearson"``, ``"spearman"`` or
            ``"kendall"``.
        triangle: Half of the table that is shown. One of ``"lower"``, ``"upper"`` or
            ``"both"``.
        stars: If ``True``, marks small p-values with stars: * p < 0.05, ** p < 0.01,
            *** p < 0.001. A note explains them.
        where: Selects rows of the data, for example ``where={"sex": "F"}``. Default:
            all rows.
        labels: Labels for your columns, for example ``labels={"age": "Age (years)"}``.
            Not needed if the data frame has labels already.
        confidence: Confidence level of the intervals, between 0 and 1. For example,
            ``confidence=0.90`` gives 90% intervals. It has an effect only if the table
            shows an interval, for example with ``.stats("r (ci)")``.

    Returns:
        A `Result`. ``.stats()`` sets what the cells show: ``r``, ``ci``, ``p`` and
        ``n``. ``.tables["correlations"]`` has one row for each pair.

    Raises:
        InputError: A column does not exist or does not hold numbers, or there are fewer
            than two.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"age": [31, 45, 52, 60], "pressure": [118, 121, 135, 131]}
        ... )
        >>> table = ts.correlations(people, {"age": "Age", "pressure": "Pressure"})
        >>> table.cell("Pressure", "1")
        '0.83'
    """
    table, people = one_table(
        data, id=None, by=None, out_of=None, where=where, levels=None, pool=None,
        total=False, labels=labels,
    )  # fmt: skip
    question = ask(
        "correlations", table, people, confidence=confidence, columns=columns,
        method=method, triangle=triangle, stars=stars,
    )  # fmt: skip
    return Result(make, question, look_of(Look()))


def look_of(look: Look) -> Look:
    """The cells of this question. Those that somebody chose before are for others."""
    stats = ("numbers", "categories", "stats by column")
    kept = tuple(step for step in look.steps if step.kind not in stats)
    return Look(kept, {"numbers": "r"})


def pairs(
    columns: Sequence[Floats], method: str, confidence: float = 0.95
) -> dict[tuple[int, int], Answer]:
    """Correlate each column with those before it, and with itself.

    The table and the heat map both use it. Each pair takes the rows that have both
    values. The correlation of a column with itself is 1, and has no p-value.
    """
    from .stat._answer import Answer
    from .stat.numbers import correlation

    out = {}
    for i, x in enumerate(columns):
        for j in range(i):
            out[i, j] = correlation(x, columns[j], method, confidence=confidence)
        own = x[~np.isnan(x)]
        r = 1.0 if len(own) and np.ptp(own) > 0 else np.nan
        out[i, i] = Answer(
            "correlation", r, conf_low=np.nan, conf_high=np.nan, p_value=np.nan,
            n=len(own),
        )  # fmt: skip
    return out


def make(ask: Ask, look: Look) -> Board:
    """Fill the board."""
    options = ask.options
    one_of(options["method"], METHODS, "method")
    shown = SHOWN[one_of(options["triangle"], SHOWN, "triangle")]
    if not isinstance(options["stars"], bool):
        raise InputError(f"stars= must be True or False, not {options['stars']!r}.")
    board = ask.board(look)
    names = columns_of(ask, options["columns"])
    if len(names) < 2:
        raise InputError("columns: write two or more different columns of numbers.")
    inside: Mask = np.any([*ask.rows.groups], axis=0)
    x = ask.once(
        "values", lambda: [np.where(inside, _numbers(ask, n), np.nan) for n in names]
    )
    found = ask.once("pairs", lambda: pairs(x, options["method"], ask.confidence))
    behind = ask.behind(ask.blocks()[0])
    keys = [str(j + 1) for j in range(len(names))]
    board.columns = [Column(key, key) for key in keys]
    cells: dict[str, Pattern] = {}
    for i, (name, label) in enumerate(names.items()):
        patterns = _patterns(look, name, behind)
        if options["stars"] and not any(p.has("r") for p in patterns):
            raise InputError(
                ".stats(): stars=True marks r, and these cells do not show it. Add r, "
                "or leave stars= out."
            )
        text = f"{i + 1}. {label}"
        beside = beside_name(patterns)
        if not beside:
            board.rows.append(Row(text, {}, 0, "heading", name, said=label))
        for p in patterns:
            row = Row(
                text if beside else _label(p, ask.confidence), {},
                0 if beside else 1 + p.below, "value", name, line=p.text,
                said=label if beside else "",
            )  # fmt: skip
            for j, other in enumerate(names):
                own = _of_itself(p) if i == j else p
                if own is None or not shown(i, j):
                    continue
                row.cells[keys[j]] = board.write(
                    own, _have(ask, found[max(i, j), min(i, j)]), behind,
                    table="correlations", column=name, versus=other, group=keys[j],
                )  # fmt: skip
                both = ~np.isnan(x[i]) & ~np.isnan(x[j])
                row.behind[keys[j]] = lambda both=both: both  # type: ignore[misc]
            board.rows.append(row)
        cells |= {p.text: p for p in patterns}
    _notes(ask, board, x, found, [*cells.values()])
    board.tables["correlations"] = {
        "what": "Each pair of columns, not rounded", "rows": _rows([*names], found),
        "schema": _SCHEMA, "sas": "PearsonCorr, SpearmanCorr, KendallCorr",
        "r": "cor.test()",
    }  # fmt: skip
    return board


def _numbers(ask: Ask, name: str) -> Floats:
    try:
        return ask.data.floats(name)
    except InputError:
        text = next(v for v in ask.data.codes(name)[1] if not _is_number(v))
        raise InputError(
            f"columns: a correlation needs numbers, and {name} holds "
            f"{text_of(text)!r}. Leave it out. To compare its groups, write "
            f"ts.summary(data, columns, by={name!r})."
        ) from None


def _is_number(value: Any) -> bool:
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


# ---- the cells


def _patterns(look: Look, name: str, behind: Any) -> tuple[Pattern, ...]:
    found = look.patterns("numbers", name, behind) or ()
    for p in found:
        wrong = next((s for s in p.slots if s.base not in WORDS), None)
        if p.call is None and wrong is None:
            continue
        if wrong is not None and wrong.name.startswith("mean ci"):
            raise InputError(".stats(): 'ci' stands alone here. Write 'r ci'.")
        what = f"your function {p.text!r}" if wrong is None else repr(wrong.base)
        raise InputError(
            f".stats(): {what} is not for ts.correlations(). Use r, ci, p and n."
        )
    return found


def _label(pattern: Pattern, confidence: float) -> str:
    text = pattern.label(confidence)
    return "p" if text == "P" else text


def _of_itself(pattern: Pattern) -> Pattern | None:
    """The cell of a column with itself: only r, which is 1, or only n."""
    slots = [s for word in ("r", "n") for s in pattern.slots if s.name == word]
    return replace(pattern, parts=(slots[0],)) if slots else None


def _have(ask: Ask, one: Answer) -> Have:
    p = np.nan if one.p_value is None else one.p_value
    way = f"{METHODS[ask.options['method']]} correlation"
    return Have(
        {"r": one.estimate, "r ci": (one.conf_low, one.conf_high), "p": p, "n": one.n},
        methods={"r": way, "r ci": one.conf_method or "", "p": one.method or ""},
        confidence=ask.confidence,
        marks={"r": _stars.stars(p)} if ask.options["stars"] else {},
    )


# ---- notes and .tables


def _notes(
    ask: Ask, board: Board, x: Sequence[Floats],
    found: Mapping[tuple[int, int], Answer], cells: Sequence[Pattern],
) -> None:  # fmt: skip
    counts = [one.n or 0 for (i, j), one in found.items() if i != j]
    few, most = min(counts), max(counts)
    alone = ask.people.id is None or (ask.same_table and not ask.people.twice)
    who = "subject" if alone else "record"
    complete = int((~np.isnan(np.stack(x)).any(axis=0)).sum())
    size = many(most, who) if few == most else f"{few} to {most} {who}s"
    each = "" if few == complete == most else f": each pair uses the {who}s with both "
    text = f"{METHODS[ask.options['method']]} correlation of {size}{each}"
    board.note(f"{text}values." if each else f"{text}.")
    everybody = int(np.any([*ask.rows.groups], axis=0).sum())
    if not each and everybody > complete:
        gone = many(everybody - complete, who)
        board.note(f"Excluded: {gone} with missing values.")
    if len(cells) == 1 and beside_name(cells) and cells[0].names != ("r",):
        board.note(f"Cells = {_label(cells[0], ask.confidence)}.")
    if any(s.name != s.base for p in cells for s in p.slots):
        ways = [one.conf_method for one in found.values() if one.conf_method]
        if ways:
            board.note(f"{ci(ask.confidence)} for correlations: {ways[0]}.")
    if ask.options["stars"]:
        board.note(board.ours(_stars.note()))


def _rows(
    names: Sequence[str], found: Mapping[tuple[int, int], Answer]
) -> list[dict[str, Any]]:
    return [
        {
            "column": names[i], "versus": names[j], "n": one.n, "r": one.estimate,
            "conf_low": one.conf_low, "conf_high": one.conf_high,
            "statistic": one.statistic, "df": one.df, "p_value": one.p_value,
            "method": one.method,
        }
        for (i, j), one in found.items()
        if i != j
    ]  # fmt: skip


_SCHEMA = {
    "column": nw.String(), "versus": nw.String(), "n": nw.Int64(), "r": nw.Float64(),
    "conf_low": nw.Float64(), "conf_high": nw.Float64(), "statistic": nw.Float64(),
    "df": nw.Float64(), "p_value": nw.Float64(), "method": nw.String(),
}  # fmt: skip
