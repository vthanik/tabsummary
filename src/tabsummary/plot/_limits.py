"""The limits of normal: ``low=`` and ``high=``, one line for each panel."""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from functools import partial
from typing import Any

import numpy as np

from .._data import Data, Floats
from .._errors import InputError
from . import _axes
from ._spec import OfPanels, PartNote, Ref
from ._visits import Visits

NAMES = {"low": "lower", "high": "upper"}
ARTICLES = {"low": "a lower", "high": "an upper"}


@dataclass(frozen=True)
class Limits:
    """The lines at the limits, and what they mean."""

    refs: tuple[Ref, ...] = ()
    notes: tuple[PartNote, ...] = ()
    of_panels: tuple[OfPanels, ...] = ()
    """The notes that name panels, for a picture with some of them."""

    @property
    def parts(self) -> dict[str, bool]:
        return {"reflines": True} if self.refs else {}


def limit(data: Data, which: str, said: Any) -> Floats:
    """The limit for each row, from a variable or a number. ``nan`` if there is none."""
    if said is None:
        return np.full(data.count, np.nan)
    if isinstance(said, str):
        return data.finite(data.need(said, f"{which}="), f"{which}=")
    if isinstance(said, bool) or not isinstance(said, int | float):
        raise InputError(f"{which}=: write a variable or a number, not {said!r}.")
    return np.full(data.count, float(said))


def limits_of(seen: Visits, note: Callable[[str], None], **said: Any) -> Limits:
    """One lower and one upper line in each panel, for the values that it shows."""
    asked = {which: value for which, value in said.items() if value is not None}
    about: list[OfPanels] = []
    found = {which: _by_panel(seen, which, v, about) for which, v in asked.items()}
    _check_order(**found)
    refs = [
        Ref("y", (found[which][panel],), panel=panel, key=f"reflines-{which}",
            own={"linestyle": "dashed"})
        for panel in seen.panels for which in found if panel in found[which]
    ]  # fmt: skip
    for one in about:
        note(one.text)
    if len(seen.panels) > 1:
        lines = [_kinds(found, seen.panels)]
        about.append(OfPanels(lines[0], partial(_kinds, found)))
    else:
        lines = _with_numbers(found)
    notes = (PartNote("reflines", text, word="linestyle") for text in lines if text)
    return Limits(tuple(refs), tuple(notes), tuple(about))


def _check_order(
    low: Mapping[str, float] | None = None, high: Mapping[str, float] | None = None
) -> None:
    for panel, least in (low or {}).items():
        if (most := (high or {}).get(panel, least)) < least:
            a, b = map(_axes.plain_text, (least, most))
            raise InputError(
                f"low= and high=: the lower limit {a} is above the upper limit "
                f"{b}{_in_panel(panel)}. Are the two exchanged?"
            )


def _in_panel(panel: str) -> str:
    return f" in the panel {panel!r}" if panel else ""


def _by_panel(
    seen: Visits, which: str, said: Any, about: list[OfPanels]
) -> dict[str, float]:
    """The limit of each panel. ``about`` gets the notes on values that have none."""
    values = limit(seen.asked.data, which, said)
    out, none, some = dict[str, float](), dict[str, str](), dict[str, str]()
    for panel in seen.panels:
        rows = [c.rows for c in seen.of(panel) if len(c.rows)]
        shown = values[np.unique(np.concatenate(rows))] if rows else values[:0]
        here = np.unique(shown[~np.isnan(shown)])
        if len(here) > 1:
            first = ", ".join(map(_axes.plain_text, here[:5]))
            first += ", ..." if len(here) > 5 else ""
            raise InputError(
                f"{which}=: {said} holds {len(here)} different limits"
                f"{_in_panel(panel)} ({first}), "
                "and one line would be wrong for some of the values. Show fewer rows "
                "with where=, or a plot for each limit with panels= or pages=."
            )
        if len(here):
            out[panel] = float(here[0])
            if gone := int(np.isnan(shown).sum()):
                share = f"{gone} of {len(shown)} values"
                some[panel] = f"{share} ({panel})" if panel else share
        elif rows:
            none[panel] = panel
    if none:
        colon = ": " if any(none) else ""
        head = f"No {NAMES[which]} limit of normal in the data{colon}"
        about.append(_listing(head, none))
    if some:
        what = f"{ARTICLES[which]} limit of normal"
        about.append(_listing(f"Without {what} in the data: ", some))
    return out


def _listing(head: str, found: Mapping[str, str]) -> OfPanels:
    return OfPanels(_listed(head, found, found), partial(_listed, head, found))


def _listed(head: str, found: Mapping[str, str], names: Collection[str]) -> str:
    """``"Without a limit: 3 of 9 values (ALT), 2 of 9 values (AST)."``, or nothing."""
    here = [text for panel, text in found.items() if panel in names]
    return f"{head}{', '.join(here)}." if here else ""


def _kinds(found: Mapping[str, Mapping[str, float]], names: Collection[str]) -> str:
    """What the lines in these panels are, each with a number of its own."""
    some = [NAMES[which] for which, at in found.items() if {*at} & {*names}]
    line = "Dashed lines" if len(some) > 1 else "Dashed line"
    return f"{line} = {' and '.join(some)} limit of normal." if some else ""


def _with_numbers(found: Mapping[str, Mapping[str, float]]) -> list[str]:
    """The same for the lines of one plot."""
    return [
        f"Dashed line = {NAMES[which]} limit of normal ({_axes.plain_text(value)})."
        for which, at in found.items() for value in at.values()
    ]  # fmt: skip
