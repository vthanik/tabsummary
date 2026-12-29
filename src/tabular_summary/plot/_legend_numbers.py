"""``legend_numbers=``: what stands beside the names in a legend, and how it prints."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .._errors import InputError, nearest
from .._print import figures, rounded
from . import _axes
from ._base import Draft

_FIELD = re.compile(r"\{([^{}:]*)(?::([^{}]*))?\}")
_DIGITS = re.compile(r"\.(\d+)([fg])")


@dataclass(frozen=True)
class Column:
    """One number of each group."""

    head: str
    texts: Sequence[str]
    """What prints if the user says nothing, one text for each group."""
    fields: Sequence[Mapping[str, float | None]]
    """The numbers in it by name, for a text with braces."""
    places: int = 0


def counts(name: str, many: Iterable[int], head: str = "") -> Column:
    """Whole numbers. ``name`` is the word in braces."""
    many = [*many]
    return Column(head or name, [*map(str, many)], [{name: n} for n in many])


def estimates(
    name: str, head: str, texts: Sequence[str],
    found: Iterable[Sequence[float | None] | None], places: int,
) -> Column:  # fmt: skip
    """Numbers with their limits, ``None`` for what cannot be estimated."""
    names = (name, "low", "high")
    fields = [
        dict(zip(names, (None,) * 3 if f is None else f, strict=True)) for f in found
    ]
    return Column(head, texts, fields, places)


Known = Mapping[str, Sequence[Column]]
"""By its word, for most words one column. ``x_lines`` has one for each line."""


def beside_names(
    draft: Draft,
    said: Any,
    known: Known,
    needs: Mapping[str, str] | None = None,
    groups: int = 0,
) -> tuple[list[str], list[tuple[str, ...]]]:
    """The headings, and the cells of each group.

    ``said``: ``True``, ``False``, words, texts such as ``"{r:.3f} [{low:.3f}]"``, or a
    dictionary with the headings of the user. ``needs``: words that this figure does
    not have now, and what gives them. ``groups``: how many, if nothing is known now.
    """
    if known:
        groups = len(next(iter(known.values()))[0].texts)
    if said is False:
        return [], [()] * groups
    asked: list[tuple[str | None, Any]]
    if said is None or said is True:
        asked = [(None, word) for word in known]
    elif isinstance(said, Mapping):
        asked = [*said.items()]
    else:
        asked = [(None, one) for one in ([said] if isinstance(said, str) else said)]
    heads: list[str] = []
    columns: list[Sequence[str]] = []
    for head, what in asked:
        if not isinstance(what, str):
            raise InputError(f"legend_numbers=: write a text, not {what!r}.")
        found = _FIELD.findall(what)
        if not found:
            _check(what, known, needs or {})
            for one in known[what]:
                heads.append(_head(head, one, known[what], one.head))
                columns.append(one.texts)
            continue
        word = _owner(what, [name for name, _ in found], known, needs or {})
        for one in known[word]:
            # Without its limits, "r (95% CI)" is only "r".
            limits = "low" in one.fields[0] and "{low" in what
            own = one.head if limits else re.sub(r" \(.*CI\)$", "", one.head)
            heads.append(_head(head, one, known[word], own))
            columns.append(
                [_filled(draft, what, one, i, known) for i in range(len(one.texts))]
            )
    return heads, list(zip(*columns, strict=True)) if columns else [()] * groups


def prints(said: Any, word: str, *, limits: bool = False) -> bool:
    """Do the numbers of this word stand in the legend?

    A note about them is needed only then. ``limits``: does the interval stand there?
    """
    if said is None or isinstance(said, bool):
        return said is not False
    texts = [said] if isinstance(said, str) else said
    texts = texts.values() if isinstance(texts, Mapping) else texts
    field = "low" if limits else word
    return any(one == word or f"{{{field}" in one for one in texts)


def _head(said: str | None, one: Column, all_: Sequence[Column], own: str) -> str:
    if said is None:
        return own
    return said if len(all_) == 1 else f"{said} {one.head}"


def _check(word: str, known: Known, needs: Mapping[str, str]) -> None:
    if word in needs:
        raise InputError(f"legend_numbers=: {word!r} needs {needs[word]}.")
    if word not in known:
        raise InputError(
            f"legend_numbers=: {word!r} is not known here. "
            + nearest(word, [*known, *needs], "Write")
        )


def _owner(
    what: str, names: Sequence[str], known: Known, needs: Mapping[str, str]
) -> str:
    """The word whose numbers stand in this text. Limits belong to it too.

    Where ``low`` and ``high`` are words, as in `shift`, they are no limits.
    """
    limits = {"low", "high"} - {*known, *needs}
    fields = {word: {*columns[0].fields[0]} for word, columns in known.items()}
    first = next((n for n in names if n not in limits), names[0])
    owner = next((word for word, own in fields.items() if first in own), None)
    if owner is None:
        _check(first, {w: () for own in fields.values() for w in own}, needs)
    assert owner is not None
    alone = {w for own in fields.values() for w in own} - limits
    for name in names:
        if name not in fields[owner] | alone:
            _check(name, {w: () for w in sorted(fields[owner] | alone)}, needs)
    return owner


def _filled(draft: Draft, what: str, column: Column, i: int, known: Known) -> str:
    """The text of one group. ``NE`` if none of its numbers could be estimated."""
    made: list[str] = []

    def one(found: re.Match[str]) -> str:
        name, digits = found[1], found[2]
        home = column
        if name not in home.fields[i]:
            home = next(c[0] for c in known.values() if name in c[0].fields[i])
        value = home.fields[i][name]
        made.append("NE" if value is None or value != value else "")
        if made[-1]:
            return "NE"
        assert value is not None
        if digits is None:
            return _axes.signed(rounded(value, home.places))
        if not (kind := _DIGITS.fullmatch(digits)):
            raise InputError(
                f"legend_numbers=: write the digits of {name!r} as "
                f"{{{name}:.2f}} or {{{name}:.3g}}, not {digits!r}."
            )
        many = int(kind[1])
        text = rounded(value, many) if kind[2] == "f" else figures(value, max(many, 1))
        return _axes.signed(text)

    text = _FIELD.sub(one, what)
    return "NE" if all(made) else draft.local(text)
