"""Two treatments of the same subjects, as in a crossover trial."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np

from ._compare import NO_TEST, Source
from ._errors import InputError
from ._groups import many
from .stat._answer import Answer


@dataclass(frozen=True)
class Paired:
    """Stands behind a row in ``Source.paired``, and compares inside the subjects."""

    source: Source
    asked: str
    """``"paired t test"``, ``"signed rank"`` or ``"mcnemar"``."""
    interval: str | None = None

    def difference(self, name: str, g: Any, ref: Any, level: float) -> Answer:
        if self.source.kind == "share":
            return self._of_answers(name, g, ref, level)
        from .stat.numbers import geometric_mean_ratio, t_test

        known: dict[str, Callable[..., Answer]] = {
            "difference": t_test, "mean ratio": geometric_mean_ratio
        }  # fmt: skip
        if name not in known:
            raise InputError(
                f"add_comparison(): a {name} of treatments that share subjects is not "
                'known. Write "difference (ci)" or "mean ratio (ci)".'
            )
        x, y, note = self._both(g, ref)
        if len(x) < 2:
            return Answer(name, math.nan, note=note)
        found = known[name](x, y, paired=True, confidence=level)
        return found.with_(note=note or found.note)

    def _of_answers(self, name: str, g: Any, ref: Any, level: float) -> Answer:
        if name != "difference":
            raise InputError(
                f"add_comparison(): a {name} of treatments that share subjects is not "
                'known. Write "difference (ci)".'
            )
        return self._mcnemar(g, ref, level)

    def _mcnemar(self, g: Any, ref: Any, level: float = 0.95) -> Answer:
        from .stat.shares import mcnemar

        x, y, note = self._both(g, ref)
        if not len(x):
            return Answer("difference", math.nan, p_value=math.nan, method=NO_TEST)
        table = [[int(((x == a) & (y == b)).sum()) for b in (1, 0)] for a in (1, 0)]
        found = mcnemar(table, confidence=level, interval=self.interval or "newcombe")
        return found.with_(note=note or found.note)

    def _all_values(self, g: Any, ref: Any) -> Answer:
        """One test for all values of a variable: McNemar for two, Bowker for more."""
        from .stat.shares import bowker, mcnemar

        x, y, note = self._both(g, ref)
        size = len(self.source.levels)
        table = np.zeros((size, size), int)
        np.add.at(table, (x.astype(int), y.astype(int)), 1)
        found = mcnemar(table) if size == 2 else bowker(table)
        return found.with_(note=note or found.note)

    def test(self, groups: Sequence[Any]) -> Answer:
        if self.source.kind == "table":
            return self._all_values(*groups)
        if self.source.kind == "share":
            return self._mcnemar(*groups)
        from .stat.numbers import t_test
        from .stat.ranks import signed_rank

        x, y, note = self._both(*groups)
        if len(x) < 2:
            return Answer("test", p_value=math.nan, method=NO_TEST, note=note)
        if self.asked == "signed rank":
            found = signed_rank(x, y)
        else:
            found = t_test(x, y, paired=True)
        return found.with_(note=note or found.note)

    def _both(self, g: Any, ref: Any) -> tuple[Any, Any, str | None]:
        """The values of the subjects who have both treatments."""
        units = self.source.units([g, ref])
        first, second = (
            dict(zip(units.subject[units.group == i].tolist(),
                     units.y[units.group == i].tolist(), strict=True))
            for i in (0, 1)
        )  # fmt: skip
        both = [who for who in first if who in second]
        lost = [who for who in {*first} ^ {*second}]
        missing = sum(bool(g.members[who] and ref.members[who]) for who in lost)
        parts = {
            "without a value in one of the two treatments": missing,
            "with one of the two treatments only": len(lost) - missing,
        }
        said = " and ".join(f"{many(n, 'subject')} {x}" for x, n in parts.items() if n)
        note = f"Excluded from the comparison: {said}."
        return (
            np.array([first[who] for who in both]),
            np.array([second[who] for who in both]), note if lost else None,
        )  # fmt: skip
