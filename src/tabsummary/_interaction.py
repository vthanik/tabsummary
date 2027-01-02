"""Does the effect depend on a subgroup? One p-value for all values of a variable."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from typing import Any

import numpy as np

from ._adjust import (
    Way,
    columns_of,
    fit,
    model_columns,
    rest_of,
    units_of,
    without,
)
from ._compare import NAN, Source
from ._errors import InputError
from ._groups import Group
from .stat._answer import Answer


def interaction(
    ask: Any, source: Source, g: Group, ref: Group, way: Way, name: str,
    parts: Sequence[Source], measure: str,
) -> Answer:  # fmt: skip
    """``source``: all subjects. ``parts``: the same row in each value of ``name``."""
    if source.kind == "share" and measure in ("difference", "risk ratio"):
        if way.strata:
            raise InputError(
                "add_comparison(): an interaction p-value with strata= needs a model. "
                f"Write 'odds ratio (ci)' instead of {measure!r}."
            )
        return _spread(g, ref, parts, measure)
    by, own = ask.people.by[0], _with(ask, way, name)
    try:
        found = fit(ask, source, [g, ref], ref, own, measure == "mean ratio")
    except InputError as error:
        return Answer("test", p_value=NAN, method=str(error).rstrip("."))
    pair = {by, name}
    test = next(t for t in found.tests if set(columns_of(t.column)) == pair)
    kind = {"numbers": "linear", "share": "logistic", "survival": "Cox"}[source.kind]
    return Answer(
        "test", statistic=test.statistic, df=test.df, df2=test.df2,
        p_value=test.p_value, method=f"{test.method}, {kind} model",
    )  # fmt: skip


def beside(ask: Any, way: Way, name: str) -> Way:
    """What the model holds beside the treatment, the subgroup and both together."""
    by = ask.people.by[0]
    terms = [
        a if name in (c := columns_of(a)) and len(c) > 1 and by not in c
        else rest_of(a, name)
        for a in way.adjust
    ]  # fmt: skip
    adjust = tuple(filter(None, dict.fromkeys(terms)))
    return replace(without(way, name), adjust=adjust)


def _with(ask: Any, way: Way, name: str) -> Way:
    own = beside(ask, way, name)
    both = f"{ask.people.by[0]}*{name}"
    return replace(own, adjust=(*own.adjust, both), classes=(name,))


def outside(
    ask: Any, source: Source, g: Group, ref: Group, way: Way, name: str,
    parts: Mapping[str, Source], measure: str,
) -> dict[str, str]:  # fmt: skip
    """The subgroups that say nothing in this test, and why."""
    if source.kind == "share" and measure in ("difference", "risk ratio"):
        found = {x: _effect_of(part, g, ref, measure) for x, part in parts.items()}
        return {label: why for label, why in found.items() if isinstance(why, str)}
    units = units_of(ask, source, [g, ref])
    data, _ = model_columns(units, _with(ask, way, name), ref)
    full = np.array([None not in one for one in zip(*data.values(), strict=True)], bool)
    of_part = np.array(data[name], object)
    out = {}
    for label in parts:
        here = of_part == label
        there = [here & (units.group == i) for i in (0, 1)]
        if gone := [x for x, own in zip((g, ref), there, strict=True) if not own.any()]:
            out[label] = _nobody(gone)
        elif not all((own & full).any() for own in there):
            out[label] = "no subjects with all values of the model"
    return out


def _nobody(gone: Sequence[Group]) -> str:
    return f"no subjects with {' or '.join(one.names[0] for one in gone)}"


def _effect_of(
    part: Source, g: Group, ref: Group, measure: str
) -> tuple[float, float] | str:
    """The effect and its variance, or why there is none."""
    (a, n), (c, m) = part.of(g), part.of(ref)
    if not n or not m:
        return _nobody([x for x, size in ((g, n), (ref, m)) if not size])
    if measure == "difference":
        effect = a / n - c / m
        variance = a * (n - a) / n**3 + c * (m - c) / m**3
    elif a and c:
        effect = float(np.log(a / n) - np.log(c / m))
        variance = 1 / a - 1 / n + 1 / c - 1 / m
    else:
        none = [x.names[0] for x, hits in ((g, a), (ref, c)) if not hits]
        return f"0 with {' and '.join(none)}, so there is no ratio"
    if variance > 0:
        return effect, variance
    return "0% or 100% in both treatments, so there is no error"


def _spread(g: Group, ref: Group, parts: Sequence[Source], measure: str) -> Answer:
    """Are the effects of the parts further apart than chance? Cochran's Q."""
    found = [_effect_of(part, g, ref, measure) for part in parts]
    known = [one for one in found if not isinstance(one, str)]
    name = "chi-square test of homogeneity, inverse-variance weights"
    if len(known) < 2:
        return Answer("test", p_value=NAN, method=name)
    from scipy import stats  # slow to load, and few tables need it

    e, w = np.array([x for x, _ in known]), np.array([1 / v for _, v in known])
    q = float((w * (e - (w * e).sum() / w.sum()) ** 2).sum())
    p = float(stats.chi2.sf(q, len(e) - 1))
    return Answer("test", statistic=q, df=len(e) - 1, p_value=p, method=name)
