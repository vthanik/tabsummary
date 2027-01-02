"""The words with which a step leaves the data and the rules of its table.

``where=``, ``data=``, ``id=``, ``row_groups=`` and ``per_subject=`` hold for the step
in which they stand. Steps with the same words read the data once.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from ._data import Data
from ._errors import InputError, need_dictionary
from ._package_words import Word

EACH = "each"


@dataclass(frozen=True, eq=False)
class Own:
    """What a step says itself. None: it is as in the table."""

    data: Any = None
    id: str | Word | None = None
    where: Mapping[str, Any] | None = None
    """Only if it chooses the records before the step looks at them: for the events of
    ``id=``, the values of ``row_groups=``, a survival curve and a model. Else it is a
    condition of the rows."""
    row_groups: Any = None
    per_subject: Mapping[str, Any] | None = None

    def __post_init__(self) -> None:
        need_dictionary(self.per_subject, "per_subject=", '{"grade": "highest"}')

    def has_records_of(self, other: Own) -> bool:
        """Do both steps use the same records? ``row_groups=`` only divides them."""
        return self.data is other.data and all(
            equal(getattr(self, word) or None, getattr(other, word) or None)
            for word in ("id", "where", "per_subject")
        )


def equal(one: Any, other: Any) -> bool:
    """Surely the same, also if a condition holds a function or a list of a library."""
    if one is other:
        return True
    try:
        return bool(one == other) and repr(one) == repr(other)
    except (TypeError, ValueError):  # two arrays have no single answer
        return False


def check_filter(
    step: str, data: Data, where: Any, rules: Mapping[str, Any] | None
) -> None:
    """Other data start without the filter of the table. Is that what was meant?"""
    both = [name for name in rules or {} if name in data.names]
    if where is not None or not both:
        return
    name = both[0]
    assert rules is not None
    raise InputError(
        f"{step}(): the table has the filter {name}, and the data of this step have "
        "the variable too, but data= starts without a filter. Write where="
        f'{{"{name}": {_quoted(rules[name])}}} to use it here, or where={{}} to count '
        "all."
    )


def _quoted(value: Any) -> str:
    return f'"{value}"' if isinstance(value, str) else repr(value)


def rules_of(
    table: Mapping[str, Any] | None, own: Own, data: Data | None
) -> dict[str, Any] | None:
    """``per_subject=`` of the step, and what stays of that of the table.

    Only one variable can choose the record of a subject. So if the step chooses by
    another variable, the choice of the table does not hold here.
    """
    kept, said = dict(table or {}), dict(own.per_subject or {})
    if own.data is not None and data is not None:
        kept = {k: v for k, v in kept.items() if k in data.names}
    if any(not _is_each(v) for v in said.values()):
        kept = {k: v for k, v in kept.items() if _is_each(v)}
    return {**kept, **said} or None


def _is_each(value: Any) -> bool:
    return isinstance(value, str) and value == EACH
