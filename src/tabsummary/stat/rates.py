"""Rates: events per person-time, such as 4.2 per 100 patient-years.

Two groups are given as ``f([28, 12], person_time=[310, 295])``. A result is always
the first against the second. ``time_at_risk`` counts the events and the time.

Formulas: SAS/STAT 15.1, "The STDRATE Procedure", Details, and the papers named at
each function.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from math import exp, inf, log, nan, sqrt
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import stats
from scipy.optimize import brentq

from .._errors import InputError, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._input import Floats, confidence_level, numbers
from ._show import Shown
from .survival import labels

__all__ = [
    "TimeAtRisk",
    "poisson_test",
    "rate",
    "rate_difference",
    "rate_ratio",
    "stratified_rate_ratio",
    "time_at_risk",
]

Limits = tuple[float, float]

_TOL = 1e-7
"""Two probabilities closer than this (relative) are equal, as in R."""


def _z(confidence: float) -> float:
    return float(stats.norm.ppf((1 + confidence) / 2))


def _two_sided(z: float) -> float:
    return float(2 * stats.norm.sf(abs(z)))


def _read(events: Any, person_time: Any, groups: int) -> tuple[Floats, Floats]:
    """Whole events and times, one pair for each group."""
    d = numbers([events] if np.isscalar(events) else events, "events", True)
    t = numbers(
        [person_time] if np.isscalar(person_time) else person_time, "person_time", True
    )
    if len(d) != groups or len(t) != groups:
        need = "one number" if groups == 1 else "two numbers, [28, 12]"
        raise InputError(
            f"events and person_time need {need} each. They have {len(d)} and {len(t)}."
        )
    if not np.isfinite(d).all() or (d < 0).any() or (d % 1 != 0).any():
        raise InputError(f"events must be whole numbers, 0 or more, not {d.tolist()}.")
    if not np.isfinite(t).all() or (t < 0).any():
        raise InputError(f"person_time must be 0 or more, not {t.tolist()}.")
    return d, t


def _per(per: Any) -> float:
    if (
        isinstance(per, bool)
        or not isinstance(per, int | float | np.integer)
        or not 0 < per < inf
    ):
        raise InputError(f"per= is a number above 0, such as 100, not {per!r}.")
    return float(per)


# ---- One rate ----


def _exact(d: float, z: float) -> Limits:
    """Garwood 1936, Biometrika 28:437."""
    a = float(stats.norm.sf(z))
    low = float(stats.chi2.ppf(a, 2 * d)) / 2 if d else 0.0
    return low, float(stats.chi2.isf(a, 2 * (d + 1))) / 2


def _byar(d: float, z: float) -> Limits:
    """Breslow and Day 1987, Statistical Methods in Cancer Research II, p. 69."""
    low = d * max(1 - 1 / (9 * d) - z / (3 * sqrt(d)), 0) ** 3 if d else 0.0
    e = d + 1
    return low, e * (1 - 1 / (9 * e) + z / (3 * sqrt(e))) ** 3


def _normal(d: float, z: float) -> Limits:
    return max(d - z * sqrt(d), 0.0), d + z * sqrt(d)


def _log(d: float, z: float) -> Limits:
    return (d * exp(-z / sqrt(d)), d * exp(z / sqrt(d))) if d else (nan, nan)


RATE_INTERVALS: dict[str, tuple[Callable[[float, float], Limits], str]] = {
    "exact": (_exact, "Exact Poisson"),
    "byar": (_byar, "Byar"),
    "normal": (_normal, "Normal approximation"),
    "log": (_log, "Normal approximation on the log scale"),
}


def rate(
    events: float,
    person_time: float,
    per: float = 100,
    method: str = "exact",
    confidence: float = 0.95,
) -> Answer:
    """Calculate an event rate with its confidence interval.

    Events per person-time: ``rate(28, 310)`` is 9.03 per 100 years.

    ``method``, with the option of SAS ``PROC STDRATE`` that gives the same:

    - ``"exact"`` (``CL=POISSON``): never holds the true rate less often than
      ``confidence`` says. The default. Without events it starts at 0.
    - ``"byar"``: an approximation that is very close to ``"exact"``.
    - ``"normal"`` (``CL=NORMAL``): the rate plus and minus 1.96 standard errors, never
      below 0. For many events.
    - ``"log"`` (``CL=LOGNORMAL``): the same on the log scale. For many events.

    How often does a 95% interval hold the true rate if about 5 events are expected?
    ``"exact"`` 97%, ``"log"`` 96%, ``"normal"`` 91%. Without events, ``"normal"`` and
    ``"log"`` have no interval, and the note says so.

    The result has the unit of ``person_time``, so divide days by 365.25 for years.
    """
    way, name = RATE_INTERVALS[one_of(method, RATE_INTERVALS, "method")]
    level = confidence_level(confidence)
    d, t = (float(v[0]) for v in _read(events, person_time, 1))
    unit = _per(per)
    out = Answer(
        f"rate per {unit:g}",
        nan,
        nan,
        nan,
        nan,
        level,
        name,
        more={"events": int(d), "person_time": t, "per": unit},
    )
    if t == 0:
        return out.with_(note="Not estimable: no time at risk.")
    low, high = way(d, _z(level))
    note = None
    if d == 0 and method in ("normal", "log"):
        note = 'No events: this method gives no interval. Use method="exact".'
        low = high = nan
    k = unit / t
    return out.with_(
        estimate=d * k,
        std_error=sqrt(d) * k,
        conf_low=low * k,
        conf_high=high * k,
        note=note,
    )


_TESTS = {
    "exact": "Exact Poisson test",
    "exact by likelihood": "Exact Poisson test by likelihood",
    "mid-p": "Poisson mid-p test",
}
_SIDES = ("two-sided", "greater", "less")


def poisson_test(
    events: float,
    person_time: float,
    rate: float,
    per: float = 100,
    method: str = "exact",
    alternative: str = "two-sided",
    confidence: float = 0.95,
) -> Answer:
    """Compare an event rate with a fixed value.

    For example ``poisson_test(28, 310, rate=5)``.

    ``rate`` is per 100, or per ``per=``. ``method`` is the way to the p-value:

    - ``"exact"``: twice the smaller tail. The default. It agrees with the interval.
    - ``"exact by likelihood"`` (R: ``poisson.test``): adds up all results that are not
      more likely than yours. One-sided it is the same as ``"exact"``.
    - ``"mid-p"``: as ``"exact"``, but your result is counted half. Never larger.

    The interval is the exact one with two sides, for every ``method`` and
    ``alternative``. For two groups use ``rate_ratio(method="exact")``.
    """
    one_of(method, _TESTS, "method")
    one_of(alternative, _SIDES, "alternative")
    if isinstance(rate, bool) or not isinstance(rate, int | float | np.integer):
        raise InputError(f"rate= is a number above 0, such as 5, not {rate!r}.")
    if not 0 < rate < inf:
        raise InputError(f"rate= is a number above 0, such as 5, not {rate!r}.")
    out = _one_rate(events, person_time, per, "exact", confidence)
    x, t = out.more["events"], out.more["person_time"]
    out = out.with_(method=_TESTS[method], p_value=nan, more=out.more | {"rate": rate})
    if t == 0:
        return out
    mean = rate * t / per
    law = stats.poisson(mean)
    likely = nan
    if method == "exact by likelihood":
        # Beyond this no chance is left that a double can hold.
        k = np.arange(max(x, mean + 40 * sqrt(mean) + 60) + 1)
        every = law.pmf(k)
        likely = float(every[every <= law.pmf(x) * (1 + _TOL)].sum())
    return out.with_(p_value=_tails(law, x, method, alternative, likely))


_one_rate = rate


def _tails(law: Any, x: float, method: str, alternative: str, likely: float) -> float:
    half = float(law.pmf(x)) / 2 if method == "mid-p" else 0.0
    above, below = float(law.sf(x - 1)) - half, float(law.cdf(x)) - half
    if alternative != "two-sided":
        return above if alternative == "greater" else below
    p = likely if method == "exact by likelihood" else 2 * min(above, below)
    return min(p, 1.0)


# ---- Two rates ----

_DIFFERENCE = {
    "miettinen-nurminen": "Miettinen-Nurminen",
    "normal": "Normal approximation",
}


def rate_difference(
    events: ArrayLike,
    person_time: ArrayLike,
    per: float = 100,
    method: str = "miettinen-nurminen",
    confidence: float = 0.95,
) -> Answer:
    """Calculate the difference of two event rates, first minus second.

    ``rate_difference([28, 12], [310, 295])`` is 9.03 minus 4.07 per 100 years.

    - ``"miettinen-nurminen"``: all differences that a score test does not reject
      (Miettinen and Nurminen 1985, Stat Med 4:213). The default. It works without
      events too.
    - ``"normal"``: the difference plus and minus 1.96 standard errors, as SAS
      ``PROC STDRATE`` (``EFFECT=DIFF``). For many events.
    """
    name = _DIFFERENCE[one_of(method, _DIFFERENCE, "method")]
    level = confidence_level(confidence)
    d, t = _read(events, person_time, 2)
    unit = _per(per)
    out = Answer(
        f"rate difference per {unit:g}",
        nan,
        nan,
        nan,
        nan,
        level,
        name,
        statistic=nan,
        p_value=nan,
        method="Score test" if method != "normal" else "Wald test",
        more={"events": d.tolist(), "person_time": t.tolist(), "per": unit},
    )
    if (t == 0).any():
        return out.with_(note="Not estimable: one group has no time at risk.")
    first, second = (float(v) for v in d / t)
    gap, se = first - second, sqrt(float((d / t**2).sum()))
    z = _z(level)
    note = None
    if method == "normal":
        low, high = gap - z * se, gap + z * se
        if se == 0:
            low = high = nan
            note = (
                "No events: this method gives no interval. "
                'Use method="miettinen-nurminen".'
            )
        value = gap / se if se else nan
    else:

        def score(delta: float) -> float:
            return _rate_score(d, t, delta)

        value = score(0.0)
        low, high = _cross(score, gap, z, -1), _cross(score, gap, -z, 1)
    return out.with_(
        estimate=gap * unit,
        std_error=se * unit,
        conf_low=low * unit,
        conf_high=high * unit,
        statistic=value,
        p_value=_two_sided(value),
        note=note,
        more=out.more | {"first": first * unit, "second": second * unit},
    )


def _rate_score(d: Floats, t: Floats, delta: float) -> float:
    """The gap minus ``delta``, over its error if ``delta`` is the true gap."""
    all_t, all_d = float(t.sum()), float(d.sum())
    b = all_d - all_t * delta
    root = sqrt(max(b * b + 4 * all_t * float(d[1]) * delta, 0.0))
    # The larger root of a quadratic, without losing digits when b is negative.
    second = (
        (b + root) / (2 * all_t) if b >= 0 else 2 * float(d[1]) * delta / (root - b)
    )
    v = (second + delta) / float(t[0]) + second / float(t[1])
    gap = float(d[0] / t[0] - d[1] / t[1]) - delta
    if v <= 0:
        return 0.0 if gap == 0 else float(np.copysign(inf, gap))
    return gap / sqrt(v)


def _cross(f: Callable[[float], float], start: float, goal: float, way: int) -> float:
    """Where a falling ``f`` reaches ``goal``, going from ``start`` in one direction."""
    step = abs(start) if start else 1e-3
    while (f(start + way * step) - goal) * way > 0:
        step *= 2
    a, b = sorted((start, start + way * step))
    return float(brentq(lambda v: f(v) - goal, a, b, xtol=1e-300, rtol=1e-14))


_RATIO = {
    "log": "Normal approximation on the log scale",
    "exact": "Exact, given the total number of events",
    "exact by likelihood": "Exact, given the total number of events",
    "mid-p": "Mid-p, given the total number of events",
}


def rate_ratio(
    events: ArrayLike,
    person_time: ArrayLike,
    method: str = "log",
    confidence: float = 0.95,
) -> Answer:
    """Calculate the ratio of two event rates, first divided by second.

    ``rate_ratio([28, 12], [310, 295])`` is 28/310 divided by 12/295.

    - ``"log"``: from the standard error of the logarithm, as SAS ``PROC STDRATE``
      (``EFFECT=RATIO``) and a Poisson model. The default. It needs events in both
      groups.
    - ``"exact"``: Clopper-Pearson for the first group's part of all events. The p-value
      is twice the smaller tail. Works without events in one group.
    - ``"exact by likelihood"``: the same interval, with the p-value of R
      ``poisson.test``.
    - ``"mid-p"``: as ``"exact"``, but the observed result is counted half. Narrower.

    Without events in the second group ``estimate`` is ``nan`` and ``conf_high`` is
    ``inf``: the ratio has no upper limit. The last three methods still give
    ``conf_low``.
    """
    name = _RATIO[one_of(method, _RATIO, "method")]
    level = confidence_level(confidence)
    d, t = _read(events, person_time, 2)
    x1, x2 = (float(v) for v in d)
    out = Answer(
        "rate ratio",
        nan,
        None,
        nan,
        nan,
        level,
        name,
        p_value=nan,
        method="Wald test" if method == "log" else _TESTS[method],
        more={"events": d.tolist(), "person_time": t.tolist()},
    )
    if (t == 0).any():
        return out.with_(note="Not estimable: one group has no time at risk.")
    if x1 + x2 == 0:
        return out.with_(note="Not estimable: no events.")
    scale = float(t[1] / t[0])
    ratio = x1 / x2 * scale if x2 else nan
    z = _z(level)
    if method == "log":
        if not x1 or not x2:
            note = "One group has no events: the log method gives no interval. "
            return out.with_(estimate=ratio, note=note + 'Use method="exact".')
        return _on_log_scale(out, ratio, sqrt(1 / x1 + 1 / x2), z)
    low, high = _part_limits(x1, x1 + x2, z, method == "mid-p")
    n = int(x1 + x2)
    law = stats.binom(n, 1 / (1 + scale))
    likely = nan
    if method == "exact by likelihood":
        every = law.pmf(np.arange(n + 1))
        likely = float(every[every <= law.pmf(x1) * (1 + _TOL)].sum())
    return out.with_(
        estimate=ratio,
        conf_low=low / (1 - low) * scale,
        conf_high=high / (1 - high) * scale if x2 else inf,
        p_value=_tails(law, x1, method, "two-sided", likely),
        note=None if x2 else "The second group has no events.",
    )


def _on_log_scale(out: Answer, ratio: float, se: float, z: float) -> Answer:
    value = log(ratio) / se
    return out.with_(
        estimate=ratio,
        conf_low=ratio * exp(-z * se),
        conf_high=ratio * exp(z * se),
        statistic=value,
        p_value=_two_sided(value),
        more=out.more | {"log_std_error": se},
    )


def _part_limits(x: float, n: float, z: float, middle: bool) -> Limits:
    """Limits of a proportion: Clopper-Pearson, or with half of the observed result."""
    a = float(stats.norm.sf(z))
    low = float(stats.beta.ppf(a, x, n - x + 1)) if x else 0.0
    high = float(stats.beta.isf(a, x + 1, n - x)) if x < n else 1.0
    if not middle:
        return low, high

    def upper(p: float) -> float:
        return float(stats.binom.sf(x, n, p) + stats.binom.pmf(x, n, p) / 2) - a

    def lower(p: float) -> float:
        return float(stats.binom.cdf(x, n, p) - stats.binom.pmf(x, n, p) / 2) - a

    # The mid-p limits lie inside the exact ones.
    inside = (x + 0.5) / (n + 1)
    return (
        float(brentq(upper, low, inside, xtol=1e-300, rtol=1e-14)) if x else 0.0,
        float(brentq(lower, inside, high, xtol=1e-300, rtol=1e-14)) if x < n else 1.0,
    )


def stratified_rate_ratio(
    events: ArrayLike, person_time: ArrayLike, confidence: float = 0.95
) -> Answer:
    """Estimate one rate ratio over several strata (Mantel-Haenszel).

    One row for each stratum, first group first:
    ``stratified_rate_ratio([[8, 3], [20, 9]], [[90, 85], [220, 210]])``. The variance
    is that of Greenland and Robins (1985), Biometrics 41:55, as in SAS
    ``PROC STDRATE`` with ``METHOD=MH``.
    """
    level = confidence_level(confidence)
    rows = [np.asarray(v, dtype=object) for v in (events, person_time)]
    if (
        any(r.ndim != 2 or r.shape[1:] != (2,) for r in rows)
        or len({len(r) for r in rows}) != 1
    ):
        raise InputError(
            "Give one row of two groups for each stratum, the same number of rows in "
            "both: events=[[8, 3], [20, 9]], person_time=[[90, 85], [220, 210]]."
        )
    pairs = [_read(a.tolist(), b.tolist(), 2) for a, b in zip(*rows, strict=True)]
    d, t = (np.array([p[i] for p in pairs]) for i in (0, 1))
    whole = t.sum(1)
    use = (t > 0).all(1)  # A stratum with one group only compares nothing.
    d, t, whole = d[use], t[use], whole[use]
    out = Answer(
        "rate ratio",
        nan,
        None,
        nan,
        nan,
        level,
        "Mantel-Haenszel",
        statistic=nan,
        p_value=nan,
        method="Wald test, Mantel-Haenszel rate ratio",
        more={"strata": int(use.sum())},
    )
    first = float((d[:, 0] * t[:, 1] / whole).sum())
    second = float((d[:, 1] * t[:, 0] / whole).sum())
    if not first or not second:
        text = "One group has no events" if first or second else "No events"
        return out.with_(
            estimate=0.0 if second else nan,
            note=f"{text}: the interval is not estimable.",
        )
    v = float((d.sum(1) * t.prod(1) / whole**2).sum()) / (first * second)
    return _on_log_scale(out, first / second, sqrt(v), _z(level))


# ---- Time at risk ----


@dataclass(frozen=True, eq=False, repr=False)
class TimeAtRisk(Shown):
    """Subjects with the event and the time until it, in one group."""

    events: int
    person_time: float
    """The sum of ``time``, in the unit of the input."""
    n: int
    time: Floats
    """For each subject: until the first event, or else the whole follow-up."""
    event: Floats
    """1 for subjects with the event, else 0."""
    late: int
    """Events after the end of follow-up. They do not count."""

    def rate(
        self, per: float = 100, method: str = "exact", confidence: float = 0.95
    ) -> Answer:
        """The rate of subjects with a first event."""
        out = _one_rate(self.events, self.person_time, per, method, confidence)
        return out.with_(n=self.n)


def time_at_risk(
    first_event: ArrayLike, follow_up: ArrayLike, group: ArrayLike | None = None
) -> TimeAtRisk | dict[Any, TimeAtRisk]:
    """Calculate the time until the first event, for an exposure-adjusted rate.

    ``first_event`` is the time of the first event, missing for subjects without one.
    ``follow_up`` is how long the subject was watched. Who has the event stops to be at
    risk then. Divide days by 365.25 to get years. Rows without a follow-up are left
    out. With ``group`` a dict with one result for each group.
    """
    t = numbers(first_event, "first_event", keep_missing=True)
    end = numbers(follow_up, "follow_up", keep_missing=True)
    code, names = labels([0] * len(end) if group is None else group)
    if len({len(t), len(end), len(code)}) > 1:
        raise InputError(
            f"The variables have different lengths: first_event {len(t)}, "
            f"follow_up {len(end)}, group {len(code)}."
        )
    for name, v in (("first_event", t), ("follow_up", end)):
        if (v < 0).any() or np.isinf(v).any():
            raise InputError(f"{name} must hold times, 0 or more. Times start at 0.")
    event = (t <= end).astype(float)
    time = np.where(event == 1, t, end)
    late, known = t > end, ~np.isnan(end)

    def one(at: Any) -> TimeAtRisk:
        keep = at & known
        return TimeAtRisk(
            events=int(event[keep].sum()),
            person_time=float(time[keep].sum()),
            n=int(keep.sum()),
            time=time[keep],
            event=event[keep],
            late=int(late[keep].sum()),
        )

    if group is None:
        return one(np.ones(len(end), dtype=bool))
    return {name: one(code == i) for i, name in enumerate(names)}


CATALOGUE: tuple[Entry, ...] = (
    Entry(
        "Rate",
        "How many events are there per 100 patient-years?",
        "ts.stat.rate(28, 310, per=100)",
        '.add_rate("term", count="subjects", time="years", time_unit="years")',
        "PROC STDRATE, STAT=RATE, STRATA / STATS(CL=POISSON)",
        "poisson.test(28, 310)",
        ("incidence rate", "person-years", "exposure-adjusted", "EAIR", "Byar"),
    ),
    Entry(
        "Exact Poisson test",
        "Does a rate differ from a fixed value?",
        "ts.stat.poisson_test(28, 310, rate=5)",
        "",
        "",
        "poisson.test(28, 310, r = 0.05)",
        ("one-sample rate",),
    ),
    Entry(
        "Rate difference",
        "What is the difference between two rates per 100 patient-years?",
        "ts.stat.rate_difference([28, 12], [310, 295])",
        '.add_comparison("rate difference (ci)", reference="Placebo")',
        "PROC STDRATE, STAT=RATE EFFECT=DIFF",
        "ratesci::scoreci(distrib = 'poi', skew = FALSE)",
        ("Miettinen-Nurminen", "incidence rate difference"),
    ),
    Entry(
        "Rate ratio",
        "What is the ratio of two rates?",
        "ts.stat.rate_ratio([28, 12], [310, 295])",
        '.add_comparison("rate ratio (ci)", reference="Placebo")',
        "PROC STDRATE, STAT=RATE EFFECT=RATIO",
        "poisson.test(c(28, 12), c(310, 295))",
        ("incidence rate ratio", "IRR", "relative risk", "mid-p"),
    ),
    Entry(
        "Rate ratio over strata",
        "What is the rate ratio when both groups are compared within strata?",
        "ts.stat.stratified_rate_ratio([[8, 3], [20, 9]], [[90, 85], [220, 210]])",
        "",
        "PROC STDRATE, METHOD=MH STAT=RATE",
        "metafor::rma.mh(measure = 'IRR')",
        ("Mantel-Haenszel", "adjusted rate ratio"),
    ),
    Entry(
        "Time at risk",
        "How long were the subjects at risk until their first event?",
        "ts.stat.time_at_risk(first_event, follow_up)",
        "",
        "a DATA step",
        "",
        ("person-years", "patient-years", "exposure", "EAIR"),
    ),
)
