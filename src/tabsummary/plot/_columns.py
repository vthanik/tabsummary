"""``histogram(data, ["age", "weight"])``: a plot for each variable, in one figure."""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import partial
from itertools import chain
from os.path import commonprefix
from typing import TYPE_CHECKING, Any

from .._ask import listed
from .._errors import InputError
from ._own import Source
from ._pages import as_one_comparison, each_once
from ._spec import Axis, Below, OfPanels, Panel, PartNote, Results, Spec

if TYPE_CHECKING:
    from .figure import Figure

WORDS = {"histogram": "x", "boxplot": "y", "qq": "y"}
"""The figures that take a list of variables, and the word that holds it."""


def several(function: Callable[..., Figure], said: Mapping[str, Any]) -> Figure | None:
    """The figure with a plot for each variable. None: one variable was asked for."""
    word = WORDS.get(function.__name__, "")
    names = said.get(word)
    if names is None and isinstance(said.get("data"), list | tuple):
        said = dict(said)  # safety.plot.histogram(["age", "weight"])
        names = said.pop("data")
    if not word or not isinstance(names, list | tuple):
        return None
    _check(word, names, said)
    plots = each_once([partial(function, **{**said, word: name}) for name in names])
    return _joined(plots, names, word) if len(names) > 1 else plots[0]


def _check(word: str, names: Sequence[Any], said: Mapping[str, Any]) -> None:
    if not names:
        raise InputError(f"{word}=: the list is empty. Name at least one variable.")
    for i, name in enumerate(names):
        if not isinstance(name, str):
            raise InputError(f"{word}=: a variable is a name, not {name!r}.")
        if name in names[:i]:
            raise InputError(f"{word}=: {name!r} is listed twice.")
    if len(names) < 2:
        return
    if said.get("panels") is not None:
        raise InputError(
            "panels=: each variable has a plot of its own already. For a picture of "
            f"each value, write pages={said['panels']!r}."
        )
    if said.get("low") is not None or said.get("high") is not None:
        raise InputError(
            "low= and high= are the limits of one variable. Draw a figure for each "
            "variable that has limits, or add .add_refline(y=..., panel=...)."
        )


@dataclass(frozen=True)
class _One:
    """The plots of one variable, and how the figure calls them."""

    label: str
    spec: Spec

    def name(self, panel: str) -> str:
        """A histogram has a plot for each group."""
        return f"{self.label}, {panel}" if panel else self.label


def _joined(plots: Sequence[Figure], columns: Sequence[str], word: str) -> Figure:
    from .figure import Figure

    specs = [p._spec for p in plots]
    value = "x" if word == "x" or specs[0].horizontal else "y"
    axes: list[Axis] = [getattr(s.panels[0], value) for s in specs]
    dates = [c for c, a in zip(columns, axes, strict=True) if a.kind == "date"]
    if 0 < len(dates) < len(columns):
        raise InputError(
            f"{word}=: {dates[0]} holds dates, and other variables hold numbers. Draw "
            "them in two figures."
        )
    every: list[_One] = []
    for column, axis, spec in zip(columns, axes, specs, strict=True):
        label = axis.label or column
        if label in [one.label for one in every]:
            raise InputError(
                f"{word}=: {label!r} is the label of two variables. Give each its own "
                f'with labels={{"{column}": "..."}}.'
            )
        every.append(_One(label, spec))
    out = Figure._of(_spec(every, value))._with(_own=_source(plots, every))
    return as_one_comparison(out, plots, lambda new: _joined(new, columns, word))


def _spec(every: Sequence[_One], value: str) -> Spec:
    first, rows = every[0].spec, [_panels(one, value) for one in every]
    other = "xy"["yx".index(value)]
    groups, across = len(first.panels), 0
    if groups > 1 and len(every) <= 3:  # a column of plots for each of them
        rows, across = [*zip(*rows, strict=True)], len(every)
    elif groups > 1:
        across = min(groups, 3)
    if len({tuple(sorted(s.spec.beside.items())) for s in every}) > 1:
        raise InputError(
            "x=: the variables have values at other places, so their groups do not "
            "stand below each other. Draw a figure for each variable."
        )
    notes, named = _notes(every)
    same = len({_places(getattr(one.spec.panels[0], other)) for one in every}) == 1
    return replace(
        first, panels=tuple(chain(*rows)), own=value if same else "xy", across=across,
        wide=0.0, results=_results(every), below=_below(every),
        notes=tuple(notes), of_panels=tuple(named), part_notes=_part_notes(every),
        alt=". ".join(one.spec.alt for one in every),
        refs=tuple(replace(r, panel=one.name(p.name)) for one in every
                   for p in one.spec.panels for r in one.spec.refs),
        numbers=[{**row, "panel": one.label} for one in every
                 for row in one.spec.numbers],
        statistics=[{**row, "panel": one.label} for one in every
                    for row in one.spec.statistics],
    )  # fmt: skip


