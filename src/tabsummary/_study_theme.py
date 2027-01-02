"""The theme of a study: its names are checked where it is given, once for all tables.

A theme skips what a table does not have, so a misspelled name would never stop there.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping
from typing import Any

from tabreport._conditions import USUAL, misspelled
from tabreport._theme import Theme, for_study

from ._errors import InputError, nearest, warn
from ._words import NAMES, OTHER, Pattern, Slot, by_keyword, is_statistic, read

_NO_STATISTIC = ("format", "rows", "columns")
"""The words of ``.precision()`` that name no statistic."""


def checked(
    theme: Any, own: Iterable[Pattern], groups: Collection[str],
    variables: Collection[str],
) -> Theme:  # fmt: skip
    """``own``: the statistics that the study says. ``groups``: its treatments."""
    out = for_study(theme)
    labels = {one.label().lower() for one in own}
    for name, _, words in out.steps:
        if name == "precision":
            _check_no_variable(words, variables)
            _check({by_keyword(x) for x in words if x not in _NO_STATISTIC}, labels)
        elif name == "cells" and isinstance(when := words.get("when"), Mapping):
            _check(when, labels)
        elif name == "stat_labels":
            for text in words.get("names", ()):
                _check_cell(text, labels)
        elif name == "replace_text":
            _check_groups(words.get("changes", ()), groups)
    return out


def _check_no_variable(words: Mapping[str, Any], variables: Collection[str]) -> None:
    for name in words:
        if name in variables and not is_statistic(by_keyword(name)):
            raise InputError(
                f"theme(): {name!r} is a variable, and a theme has decimals for "
                'statistics only, such as mean=".1f". Write it in the table: '
                f'.precision("{words[name]}", rows="{name}").'
            )


def _check(names: Iterable[str], own: Collection[str]) -> None:
    for name in names:
        base = Slot(name).base
        known = is_statistic(base) or base in OTHER or base in USUAL
        if not known and name.lower() not in own:
            raise InputError(
                f"theme(): there is no statistic {name!r}. "
                + nearest(name, [*NAMES, *own], "Some of them are")
                + " One of your own belongs into a step of its table, not into the "
                "theme."
            )


def _check_cell(text: str, own: Collection[str]) -> None:
    """A key of ``.stat_labels()``: "mean (ci)", or as it prints, "Mean (95% CI)"."""
    if text.strip().lower() in own:
        return
    try:
        read(re.sub(r"\d+(\.\d+)?% CI\b", "ci", text, flags=re.IGNORECASE))
    except InputError as error:
        raise InputError(f"theme(): {str(error).replace('stats=', 'stat_labels')}"
                         ) from None  # fmt: skip


def _check_groups(texts: Collection[str], groups: Collection[str]) -> None:
    """"Placbo" is a mistake. "Drug 5 mg" is another treatment than "Drug 50 mg".

    "PLACEBO" can be a text of another table, so nothing stops.
    """
    capitals = {one.lower(): one for one in groups}
    for text in texts:
        if text not in groups and (ours := capitals.get(text.lower())):
            if ours not in texts:
                warn(
                    f"theme(): replace_text() names {text!r}, and the treatment is "
                    f"{ours!r}. Write {ours!r} to change the treatment. {text!r} "
                    "changes only a text that is written like this."
                )
            continue
        alike = [x for x in groups if re.findall(r"\d+", x) == re.findall(r"\d+", text)]
        if text not in groups and misspelled(text, alike):
            raise InputError(
                f"theme(): replace_text() names {text!r}, and there is no such "
                "treatment. "
                + nearest(text, groups, "The treatments are")
            )
