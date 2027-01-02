"""The brackets at two compared groups: who stands where, and what is printed."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from .._data import text_of
from .._errors import InputError, nearest
from ._comparison import Comparable, P
from ._layout import Layout
from ._pages import filled
from ._parts import Looks
from ._spec import Bracket, Panel, Spec

WHERE = "add_bracket()"


class NotComparedError(InputError):
    """These two have no number there. Elsewhere, or for two others, there can be one.

    ``note``: they were compared, and it cannot be estimated.
    """

    def __init__(self, text: str, note: str = "") -> None:
        super().__init__(text)
        self.note = note


def on_every_page(
    spec: Spec, looks: Looks, wide: float, rest: bool, *said: Any
) -> tuple[Spec, str]:  # fmt: skip
    """The figure with one more bracket on each page, and the name of their looks.

    A page where the two were not compared has none. If no page has one, it is an error.
    ``rest``: only where the two have none yet. Otherwise a second one is an error.
    """
    every = (replace(spec, others=()), *spec.others)
    key = f"brackets-{sum(len(one.brackets) for one in every)}"
    out, wrong = [], []
    for one in every:
        try:
            layout = Layout(one, looks, wide, None)
            out.append(_bracketed(one, layout, key, rest, *said))
        except NotComparedError as error:
            out.append(noted(one, error.note))
            wrong.append(error)
    if len(wrong) == len(every):
        raise wrong[0]
    return replace(out[0], others=tuple(out[1:])), key


def _bracketed(
    spec: Spec, layout: Layout, key: str, rest: bool, first: str, second: str,
    text: str, x: Any, y: Any, panel: Any,
) -> Spec:  # fmt: skip
    """One picture with the bracket, from its own statistics."""
    text = filled(text, spec)
    axis, other = ("y", "x") if spec.horizontal else ("x", "y")
    if (wrong := x if spec.horizontal else y) is not None:
        raise InputError(
            f"{WHERE}: here the groups stand at the {axis} axis. Write "
            f"{axis}={wrong!r}, not {other}=."
        )
    at = y if spec.horizontal else x
    names = getattr(spec.panels[0], axis).names if spec.panels else ()
    grouped = bool(spec.beside)
    known = [*spec.beside] if grouped else [*names]
    if not known:
        raise InputError(
            f"{WHERE}: the groups of this figure do not stand side by side."
        )
    for one in (first, second):
        if one not in known:
            raise NotComparedError(
                f"{WHERE}: there is no {one!r}. " + nearest(one, known, "There are")
            )
    if first == second:
        raise InputError(f"{WHERE}: name two different groups, not {first!r} twice.")
    if at is not None and not grouped:
        raise InputError(f"{WHERE}: {axis}= is for a figure with by= and x=.")
    pair = {first, second}
    rows = [
        r for r in spec.statistics
        if {r.get("group"), r.get("versus")} == pair
    ]  # fmt: skip
    new, methods, more, printed_p = [], [], [], False
    lost: list[str] = []
    for p in spec.panels:
        if panel not in (None, p.name):
            continue
        here = [r for r in rows if r.get("panel", "") == p.name]
        for place, found in _places(axis, p, here, at, grouped, layout):
            words = {str(r["statistic"]): r for r in found if r["value"] == r["value"]}
            said = _filled(text, words)
            if said is None:
                if any(f"{{{r['statistic']}}}" in text for r in found):
                    at_ = text_of(found[0]["x"]) if "x" in found[0] else ""
                    lost.append(", ".join(filter(None, [p.name, at_])))
                continue
            ends = [
                (place, spec.beside[one]) if grouped else (float(names.index(one)), 0.0)
                for one in (first, second)
            ]
            new.append(Bracket(p.name, (ends[0], ends[1]), said, key))
            printed = [w for k, w in words.items() if f"{{{k}}}" in text]
            printed_p |= f"{{{P}}}" in text
            methods += [w["method"] for w in printed]
            more += [w["note"] for w in printed if w.get("note")]
    gone = ""
    if lost:
        where = f" ({'; '.join(lost)})" if any(lost) else ""
        gone = f"No bracket for {first} and {second}{where}: not estimable."
    if not new and lost:
        raise NotComparedError(
            f"{WHERE}: {first!r} and {second!r} were compared, and the result is not "
            'estimable. Write your own text, such as text="NE".', gone,
        )  # fmt: skip
    if not new:
        word = (re.findall(r"{([^{}]+)}", text) or [""])[0]
        have = dict.fromkeys(f"{{{r['statistic']}}}" for r in rows)
        if word and have and f"{{{word}}}" not in have:
            raise InputError(
                f"{WHERE}: {{{word}}} is not known. There are: {', '.join(have)}."
            )
        raise NotComparedError(
            f"{WHERE}: write {axis}=, the place on the {axis} axis."
            if not word
            else f"{WHERE}: {first!r} and {second!r} were not compared, so there is no "
            f'{{{word}}}. Write .add_comparison("p-value", reference={first!r}) '
            'before, or your own text such as text="p = 0.03".'
        )
    taken = [(b.panel, {*b.ends}) for b in spec.brackets]
    fresh = [b for b in new if (b.panel, {*b.ends}) not in taken]
    if len(fresh) < len(new) and not rest:
        raise InputError(
            f"{WHERE}: {first!r} and {second!r} have a bracket already. Write all of "
            'its text at once, such as text="p = {p-value}\\nn.s."'
        )
    notes = [*spec.notes]
    for method in dict.fromkeys(m for m in methods if m):
        if (note := f"p-value: {method}.") not in notes:
            notes.append(note)
    notes += [note for note in dict.fromkeys(more) if note not in notes]
    out = replace(spec, brackets=(*spec.brackets, *fresh))
    if printed_p and spec.below:  # they need not stand below the axis too
        shown = tuple(w for w in spec.below.shown if w != P)
        parts = spec.parts if shown else {**spec.parts, "axis_table": False}
        out = replace(
            out, parts=parts, below=replace(spec.below, shown=shown or ("n",))
        )
    many = "The p-values are not adjusted for multiple comparisons."
    if methods and len(out.brackets) > 1 and many not in notes:
        notes.append(many)
    return noted(replace(out, notes=tuple(notes)), gone)


def noted(spec: Spec, note: str) -> Spec:
    """With this note, once."""
    if not note or note in spec.notes:
        return spec
    return replace(spec, notes=(*spec.notes, note))


def compared_pairs(spec: Spec, can: Comparable | None) -> list[tuple[str, str]]:
    """Every two groups that ``.add_comparison()`` compared, each of them once."""
    found = {
        frozenset(pair): pair for s in (spec, *spec.others) for r in s.statistics
        if all(pair := (str(r.get("versus") or ""), str(r.get("group") or "")))
    }  # fmt: skip
    if not found:
        own = 'two groups and your own text, .add_bracket("A", "B", text="n.s.").'
        if can is None or can.no or P not in can.statistics or not can.groups:
            raise InputError(f"{WHERE}: this figure compares no groups. Name {own}")
        raise InputError(
            f'{WHERE}: no groups were compared. Write .add_comparison("{P}", '
            f'reference="{can.groups[0]}") before, or name {own}'
        )
    return [*found.values()]


def _places(
    which: str, panel: Panel, rows: list[Mapping[str, Any]], said: Any, grouped: bool,
    layout: Layout,
) -> list[tuple[float, list[Mapping[str, Any]]]]:  # fmt: skip
    """Where the two were compared, with the statistics of each place."""
    if not grouped:
        return [(0.0, rows)]
    axis = getattr(panel, which)
    by_place: dict[float, list[Mapping[str, Any]]] = {}
    for r in rows:
        at = r["x"] if "x" in r else r["name"]
        if axis.kind != "date" or not isinstance(at, float):
            at = layout.place(which, axis, at)
        by_place.setdefault(at, []).append(r)
    if said is None:
        return [*by_place.items()]
    at = layout.place(which, axis, said)
    return [(at, by_place.get(at, []))]


def _filled(text: str, rows: Mapping[str, Mapping[str, Any]]) -> str | None:
    """``p = {p-value}`` with its number. Nothing, if this was not calculated here."""
    for word in re.findall(r"{([^{}]+)}", text):
        if word not in rows or rows[word]["text"] is None:
            return None
        text = text.replace(f"{{{word}}}", str(rows[word]["text"]))
    return re.sub(r"= ?([<>]) ?", r"\1 ", text)
