"""``safety.listing()``: the records themselves, one line each. Nothing is counted."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

import narwhals.stable.v2 as nw
import numpy as np
import tabreport as tr

from ._cells import Records
from ._data import Data, text_of
from ._errors import InputError, need_dictionary
from ._explain import in_words
from ._groups import many

if TYPE_CHECKING:
    from ._subject_data import SubjectData


def listing(
    study: SubjectData, data: Any, places: Mapping[str, Any], where: Any,
    levels: Any, labels: Any,
) -> tr.Report:  # fmt: skip
    """``places``: ``columns=``, ``sections=`` and ``pages=`` with their names."""
    own = study._options
    need_dictionary(levels, "levels=", '{"sex": {"Women": "F", "Men": "M"}}')
    need_dictionary(labels, "labels=", '{"age": "Age (years)"}')
    records = Records(
        study._people, None if data is None else Data(data), also=where,
        levels=levels, usual=own["levels"], crossover=bool(own.get("crossover")),
        labels={**(own["labels"] or {}), **(labels or {})},
    )  # fmt: skip
    columns, sections, pages = (_places(places, word) for word in places)
    _check_places(places)
    first = [name for one in (*pages, *sections) for name in one]
    names = [*first, *(name for one in columns for name in one)]
    together = {"/".join(one): one for one in (*sections, *columns) if len(one) > 1}
    tall = any(len(one) > 1 for one in columns)
    for name in names:
        records.codes(name, next(f"{w}=" for w in places if name in _names(places, w)))
    data = _printed(records, names, first)
    theme = study._study_theme
    return tr.Report(_Listing({
        "data": data, "joined": together,
        "sections": ["/".join(one) for one in sections],
        "pages": ["/".join(one) for one in pages],
        # Records of several lines stand apart, as the sections do.
        "empty_lines": dict.fromkeys(range(1, len(data)), True) if tall else {},
        "labels": {name: records.label(name) for name in names},
        "own_steps": [("section_labels", (), {"own_column": True})] * bool(sections),
        "steps": [("theme", (), {"theme": theme})] * (theme is not None)
        + [("add_footnote", (one,), {}) for one in _left_out(records, where)],
    }))  # fmt: skip


def _left_out(records: Records, where: Mapping[str, Any] | None) -> list[str]:
    """Chosen records of subjects that ``where=`` of the subject data leaves out."""
    lost, people = records.subject < 0, records.people
    if not lost.any() or people.table.before is None:
        return []
    for name, want in (where or {}).items():
        rule = {name: want}
        if records.origin(name) is records.data:
            lost &= records.data.where(rule, "where=")
            continue
        everybody, id = people.everybody, str(people.id)
        rows, ids = everybody.codes(id)
        chosen = {ids[i] for i in rows[everybody.where(rule, "where=")]}
        rows, ids = records.data.codes(id)
        lost &= np.array([one in chosen for one in ids])[rows]
    if not (count := int(lost.sum())):
        return []
    said = "; ".join(in_words(people.table.before[1], records))
    return [
        f"Only subjects with {said}. {many(count, 'record')} of other subjects "
        f"{'is' if count == 1 else 'are'} not shown."
    ]


@dataclass(frozen=True, eq=False)
class _Listing:
    """What tabreport reads, for what a step changes only if it is there."""

    told: dict[str, Any]

    def __tabreport__(self) -> dict[str, Any]:
        return self.told


def _places(places: Mapping[str, Any], word: str) -> list[tuple[str, ...]]:
    """The variables of each column. A list in the list is one column."""
    said = places[word]
    if said is None and word != "columns":
        return []
    names = [said] if isinstance(said, str) else said
    if isinstance(names, Mapping):
        raise InputError(
            f"{word}=: write a list of names. Their texts stand in labels=, "
            f"labels={dict(names)!r}."
        )
    if not isinstance(names, Sequence) or not names:
        raise InputError(
            "columns=: write the columns that print, from left to right, such as "
            'columns=["id", "term"].'
        )
    out = [one if isinstance(one, list | tuple) else (one,) for one in names]
    for one in out:
        if not one:
            raise InputError(f"{word}=: an empty list names no variable.")
        if any(isinstance(name, list | tuple | Mapping) for name in one):
            raise InputError(
                f"{word}=: a list in the list holds the names of one column, such as "
                f'["sex", "age"], not {one!r}.'
            )
        if word == "pages" and len(one) > 1:
            raise InputError(
                "pages=: a page prints its names on one line, so the inner list "
                f"changes nothing. Write pages={[*one]!r}."
            )
    return [tuple(one) for one in out]


def _names(places: Mapping[str, Any], word: str) -> list[str]:
    return [name for one in _places(places, word) for name in one]


def _check_places(places: Mapping[str, Any]) -> None:
    seen: dict[Any, str] = {}
    for word in places:
        for name in _names(places, word):
            if seen.get(name) == word:
                raise InputError(f"{word}=: {name!r} is listed twice.")
            if name in seen:
                raise InputError(
                    f"{word}=: {name!r} stands in {seen[name]}= already. A section has "
                    "a column of its own, so write the name in one place."
                )
            seen[name] = word


def _printed(records: Records, names: Sequence[str], first: Sequence[str]) -> Any:
    """The chosen records, by the ``first`` columns, then in the order of the data."""
    at = np.flatnonzero(records.kept)
    for name in reversed(first):
        at = at[np.argsort(_order(records, name)[at], kind="stable")]
    known = np.cumsum(records.subject >= 0) - 1
    frame = nw.from_native(records.with_subjects(), eager_only=True)
    frame = frame[known[at].tolist()].select(names)
    frame = frame.with_columns(*_without_noise(frame))
    own = nw.get_native_namespace(frame)
    words = {name: _words(records, name) for name in names
             if isinstance(records.levels.get(name), Mapping)}  # fmt: skip
    return frame.with_columns(
        *(nw.new_series(k, [texts[i] for i in at], nw.String(), backend=own)
          for k, texts in words.items())
    ).to_native()  # fmt: skip


def _without_noise(frame: Any) -> Iterator[Any]:
    """0.1, where the computer holds 0.10000000000002274 for 150.3 - 150.2."""
    for name, kind in frame.schema.items():
        if not kind.is_float():
            continue
        x = frame[name].cast(nw.Float64()).to_numpy()
        x = np.abs(x[np.isfinite(x)])
        noise = np.maximum(1e-12 * x, 1e-15 * x.max(initial=0))
        for places in range(16):
            if (np.abs(x - x.round(places)) <= noise).all():
                yield nw.col(name).round(places) + 0.0  # never -0.0
                break


def _order(records: Records, name: str) -> Any:
    """The place of each record by its value. One without a value comes last."""
    levels = records.levels_of(name)
    out = np.full(records.data.count, len(levels))
    for i, one in reversed([*enumerate(levels)]):
        out[one.mask] = i
    return out


def _words(records: Records, name: str) -> list[str | None]:
    """The texts of ``levels=``. A value without one prints as it is."""
    codes, values = records.codes(name)
    out = [None if code < 0 else text_of(values[code]) for code in codes]
    for one in reversed(records.levels_of(name)):
        for i in np.flatnonzero(one.mask):
            out[i] = one.label
    return out