def _panels(one: _One, value: str) -> tuple[Panel, ...]:
    """Its heading says what the axis of the values measures."""
    alone = len(one.spec.panels) == 1 and not one.spec.horizontal
    return tuple(
        replace(p, name=one.name(p.name), height=0.0 if alone else p.height,
                **{value: replace(getattr(p, value), label="")})
        for p in one.spec.panels
    )  # fmt: skip


def _places(axis: Axis) -> tuple[Any, ...]:
    """What plots below each other must have in common to share this axis."""
    return axis.kind, axis.names, tuple(axis.places.items()), str(axis.ticks)


def _below(every: Sequence[_One]) -> Below | None:
    known = {one.label: one.spec.below for one in every if one.spec.below}
    if not known:
        return None
    usual = min(known.values(), key=lambda b: len(b.needs))

    def count(word: str, panel: str, group: str, at: Sequence[float]) -> list[str]:
        return known[panel].count(word, "", group, at)

    notes: dict[str, list[str]] = {}
    for one in known.values():
        for word, texts in one.notes.items():
            old = notes.setdefault(word, [])
            old += [t for t in texts if t not in old]
    return replace(usual, count=count, notes=notes)


def _results(every: Sequence[_One]) -> Results | None:
    first = every[0].spec.results
    texts = {
        (one.label, group): found for one in every if one.spec.results
        for (_, group), found in one.spec.results.texts.items()
    }  # fmt: skip
    return first and replace(first, texts=texts)


def _source(plots: Sequence[Figure], every: Sequence[_One]) -> Source | None:
    """Where ``add_points`` finds the plot of a row. Its y= must be named here."""
    first: Source | None = plots[0]._own
    return first and replace(first, y=None, inside={
        one.name(panel): where for plot, one in zip(plots, every, strict=True)
        for panel, where in plot._own.inside.items()
    })  # fmt: skip


# ---- the notes: what is true for some columns only names them


def _notes(every: Sequence[_One]) -> tuple[list[str], list[OfPanels]]:
    """All of them, and those that name a variable, for a picture without it."""
    about: dict[str, list[_One]] = {}
    for one in every:
        for text in one.spec.notes:
            about.setdefault(text, []).append(one)
    out, named = list[str](), list[OfPanels]()
    for text, who in about.items():
        own = re.match(r"\d+ box", text)  # a number of its own plot, not of the figure
        if len(who) == len(every) and not own:
            out.append(text)
            continue
        for some in [[one] for one in who] if own else [who]:
            panels = {o.name(p.name): o.label for o in some for p in o.spec.panels}
            named.append(
                OfPanels(_about(text, panels, panels), partial(_about, text, panels))
            )
            out.append(named[-1].text)
    return out, named


def _about(text: str, panels: Mapping[str, str], names: Collection[str]) -> str:
    """``"Age, Weight: 2 subjects have no value."``, for the plots with these names."""
    here = dict.fromkeys(label for name, label in panels.items() if name in names)
    return f"{', '.join(here)}: {text}" if here else ""


def _part_notes(every: Sequence[_One]) -> tuple[PartNote, ...]:
    found: dict[tuple[str, ...], dict[str, list[str]]] = {}
    for one in every:
        for n in one.spec.part_notes:
            if n.text:
                key = n.part, n.word, n.unless, n.text.split()[0]
                found.setdefault(key, {}).setdefault(n.text, []).append(one.label)
    return tuple(
        PartNote(part, one_text(texts), word, unless)
        for (part, word, unless, _), texts in found.items()
    )


def one_text(texts: Mapping[str, Sequence[str]]) -> str:
    """``"Each bar = 5 for Age, 10 for Weight."``: what differs, with its variables."""
    if len(texts) == 1:
        return next(iter(texts))
    start = commonprefix([*texts]).rpartition(" ")  # noqa: RUF071 - texts, no paths
    before = start[0] + start[1]
    end = commonprefix([t[len(before) :][::-1] for t in texts])[::-1]  # noqa: RUF071
    end = re.sub(r"^(?:\w|\.(?=\w))+", "", end)
    middle = {t[len(before) : len(t) - len(end)]: who for t, who in texts.items()}
    if any(", " in text for text in middle):  # the column first, it would get lost
        each = (f"for {listed(who)} {text}" for text, who in middle.items())
        return before + "; ".join(each) + end
    return before + ", ".join(
        f"{text} for {listed(who)}" for text, who in middle.items()
    ) + end  # fmt: skip
