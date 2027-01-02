"""``ts.correlations``: how strongly measurements go together, two at a time."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Any, Literal

import narwhals.stable.v2 as nw
import numpy as np
from narwhals.stable.v2.typing import IntoDataFrame

from ._arrange import Arranged, Body, Leaf, Line, Pairs, RowStep, level_of
from ._board import Have
from ._data import Data, Floats, Mask, text_of
from ._errors import InputError, one_of, with_labels
from ._explain import Behind
from ._groups import many
from ._table import LABELS, Table, table
from ._words import Pattern, ci, read_cells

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
    columns: Sequence[str],
    *,
    stats: Any = "r",
    method: Literal["pearson", "spearman", "kendall"] = "pearson",
    triangle: Literal["lower", "upper", "both"] = "lower",
    where: Mapping[str, Any] | None = None,
    labels: Mapping[str, str] | None = None,
) -> Table:
    """Show the correlation of each pair of numeric variables.

    The rows have the names of the variables, each with a number, and the column headers
    have only the numbers. A correlation is between -1 and 1; 0 means no relation. Each
    pair uses the rows that have both values.

    Args:
        data: Data frame with one row for each subject and one variable for each
            measurement.
        columns: Two or more numeric variables, in the order of the table, for example
            ``["age", "weight"]``.
        stats: What the cells show: ``"r"``, ``"p-value"``, ``"n"`` (the rows with both
            values), and an interval behind the correlation, ``"r (ci)"`` or
            ``"r (90% ci)"``. A list gives each its own row.
        method: Correlation coefficient. One of ``"pearson"``, ``"spearman"`` or
            ``"kendall"``.
        triangle: Half of the table that is shown. One of ``"lower"``, ``"upper"`` or
            ``"both"``.
        where: Selects rows of the data, for example ``where={"sex": "F"}``. Default:
            all rows.
        labels: Labels for your variables, for example
            ``labels={"age": "Age (years)"}``. Not needed if the data frame has labels
            already.

    Returns:
        A table. All steps that change the look work: ``.title()``, ``.precision()``,
        ``.save()`` and the others. ``.numbers`` holds the numbers, not rounded.

    Raises:
        InputError: A variable does not exist or is not numeric, or there are fewer
            than two.

    Examples:
        >>> import pandas as pd, tabsummary as ts
        >>> people = pd.DataFrame(
        ...     {"age": [31, 45, 52, 60], "pressure": [118, 121, 135, 131]}
        ... )
        >>> ts.correlations(people, ["age", "pressure"])
        ───────────────────────
                      1     2
        ───────────────────────
        1. age       1.00
        2. pressure  0.83  1.00
        ───────────────────────
        Pearson correlation of 4 rows.
    """
    one_of(method, METHODS, "method")
    one_of(triangle, SHOWN, "triangle")
    if isinstance(columns, Mapping):
        raise InputError(
            f"correlations(): write the variables as a list, {[*columns]}, and their "
            "labels in labels=."
        )
    names = [columns] if isinstance(columns, str) else [*dict.fromkeys(columns)]
    if len(names) < 2:
        raise InputError("columns: write two or more different variables of numbers.")
    with_labels(labels, LABELS)
    asked = Data(data, labels)
    for name in names:
        asked.need(name, "columns")
    asked = asked.chosen(where)
    keys = [str(i + 1) for i in range(len(names))]
    own = nw.get_native_namespace(asked.frame)
    heads = Data(nw.from_dict({"column": keys}, backend=own).to_native())
    step = Correlations(
        asked, tuple(names), [_numbers(asked, name) for name in names],
        method, triangle, _read(stats),
    )  # fmt: skip
    return table()._for_numbers(heads, ("column",))._add(step)


def pairs(
    columns: Sequence[Floats], method: str, confidence: float = 0.95
) -> dict[tuple[int, int], Answer]:
    """Correlate each variable with those before it, and with itself.

    The table and the heat map both use it. Each pair takes the rows that have both
    values. The correlation of a variable with itself is 1, and has no p-value.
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


def _numbers(data: Data, name: str) -> Floats:
    try:
        return data.floats(name)
    except InputError:
        text = next((v for v in data.codes(name)[1] if not _is_number(v)), None)
        if text is None or data.is_date(name):
            raise
        raise InputError(
            f"columns: a correlation needs numbers, and {name} holds "
            f"{text_of(text)!r}. Leave it out. To compare its groups, write "
            "ts.table(data, one_row_per_subject=True, "
            f"columns={name!r}).add_summary(...)."
        ) from None


def _is_number(value: Any) -> bool:
    try:
        float(value)
    except (TypeError, ValueError):
        return False
    return True


