"""``safety.plot.waterfall(...)``: the figures of the subjects that were said once."""

from __future__ import annotations

import functools
import inspect
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from .._errors import nearest

if TYPE_CHECKING:
    from .._subject_data import SubjectData
    from .figure import Figure


class SubjectPlots:
    """Every figure of `ts.plot`. Subjects, groups and labels are known already."""

    def __init__(self, subjects: SubjectData) -> None:
        self._subjects = subjects

    def __getattr__(self, name: str) -> Callable[..., Figure]:
        """The function of `ts.plot` with this name, with these subjects."""
        known = _figures()
        if name not in known:
            if name.startswith("_"):
                raise AttributeError(name)
            raise AttributeError(
                f"There is no figure {name!r}. {nearest(name, list(known), 'Write')}"
            )
        function, subjects = known[name], self._subjects

        @functools.wraps(function)
        def call(*args: Any, **words: Any) -> Figure:
            return function(*args, **{"subject_data": subjects, **words})

        whole = inspect.signature(function)
        rest = [p for k, p in whole.parameters.items() if k != "subject_data"]
        call.__signature__ = whole.replace(parameters=rest)  # type: ignore[attr-defined]
        return call

    def __dir__(self) -> list[str]:
        return [*super().__dir__(), *_figures()]

    def __repr__(self) -> str:
        return "Figures: " + ", ".join(sorted(_figures()))


def _figures() -> dict[str, Callable[..., Figure]]:
    """The figures that count subjects. One of plain numbers has no `subject_data`."""
    from tabsummary import plot

    found: dict[str, Callable[..., Figure]] = {}
    for name in plot.__all__:
        one = getattr(plot, name)
        if (
            inspect.isfunction(one)
            and "subject_data" in inspect.signature(one).parameters
        ):
            found[name] = one
    return found
