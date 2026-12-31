"""The brackets above two compared groups: who stands where, and what is printed."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from itertools import combinations
from typing import Any

from .._errors import InputError, nearest
from ._layout import Layout
from ._spec import Bracket, Panel, Spec

WHERE = "add_bracket()"


def pairs_of(compare: Any, names: Sequence[str]) -> list[tuple[str, str]]:
    """Which groups ``compare=`` puts beside each other, the reference first."""
    if compare is True:
        compare = names[0]
    if compare == "all pairs":
        return [*combinations(names, 2)]
    if compare in names:
        return [(compare, v) for v in names if v != compare]
    raise InputError(
        f"compare=: there is no group {compare!r}. "
        + nearest(compare, [*names, "all pairs"], "Write")
    )


def brackets(
    spec: Spec, layout: Layout, first: str, second: str, text: str, x: Any,
    panel: str | None,
) -> tuple[Spec, str]:  # fmt: skip
    """The figure with one more comparison, and the name of its looks."""
    names = spec.panels[0].x.names if spec.panels else ()
    if any(p.y.kind == "names" for p in spec.panels):
        raise InputError(
            f"{WHERE}: a bracket stands above upright bars. Write horizontal=False."
        )
    grouped = bool(spec.beside)
    known = [*spec.beside] if grouped else [*names]
    if not known:
        raise InputError(
            f"{WHERE}: the groups of this figure do not stand side by side."
        )
    for one in (first, second):
        if one not in known:
            raise InputError(
                f"{WHERE}: there is no {one!r}. " + nearest(one, known, "There are")
            )
    if first == second:
        raise InputError(f"{WHERE}: name two different groups, not {first!r} twice.")
    if x is not None and not grouped:
        raise InputError(f"{WHERE}: x= is for a figure with by= and x=.")
    key = f"brackets-{len(spec.brackets)}"
    pair = {first, second}
    rows = [r for r in spec.statistics if {r.get("group"), r.get("versus")} == pair]
    new, methods, more = [], [], []
    for p in spec.panels:
        if panel not in (None, p.name):
            continue
        here = [r for r in rows if r.get("panel", "") == p.name]
        for place, found in _places(p, here, x, grouped, layout):
            words = {str(r["statistic"]): r for r in found}
            said = _filled(text, words)
            if said is None:
                continue
            ends = [
                (place, spec.beside[one]) if grouped else (float(names.index(one)), 0.0)
                for one in (first, second)
            ]
            new.append(Bracket(p.name, (ends[0], ends[1]), said, key))
            printed = [w for k, w in words.items() if f"{{{k}}}" in text]
            methods += [w["method"] for w in printed]
            more += [w["note"] for w in printed if w.get("note")]
    if not new:
        word = (re.findall(r"{([^{}]+)}", text) or [""])[0]
        raise InputError(
            f"{WHERE}: write x=, the place on the x axis."
            if not word
            else f"{WHERE}: {first!r} and {second!r} were not compared, so there is no "
            f"{{{word}}}. Write compare={first!r} in {spec.name}(...), or your own "
            'text such as text="p = 0.03".'
        )
    notes = [*spec.notes]
    for method in dict.fromkeys(m for m in methods if m):
        if (note := f"p-value: {method}.") not in notes:
            notes.append(note)
    notes += [note for note in dict.fromkeys(more) if note not in notes]
    out = replace(spec, brackets=(*spec.brackets, *new))
    many = "The p-values are not adjusted for multiple comparisons."
    if methods and len(out.brackets) > 1 and many not in notes:
        notes.append(many)
    return replace(out, notes=tuple(notes)), key


def _places(
    panel: Panel, rows: list[Mapping[str, Any]], x: Any, grouped: bool, layout: Layout
) -> list[tuple[float, list[Mapping[str, Any]]]]:
    """Where the two were compared, with the statistics of each place."""
    if not grouped:
        return [(0.0, rows)]
    by_place: dict[float, list[Mapping[str, Any]]] = {}
    for r in rows:
        at = r["x"] if "x" in r else r["name"]
        if panel.x.kind != "date" or not isinstance(at, float):
            at = layout.place("x", panel.x, at)
        by_place.setdefault(at, []).append(r)
    if x is None:
        return [*by_place.items()]
    at = layout.place("x", panel.x, x)
    return [(at, by_place.get(at, []))]


def _filled(text: str, rows: Mapping[str, Mapping[str, Any]]) -> str | None:
    """``p = {p}`` with its number. Nothing, if this was not calculated here."""
    for word in re.findall(r"{([^{}]+)}", text):
        if word not in rows or rows[word]["text"] is None:
            return None
        text = text.replace(f"{{{word}}}", str(rows[word]["text"]))
    return re.sub(r"= ?([<>]) ?", r"\1 ", text)