def _read(stats: Any) -> tuple[Pattern, ...]:
    found: tuple[Pattern, ...] = read_cells(stats, "stats=", "r")
    for p in found:
        wrong = next((s for s in p.slots if s.base not in WORDS), None)
        if p.call is None and wrong is None:
            continue
        what = f"your function {p.text!r}" if wrong is None else repr(wrong.base)
        raise InputError(
            f"correlations(): stats={what} is not for a correlation. Write "
            '"r", "r (ci)", "p-value" or "n".'
        )
    return tuple(
        replace(p, own_label="p-value")
        if p.names == ("p",) and p.own_label is None else p for p in found
    )  # fmt: skip


# ---- the rows


@dataclass(frozen=True, eq=False)
class Correlations(RowStep):
    """A row for each variable of numbers. The headings are the numbers of the rows."""

    data: Data
    names: tuple[str, ...]
    x: Sequence[Floats]
    method: str
    triangle: str
    stats: tuple[Pattern, ...] = ()
    given = True

    @property
    def blocks(self) -> int:
        return 0

    def found(self, table: Arranged, level: float) -> dict[tuple[int, int], Answer]:
        """All pairs, once for each level of an interval."""
        kept = table.kept.setdefault("pairs", {})
        if level not in kept:
            kept[level] = pairs(self.x, self.method, level)
        out: dict[tuple[int, int], Answer] = kept[level]
        return out

    def lines(self, body: Body, scope: Pairs) -> list[Line]:
        return [self._line(body, i, scope) for i in range(len(self.names))]

    def _line(self, body: Body, i: int, scope: Pairs) -> Line:
        name = self.names[i]
        label = self.data.label(name)
        body.board.look = body.table.look_of([{name, label}], scope)
        line = Line(f"{i + 1}. {label}", said=label, kind="value")

        def cell(p: Pattern, leaf: Leaf) -> str:
            j = int(leaf.key) - 1
            own = _of_itself(p) if i == j else p
            if own is None or not SHOWN[self.triangle](i, j):
                return ""
            one = self.found(body.table, level_of(p))[max(i, j), min(i, j)]
            return body.board.write(
                own, self._have(one, level_of(p)), kind="correlation",
                column=name, versus=self.names[j], group=leaf.key,
            )  # fmt: skip

        return body.with_statistics(
            line, self.stats, cell, lambda p: p.text,
            lambda leaf: self._behind(i, int(leaf.key) - 1),
        )  # fmt: skip

    def _have(self, one: Answer, level: float) -> Have:
        p = np.nan if one.p_value is None else one.p_value
        way = f"{METHODS[self.method]} correlation"
        return Have(
            {"r": one.estimate, "r ci": (one.conf_low, one.conf_high), "p": p,
             "n": one.n},
            methods={"r": way, "r ci": one.conf_method or "", "p": one.method or ""},
            confidence=level,
        )  # fmt: skip

    def _behind(self, i: int, j: int) -> Behind:
        both: Mask = ~np.isnan(self.x[i]) & ~np.isnan(self.x[j])
        label = self.data.label
        names = [label(self.names[i]), label(self.names[j])]
        text = f"Uses {many(int(both.sum()), 'row')} with {' and '.join(names)}."
        if i == j:
            text = f"Uses {many(int(both.sum()), 'row')} with {names[0]}."
        return Behind((text,), None, np.flatnonzero(both), self.data)

    # ---- notes

    def finish(self, table: Arranged) -> None:
        found = self.found(table, level_of(self.stats[0]))
        counts = [one.n or 0 for (i, j), one in found.items() if i != j]
        few, most = min(counts), max(counts)
        complete = int((~np.isnan(np.stack(self.x)).any(axis=0)).sum())
        size = many(most, "row") if few == most else f"{few} to {most} rows"
        same = few == complete == most
        each = "" if same else ": each pair uses the rows with both values"
        table.note(f"{METHODS[self.method]} correlation of {size}{each}.")
        if same and self.data.count > complete:
            gone = many(self.data.count - complete, "row")
            table.note(f"Excluded: {gone} with missing values.")
        (first, *others) = self.stats
        if not others and not first.listed and first.names != ("r",):
            table.note(f"Cells = {first.label(level_of(first))}.")
        for level in dict.fromkeys(
            level_of(p) for p in self.stats if any(s.name != s.base for s in p.slots)
        ):
            ways = [one.conf_method for one in self.found(table, level).values()]
            if way := next(filter(None, ways), None):
                table.note(f"{ci(level)} for correlations: {way}.")


def _of_itself(pattern: Pattern) -> Pattern | None:
    """The cell of a variable with itself: only r, which is 1, or only n."""
    slots = [s for word in ("r", "n") for s in pattern.slots if s.name == word]
    return replace(pattern, parts=(slots[0],)) if slots else None
