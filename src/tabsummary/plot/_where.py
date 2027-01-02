"""``where=``: a value that never occurs in the data is a typing mistake."""

from __future__ import annotations

import re
import warnings
from collections.abc import Iterator, Mapping, Sequence
from typing import Any

from .._data import Data, is_frame, plain, text_of


def check_where(words: Mapping[str, Any]) -> list[str]:
    """Stop at a value that nobody has, unless ``levels=`` names it.

    It looks at the whole table, once for each call. A page or a group that lacks the
    value is no mistake. It returns the warnings that the figure need not give, as
    patterns: the user knows that nobody has these values.
    """
    from .._subject_data import SubjectData

    study: Any = words.get("subject_data")
    if isinstance(study, SubjectData):
        study = study._data
    levels = {name: _named(one) for name, one in levels_said(words).items()}
    native = [one for one in (words.get("data"), study) if is_frame(one)]
    known: list[Data] = []
    known_well: list[str] = []
    for word, table, rows in _conditions(words):
        if table is None and not known:
            known = [Data(one) for one in native]
        for name, want in rows.items():
            tables = known if table is None else [Data(table)]
            having = [one for one in tables if name in one.names]
            if not having:
                continue  # the figure itself says that there is no such column
            one, *others = having  # a subject may have the value, and no record it
            there = {text_of(v) for other in others for v in other.codes(name)[1]}
            one.strict = {**levels, name: levels.get(name, set()) | there}
            with warnings.catch_warnings(record=True) as seen:
                warnings.simplefilter("always")
                one.where({name: want}, word)
                one.strict = None
                one.where({name: want}, word)
            for text in (str(warning.message) for warning in seen):
                if found := re.search(r": (.+ never holds .+?), so ", text):
                    known_well.append(".*" + re.escape(found[1]))
    return known_well


def levels_said(words: Mapping[str, Any]) -> dict[str, Any]:
    """``levels=`` of a call, and those of its ``ts.subject_data``."""
    options = getattr(words.get("subject_data"), "_options", {})
    return {**(options.get("levels") or {}), **_mapping(words.get("levels"))}


def total_said(words: Mapping[str, Any]) -> dict[str, str]:
    """The variable of the groups, and the name of all of them: ``{"arm": "Total"}``.

    On ``pages=`` with the groups, all together have a page and are no group.
    """
    total, by, pages = (words.get(k) for k in ("total", "by", "pages"))
    by = by or getattr(words.get("subject_data"), "_options", {}).get("by") or ()
    by, pages = ([v] if isinstance(v, str) else [*(v or ())] for v in (by, pages))
    if not total or not by or {*by} & {*pages}:
        return {}
    return {by[0]: "Total" if total is True else str(total)}


def id_said(words: Mapping[str, Any]) -> str | None:
    """The variable that identifies the subject, of a call or its study."""
    known = getattr(words.get("subject_data"), "_options", {}).get("id")
    return None if (id := words.get("id") or known) is None else str(id)


def _conditions(
    words: Mapping[str, Any], above: str = ""
) -> Iterator[tuple[str, Any, Mapping[str, Any]]]:
    """The word, its own table, and the conditions, also those inside a part."""
    for name, value in words.items():
        if name == "where" and isinstance(value, Mapping):
            own = words.get("data") if above else None
            yield above or "where=", own if is_frame(own) else None, value
        elif isinstance(value, Mapping) and name not in ("levels", "labels", "data"):
            yield from _conditions(value, above or f"{name}=")


def _mapping(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _named(levels: Any) -> set[str]:
    """The values that ``levels=`` names for a variable. Nobody needs to have them."""
    many = [*levels.values()] if isinstance(levels, Mapping) else levels
    out: set[str] = set()
    for one in many if isinstance(many, Sequence) and not isinstance(many, str) else ():
        if isinstance(one, Mapping):  # a class behind the values of a list
            out |= _named(one)
            continue
        own = one if isinstance(one, list | tuple | set | frozenset) else [one]
        out |= {text_of(plain(v)) for v in own}
    return out
