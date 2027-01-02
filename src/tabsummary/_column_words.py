"""``.column_labels({"difference (ci)": "Difference (95% CI)"})``.

The word of a step names the columns that it made, in every step with columns.
`tabreport` knows a column by its printed label only. A text of the user comes first: a
treatment that is called "difference (ci)" is meant before the word.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from typing import Any

from ._board import Column
from ._errors import InputError, nearest

JOIN = " > "
COLUMNS = ("columns", "repeat_columns")
"""The words of a step that name columns."""
_LEVEL = re.compile(r"\b\d+(\.\d+)?% ")
Step = tuple[str, tuple[Any, ...], dict[str, Any]]
Made = Mapping[str, Sequence[tuple[str, str]]]
"""The name of each column that a word made, and the treatments above its label."""


def _parts(column: Column) -> tuple[str, ...]:
    return tuple(filter(None, column.path or (*column.spanners, column.label)))


def name_of(column: Column) -> str:
    """``"Drug > Grade 1"``: all labels of a column, from the top down."""
    return JOIN.join(_parts(column))


def _made(columns: Sequence[Column], names: Sequence[str]) -> Made:
    made: dict[str, list[tuple[str, str]]] = {}
    for name, column in zip(names, columns, strict=True):
        for word in dict.fromkeys(column.said):
            made.setdefault(word, []).append((name, column.whom))
    of_user = {x for one in columns for x in _parts(one) if x not in one.said}
    return {word: own for word, own in made.items() if word not in of_user}


def with_names(
    steps: Iterable[Any], columns: Sequence[Column], names: Sequence[str] = ()
) -> list[Step]:
    """The steps of the user with the name of each column in place of its word."""
    names = names or [*map(name_of, columns)]
    made = _made(columns, names)
    out: list[Step] = []
    for name, args, words in steps:
        words = {
            k: _each(v, made) if k in COLUMNS else v for k, v in words.items()
        }  # fmt: skip
        if name != "column_labels":
            out.append((name, args, words))
            continue
        said = args[0] if args else words.get("labels")
        above = _above(said, columns, names, made)
        rest = _named(said, made)
        if above:
            rest = {k: v for k, v in rest.items() if k not in above}
        if args:
            args = (rest, *args[1:])
        elif "labels" in words:
            words = {**words, "labels": rest}
        if rest or not above or len(words) > ("labels" in words):
            out.append((name, args, words))
        out += [(name, (one,), {}) for one in above.values()]
    return out


def _each(said: Any, made: Made) -> Any:
    """``["difference (ci)", "High"]`` with the names of the columns."""
    if not isinstance(said, str | list | tuple):
        return said
    given = [said] if isinstance(said, str) else said
    if not any(isinstance(one, str) and one in made for one in given):
        return said
    return [n for one in given for n, _ in made.get(one, [(one, "")])]


def _named(said: Any, made: Made) -> Any:
    """``{"difference (ci)": "Difference"}`` with the names of the columns."""
    if isinstance(said, list | tuple):  # {"Results": ["difference (ci)", "p-value"]}
        return _each(said, made)
    if not isinstance(said, Mapping):
        return said
    out: dict[str, Any] = {}
    for key, new in said.items():
        if key not in made or not isinstance(new, str):
            out[key] = _named(new, made)
            continue
        # Several treatments keep their names, and the text stands below them.
        several = len({whom for _, whom in made[key]}) > 1
        for name, whom in made[key]:
            if name == key or name not in said:
                out[name] = "\n".join(filter(None, (whom if several else "", new)))
    return out


def _above(
    said: Any, columns: Sequence[Column], names: Sequence[str], made: Made
) -> dict[str, dict[str, Any]]:
    """``{"Crude": "Unadjusted"}``: the new label over all columns below "Crude"."""
    out: dict[str, dict[str, Any]] = {}
    for key, new in said.items() if isinstance(said, Mapping) else ():
        if not isinstance(new, str) or key in names or key in made:
            continue
        for name, column in zip(names, columns, strict=True):
            *over, _ = _parts(column) or ("",)
            if key not in over:
                continue
            here = out.setdefault(key, {})
            *first, last = [new if one == key else one for one in over]
            for one in first:
                here = here.setdefault(one, {})
            here.setdefault(last, []).append(name)
    return out


def new_labels(steps: Iterable[Any]) -> Iterator[tuple[str, str]]:
    """Each new label that the user wrote for one column or one label above others."""
    for name, args, words in steps:
        said = args[0] if args else words.get("labels")
        if name == "column_labels" and isinstance(said, Mapping):
            yield from ((k, v) for k, v in said.items() if isinstance(v, str))


def check_names(
    steps: Iterable[Step], columns: Sequence[Column], names: Sequence[str],
    known: Collection[str],
) -> None:  # fmt: skip
    """Stop at a name without a column, and show the word that works.

    ``known``: all columns of the data frame, also those that the user never sees.
    """
    made = _made(columns, names)
    offered = [*made, *(n for n, c in zip(names, columns, strict=True) if not c.said)]
    offered = [*dict.fromkeys(offered)]
    alike = {_LEVEL.sub("", word): word for word in made}
    steps = [*steps]
    new = {text for _, text in new_labels(steps)}
    for step, args, words in steps:
        if step == "column_labels":
            for name in _keys(args[0] if args else words.get("labels")):
                if name not in known:
                    raise InputError(
                        f"column_labels(): there is no column {name!r}. "
                        + nearest(name, offered)
                    )
        for given in (words.get(word) for word in COLUMNS):
            for name in [given] if isinstance(given, str) else given or ():
                word = alike.get(_LEVEL.sub("", str(name)), name)
                if word != name and name not in {*known, *new}:
                    raise InputError(
                        f"{step}(): there is no column {name!r}. Did you mean {word!r}?"
                    )


def _keys(said: Any) -> Iterator[Any]:
    """The names of columns in ``{"Results": ["a", "b"], "High": "High dose"}``."""
    for key, new in said.items() if isinstance(said, Mapping) else ():
        if isinstance(new, Mapping):
            yield from _keys(new)
        else:
            yield from new if isinstance(new, list | tuple) else (key,)
