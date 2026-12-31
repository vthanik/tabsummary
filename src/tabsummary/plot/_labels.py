"""The numbers at bars, cells and areas, as ``.data_labels("n (%)")`` wants them.

A figure gives the counts or the values themselves, see ``Mark.raw``. The text is made
here, by the code that prints the tables.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

from .._board import Board, Have
from .._errors import InputError
from .._print import Places, is_precision, number, percent
from .._steps import Look
from .._words import Slot, read_all
from ._parts import Looks
from ._spec import Labels, Mark, Spec

WORDS = ("n", "percent", "n (%)")
FORMS = '".0f", ".1f" or "xx.x"'
Raw = tuple[int, int] | float
"""A count and what is 100%, or a value."""


def label(raw: Raw, said: Mapping[str, Any], labels: Labels | None) -> str:
    """``said``: the words of ``.data_labels()``."""
    form = said.get("format")
    if not isinstance(raw, tuple):
        return number(raw, form or ".1f", Places(0, 1))
    n, of = raw
    word = said.get("stats") or (labels.word if labels else "n")
    if word == "n" or not of:
        return str(n)
    if word == "percent":
        return percent(n, of, form or ".1f", short=False)
    (pattern,) = read_all(word, "percent", "data_labels()")
    parts = [replace(p, precision=form) if isinstance(p, Slot) and p.name == "percent"
             else p for p in pattern.parts]  # fmt: skip
    have = Have({"n": n, "N": of, "percent": 100 * n / of}, n, of)
    pattern = replace(pattern, parts=tuple(parts))
    return Board(Look()).write(pattern, have, {}, table="figure")


def relabeled(spec: Spec, looks: Looks) -> Spec:
    """The figure with the labels that were asked for, and what their 100% is."""
    says = [s.words for s in looks.says if s.part == "data_labels"]
    if spec.labels is None or not any({"stats", "format"} & {*w} for w in says):
        return spec

    def new(mark: Mark, panel: str) -> Mark:
        said = looks.words("data_labels", mark.group, panel)
        if not mark.raw or not {"stats", "format"} & {*said}:
            return mark
        before, after = mark.around
        texts = [before + label(r, said, spec.labels) + after for r in mark.raw]
        return replace(mark, texts=texts)

    panels = tuple(
        replace(p, marks=tuple(new(m, p.name) for m in p.marks)) for p in spec.panels
    )
    return replace(spec, panels=panels, notes=(*spec.notes, *_whole(spec, looks)))


def _whole(spec: Spec, looks: Looks) -> list[str]:
    of = spec.labels.of if spec.labels else ""
    names: Sequence[str] = ["", *spec.groups]
    if not of or not looks.visible("data_labels"):
        return []
    words = [looks.words("data_labels", g).get("stats", "n") for g in names]
    words = sorted({*words} - {"n"})
    return [f"Labels = {' or '.join(words)} of {of}."] if words else []


def check(spec: Spec, stats: Any, form: Any, before: Mapping[str, Any]) -> None:
    """Does this figure have such numbers? ``before``: what was said until now."""
    where, labels = "data_labels()", spec.labels
    if stats is not None and stats not in WORDS:
        raise InputError(
            f'{where}: the labels are "n", "percent" or "n (%)", not {stats!r}.'
        )
    if labels is None:
        word = "format=" if stats is None else repr(stats)
        raise InputError(
            f"{where}: {word} is for a figure that writes a number at each bar, cell "
            f"or area. The texts of a {spec.name.replace('_', ' ')} plot are no such "
            "numbers."
        )
    if stats is not None and not labels.word:
        thing = "cell" if spec.name == "heatmap" else "bar"
        raise InputError(
            f"{where}: {stats!r} is for counts, and here a {thing} is a value. Its "
            'digits: .data_labels(format=".1f").'
        )
    if form is None:
        return
    if not is_precision(form) or form.startswith("data"):
        raise InputError(f"{where}: format= is a precision, {FORMS}, not {form!r}.")
    if not labels.word and form.endswith("%"):
        raise InputError(
            f"{where}: format={form!r} is for a percent of subjects. A value is "
            f"printed as it is: format={FORMS.split(',')[0]}."
        )
    if labels.word and (stats or before.get("stats") or labels.word) == "n":
        raise InputError(
            f"{where}: format= rounds the percent, and the labels show n. Write "
            f'.data_labels("n (%)", format={form!r}).'
        )
