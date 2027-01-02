"""Time to an event: curves, tests, hazard ratios, restricted means.

Everywhere ``event`` is 1 (or True) if the event happened and 0 if the subject was
censored, meaning still without the event when last seen.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import stats

from .._errors import InputError, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._cox import TIES, fit_cox, named_ties, snap
from ._input import Floats, confidence_level, numbers
from ._show import Several, Shown

__all__ = [
    "Curve",
    "LifeTable",
    "MeanCurve",
    "follow_up",
    "hazard_ratio",
    "kaplan_meier",
    "life_table",
    "log_rank",
    "log_rank_one_sample",
    "mean_events",
    "proportional_hazards",
    "recurrent_ratio",
    "rmst",
    "survival_difference",
    "survival_quantile_difference",
    "win_ratio",
]

Ints = NDArray[np.int64]
NAN = float("nan")
FLAT = 1e-9
"""A curve this close to 0.5 stands at 0.5. The computer rarely has it exactly."""
CONF_TYPES = ("log-log", "log", "plain")
SIDES = ("two-sided", "less", "greater")


# ---- Reading what the user gives ----


def labels(values: Any) -> tuple[Ints, list[Any]]:
    """A code for each row and the sorted labels. Missing is -1.

    Several variables, as a table, make one label for each different row.
    """
    if (columns := _columns(values)) is not None:
        values = list(zip(*(c.to_list() for c in columns.values()), strict=True))
    if hasattr(values, "to_list"):
        values = values.to_list()
    elif isinstance(values, np.ndarray) and values.ndim > 1:
        values = [tuple(v) for v in values.tolist()]
    elif isinstance(values, np.ndarray):
        values = values.tolist()
    if isinstance(values, str) or not isinstance(values, Iterable):
        raise InputError(f"Give one label for each subject, not {values!r}.")
    items: list[Any] = [None if _gone(v) else v for v in values]
    items = [v.item() if isinstance(v, np.number | np.bool_) else v for v in items]
    try:
        known = {v for v in items if v is not None}
    except TypeError:
        raise InputError(
            "Give one label for each subject. For several variables: list(zip(a, b))."
        ) from None
    try:
        names = sorted(known)
    except TypeError:
        names = sorted(known, key=str)
    place = {v: i for i, v in enumerate(names)}
    codes = [-1 if v is None else place[v] for v in items]
    return np.array(codes, dtype=np.int64), names


def _columns(table: Any) -> dict[str, Any] | None:
    """The variables of a pandas or Polars data frame. ``None`` for anything else."""
    if not hasattr(table, "columns") or not hasattr(table, "to_dict"):
        return None
    return {str(name): table[name] for name in table.columns}


def _gone(value: Any) -> bool:
    if isinstance(value, tuple):
        return any(_gone(v) for v in value)
    if value is None or type(value).__name__ in ("NAType", "NaTType"):
        return True
    return isinstance(value, float | np.floating) and bool(value != value)


def two_groups(group: Any, reference: Any, name: str = "group") -> tuple[Ints, str]:
    """1 for the first group (treated), 0 for the one that it is compared with."""
    code, names = labels(group)
    if reference is None:
        if set(names) <= {0, 1}:
            as_number = np.array([int(v) for v in names] or [0], dtype=np.int64)
            return np.where(code < 0, -1, as_number[code]), "1 against 0"
        raise InputError(
            f"{name} must be 1 for the group of interest and 0 for the other one, "
            f"or say which group to compare with: reference={names[-1]!r}."
        )
    if reference not in names:
        shown = ", ".join(map(repr, names[:12]))
        raise InputError(f"reference= {reference!r} is not in {name}. There: {shown}.")
    if len(names) > 2:
        raise InputError(f"{name} has {len(names)} groups. Compare two at a time.")
    base = names.index(reference)
    other = next((n for n in names if n != reference), None)
    return np.where(code < 0, -1, code != base), f"{other} against {reference}"


def _both_names(names: list[Any], reference: Any) -> list[Any]:
    """What the user calls the groups 0 and 1 of ``two_groups``."""
    if reference is None:
        return names if len(names) == 2 else [0, 1]
    first = next((n for n in names if n != reference), None)
    return [names[names.index(reference)], first]


def read(
    time: Any, event: Any, *codes: Ints, others: Sequence[Floats] = ()
) -> tuple[Floats, Floats, list[Ints], list[Floats]]:
    """Times and events, checked, without the rows where something is missing."""
    t = numbers(time, "time", keep_missing=True)
    d = numbers(event, "event", keep_missing=True)
    columns: list[Any] = [t, d, *codes, *others]
    sizes = {len(c) for c in columns}
    if len(sizes) > 1:
        raise InputError(f"The variables have different lengths: {sorted(sizes)}.")
    keep = ~(np.isnan(t) | np.isnan(d))
    for c in codes:
        keep &= c >= 0
    for o in others:
        keep &= ~np.isnan(o)
    t, d = t[keep], d[keep]
    if (t < 0).any():
        raise InputError(f"A time is negative ({t.min():g}). Times start at 0.")
    if not np.isfinite(t).all():
        raise InputError("A time is infinite.")
    if ((d != 0) & (d != 1)).any():
        raise InputError("event must be 1 for an event and 0 for censored.")
    return snap(t), d, [c[keep] for c in codes], [o[keep] for o in others]


def matrix(covariates: Any) -> list[Floats]:
    """Covariates as variables: a dict, a list of variables, or a table of numbers."""
    if covariates is None:
        return []
    covariates = _columns(covariates) or covariates
    if isinstance(covariates, dict):
        covariates = list(covariates.values())
    if isinstance(covariates, np.ndarray) and covariates.ndim == 2:
        covariates = list(covariates.T)
    many = isinstance(covariates, list | tuple) and all(
        not np.isscalar(c) and c is not None for c in covariates
    )
    columns = covariates if many else [covariates]
    return [numbers(c, "covariates", keep_missing=True) for c in columns]


def _z(confidence: float) -> float:
    return float(stats.norm.ppf((1 + confidence) / 2))


# ---- The curve ----


@dataclass(frozen=True, eq=False, repr=False)
class Curve(Shown):
    """A Kaplan-Meier curve: one row for each time, the first at time 0."""

    time: Floats
    at_risk: Floats
    """Subjects still followed just before this time."""
    events: Floats
    censored: Floats
    survival: Floats
    """The proportion without the event, from this time on."""
    std_error: Floats
    """Greenwood. ``nan`` once nobody is left."""
    conf_low: Floats
    conf_high: Floats
    confidence: float
    conf_type: str

    @property
    def n(self) -> int:
        """Number of subjects."""
        return int(self.at_risk[0])

    @property
    def total_events(self) -> int:
        """Number of events."""
        return int(self.events.sum())

    def quantile(self, p: float) -> Answer:
        """The time by which a proportion ``p`` had the event, as SAS LIFETEST.

        The first time when the curve is below ``1 - p``. If the curve stands
        exactly at ``1 - p`` for a while: the middle of that step. The limits
        follow the same rule on the limits of the curve. ``nan`` if not reached.
        """
        if not 0 < p < 1:
            raise InputError(f"A quantile is a proportion such as 0.5, not {p!r}.")
        inside = ((self.survival > 0) & (self.survival < 1)).any()
        gone = self.survival <= 0
        low, high = (
            np.where(gone, 0.0, c) if inside else np.ones_like(c)
            for c in (self.conf_low, self.conf_high)
        )
        reached = _first_below(self.time, self.survival, 1 - p)
        name = "median time" if p == 0.5 else f"time until {100 * p:g}%"
        return Answer(
            measure=name,
            estimate=reached,
            conf_low=_first_below(self.time, low, 1 - p),
            conf_high=_first_below(self.time, high, 1 - p),
            confidence=self.confidence,
            conf_method=self.conf_type,
            method="Kaplan-Meier",
            n=self.n,
            note=None
            if reached == reached
            else "Not reached: the curve does not fall to this level.",
        )

    def median(self) -> Answer:
        """The time by which half of the subjects had the event."""
        return self.quantile(0.5)

    def at(self, times: float | Sequence[float]) -> list[Answer]:
        """The proportion without the event at each of these times.

        After the last subject: 0 if that one had the event, else ``nan``. At time 0
        the whole group is known to be without the event, so the limits are 1 and 1.
        Later, but before the first event, there is no interval.
        """
        return Several(self._at(t) for t in _times(times))

    def _at(self, t: float) -> Answer:
        out = Answer(
            measure=f"survival at {t:g}",
            confidence=self.confidence,
            conf_method=self.conf_type,
            method="Kaplan-Meier",
            n=self.n,
        )
        last = self.survival[-1]
        if not self.n or (t > self.time[-1] and last > 0):
            return out.with_(
                estimate=NAN,
                std_error=NAN,
                conf_low=NAN,
                conf_high=NAN,
                note="No subject was followed for that long.",
            )
        i = int(np.searchsorted(self.time, t, side="right")) - 1
        s = float(self.survival[i])
        limits, note = (float(self.conf_low[i]), float(self.conf_high[i])), None
        if s in (0.0, 1.0):
            limits = (1.0, 1.0) if t == 0 and s == 1 else (NAN, NAN)
            note = (
                "All events occurred before."
                if s == 0
                else "No events up to this time."
            )
        return out.with_(
            estimate=s,
            std_error=float(self.std_error[i]),
            conf_low=limits[0],
            conf_high=limits[1],
            note=note,
            more={"at_risk": int(self.at_risk_at([t])[0])},
        )

    def at_risk_at(self, times: float | Sequence[float]) -> Ints:
        """How many subjects are still followed just before each time."""
        i = np.searchsorted(self.time, _times(times), side="left")
        # A time 0 has two rows if somebody left at once. Both hold all subjects.
        left = np.append(self.at_risk, 0.0)
        return np.asarray(left[i], dtype=np.int64)

    def mean_until(self, until: float, *, bias_corrected: bool = False) -> Answer:
        """The mean time without the event until ``until`` (RMST).

        The area under the curve. ``bias_corrected=True`` is the option ``BC`` of
        SAS, the factor m / (m - 1) for m events.
        """
        if not until > 0:
            raise InputError(f"until= must be above 0, not {until!r}.")
        out = Answer(
            measure=f"mean time until {until:g}",
            confidence=self.confidence,
            conf_method="Wald",
            method="restricted mean",
            n=self.n,
        )
        if not self.n or (until > self.time[-1] and self.survival[-1] > 0):
            return out.with_(
                estimate=NAN,
                std_error=NAN,
                conf_low=NAN,
                conf_high=NAN,
                note=f"No subject was followed until {until:g}.",
            )
        use = self.time <= until
        t, s = self.time[use], self.survival[use]
        d, y = self.events[use], self.at_risk[use]
        pieces = s * np.diff(np.append(t, until))
        after = np.cumsum(pieces[::-1])[::-1]
        ok = (d > 0) & (y > d)
        variance = float((after[ok] ** 2 * d[ok] / (y[ok] * (y[ok] - d[ok]))).sum())
        m = d.sum()
        if bias_corrected:
            variance = variance * m / (m - 1) if m > 1 else NAN
        mean, se = float(pieces.sum()), float(np.sqrt(variance))
        se = se if se > 0 else NAN
        half = _z(self.confidence) * se
        return out.with_(
            estimate=mean, std_error=se, conf_low=mean - half, conf_high=mean + half
        )

    def steps(self) -> tuple[Floats, Floats]:
        """Corners of the curve, for drawing it."""
        x = np.repeat(self.time, 2)[1:]
        return x, np.repeat(self.survival, 2)[:-1]


def _times(times: Any) -> Floats:
    t = numbers([times] if np.isscalar(times) else times, "times")
    if (t < 0).any():
        raise InputError("A time is negative. Times start at 0.")
    return t


def _first_below(time: Floats, level: Floats, wanted: float) -> float:
    """First time when ``level`` is below; the middle if it stands there before."""
    below = np.flatnonzero(level < wanted - FLAT)
    if not len(below):
        return NAN
    end = float(time[below[0]])
    at = np.flatnonzero(np.abs(level[: below[0]] - wanted) <= FLAT)
    return (float(time[at[0]]) + end) / 2 if len(at) else end


def _table(t: Floats, d: Floats) -> tuple[Floats, Floats, Floats, Floats]:
    """For each different time: the time, at risk, events, censored."""
    times, code = np.unique(t, return_inverse=True)
    both = np.bincount(code, minlength=len(times)).astype(float)
    events = np.bincount(code, d, len(times))
    return times, np.cumsum(both[::-1])[::-1], events, both - events


def kaplan_meier(
    time: ArrayLike,
    event: ArrayLike,
    *,
    conf_type: str = "log-log",
    confidence: float = 0.95,
) -> Curve:
    """Estimate the Kaplan-Meier curve with its confidence limits.

    As SAS ``PROC LIFETEST``. ``conf_type`` is the scale of the limits, ``CONFTYPE=`` in
    SAS:

    - ``"log-log"`` (``LOGLOG``): the limits are always between 0 and 1. The default,
      there too.
    - ``"log"`` (``LOG``): can pass 1.
    - ``"plain"`` (``LINEAR``): the curve plus and minus 1.96 standard errors. Can pass
      0 and 1.

    Limits that pass 0 or 1 are cut there. The choice also changes the interval of the
    median.
    """
    one_of(conf_type, CONF_TYPES, "conf_type")
    level = confidence_level(confidence)
    t, d, _, _ = read(time, event)
    return _curve(t, d, conf_type, level)


def _curve(t: Floats, d: Floats, conf_type: str, level: float) -> Curve:
    times, y, e, c = _table(t, d)
    s = np.cumprod(1 - e / y)
    with np.errstate(divide="ignore", invalid="ignore"):
        greenwood = np.cumsum(e / (y * (y - e)))
        root = np.sqrt(greenwood)
        z = _z(level)
        if conf_type == "log-log":
            wide = np.exp(z * root / np.abs(np.log(s)))
            low, high = s**wide, s ** (1 / wide)
        elif conf_type == "log":
            low, high = s * np.exp(-z * root), s * np.exp(z * root)
        else:
            low, high = s - z * s * root, s + z * s * root
        se = s * root
    low, high = np.clip(low, 0, 1), np.clip(high, 0, 1)
    low[s == 1] = high[s == 1] = 1
    for a in (se, low, high):
        a[s <= 0] = np.nan
    first = float(len(t))

    def start(a: Floats, value: float) -> Floats:
        return np.concatenate([[value], a])

    return Curve(
        time=start(times, 0),
        at_risk=start(y, first),
        events=start(e, 0),
        censored=start(c, 0),
        survival=start(s, 1),
        std_error=start(se, 0),
        conf_low=start(low, 1),
        conf_high=start(high, 1),
        confidence=level,
        conf_type=conf_type,
    )


def follow_up(
    time: ArrayLike,
    event: ArrayLike,
    *,
    conf_type: str = "log-log",
    confidence: float = 0.95,
) -> Answer:
    """Estimate the median follow-up time with the reverse Kaplan-Meier method.

    Events and censoring change places: a subject with an event could have been
    followed longer. Schemper and Smith (1996), Controlled Clinical Trials 17.
    """
    one_of(conf_type, CONF_TYPES, "conf_type")
    level = confidence_level(confidence)
    t, d, _, _ = read(time, event)
    curve = _curve(t, 1 - d, conf_type, level)
    return curve.median().with_(
        measure="median follow-up",
        method="reverse Kaplan-Meier",
        more={p: curve.quantile(q).estimate for p, q in (("q1", 0.25), ("q3", 0.75))},
    )


# ---- Log-rank and its family ----

WEIGHTS = (
    "log-rank",
    "wilcoxon",
    "tarone-ware",
    "peto",
    "modified peto",
    "fleming-harrington",
)
_TITLES = {
    "log-rank": "log-rank test",
    "wilcoxon": "Gehan-Breslow-Wilcoxon test",
    "tarone-ware": "Tarone-Ware test",
    "peto": "Peto-Peto test",
    "modified peto": "modified Peto-Peto test",
}


def log_rank(
    time: ArrayLike,
    event: ArrayLike,
    group: ArrayLike,
    *,
    strata: ArrayLike | None = None,
    method: str = "log-rank",
    rho: float | None = None,
    gamma: float | None = None,
    trend: bool = False,
    scores: Sequence[float] | None = None,
    reference: Any = None,
    alternative: str = "two-sided",
) -> Answer:
    """Compare survival curves with the log-rank test and related tests.

    As SAS ``STRATA group / TEST=`` or, with strata,
    ``STRATA strata / GROUP=group TEST=``. ``method`` is the weight of each event time:

    - ``"log-rank"``: 1 for all times. The default.
    - ``"wilcoxon"`` (Gehan-Breslow): the number at risk. Early events count more, and
      how much depends on the censoring too.
    - ``"tarone-ware"``: the square root of the number at risk, between the first two.
    - ``"peto"``: an estimate of the survival. Early events count more.
    - ``"modified peto"``: the same, multiplied by n / (n + 1) for n subjects at risk.
    - ``"fleming-harrington"``: S^rho * (1 - S)^gamma, with the survival S just before
      each time. ``rho=1`` looks at early differences, ``gamma=1`` at late ones, and
      both together at the middle. ``survdiff(rho=1)`` of R is ``rho=1``.

    ``trend=True`` tests for an order of the groups. Its scores are the values of a
    numeric ``group``, or 1, 2, 3 in sorted order, or ``scores=``. The statistic is z:
    above 0 if there are more events with higher scores.

    ``alternative="less"`` (two groups) asks if the first group has fewer events than
    the ``reference=`` group, ``"greater"`` if it has more. The statistic is then z,
    below 0 for fewer events.
    """
    one_of(method, WEIGHTS, "method")
    one_of(alternative, SIDES, "alternative")
    if method == "fleming-harrington" and rho is None and gamma is None:
        raise InputError(
            'method="fleming-harrington" needs rho= or gamma=. rho=0, gamma=1 looks '
            "at late differences, rho=1, gamma=0 at early ones."
        )
    rho, gamma = rho or 0, gamma or 0
    if rho < 0 or gamma < 0:
        raise InputError("rho= and gamma= must be 0 or above.")
    if (rho or gamma) and method != "fleming-harrington":
        raise InputError('rho= and gamma= belong to method="fleming-harrington".')
    if scores is not None and not trend:
        raise InputError("scores= belong to the test for trend. Add trend=True.")
    if reference is not None and (trend or alternative == "two-sided"):
        raise InputError(
            'reference= belongs to alternative="less" or "greater" with two groups. '
            "Without a side the test has no first group."
        )
    code, names = labels(group)
    first = 1
    if alternative != "two-sided" and not trend:
        code, _ = two_groups(group, reference)
        names = _both_names(names, reference)
    block = np.zeros(len(code), dtype=np.int64) if strata is None else labels(strata)[0]
    t, d, (code, block), _ = read(time, event, code, block)
    k = len(names)
    u, v, seen, expected = np.zeros(k), np.zeros((k, k)), np.zeros(k), np.zeros(k)
    for b in np.unique(block):
        at = block == b
        part = _weighted_ranks(t[at], d[at], code[at], k, method, rho, gamma)
        u, v = u + part[0], v + part[1]
        seen, expected = seen + part[2], expected + part[3]
    title = _TITLES.get(method, f"Fleming-Harrington ({rho:g}, {gamma:g}) test")
    if strata is not None:
        title = "stratified " + title
    out = Answer(
        measure="difference of survival curves",
        method=title,
        n=len(t),
        more={
            "groups": names,
            "observed": seen.tolist(),
            "expected": expected.tolist(),
        },
    )
    if trend:
        return _trend(out, u, v, names, scores, alternative)
    value, df = _rank_quadratic(u, v)
    if alternative != "two-sided":
        spread = np.sqrt(v[first, first])
        z = float(u[first] / spread) if spread > 0 else NAN
        p = stats.norm.cdf(z) if alternative == "less" else stats.norm.sf(z)
        return out.with_(
            statistic=z,
            p_value=float(p),
            method=title.replace("test", "one-sided test"),
        )
    return out.with_(
        statistic=value,
        df=float(df),
        p_value=float(stats.chi2.sf(value, df)) if df else NAN,
    )


def _weighted_ranks(
    t: Floats, d: Floats, code: Ints, k: int, method: str, rho: float, gamma: float
) -> tuple[Floats, Floats, Floats, Floats]:
    """Weighted observed minus expected events of each group, and the covariance."""
    times, place = np.unique(t, return_inverse=True)
    m = len(times)
    cell = place * k + code
    both = np.bincount(cell, minlength=m * k).reshape(m, k).astype(float)
    died = np.bincount(cell, d, m * k).reshape(m, k)
    risk = np.cumsum(both[::-1], axis=0)[::-1]
    use = died.sum(1) > 0
    died, risk = died[use], risk[use]
    dj, y = died.sum(1), risk.sum(1)
    w = _weight(dj, y, method, rho, gamma)
    share = risk / y[:, None]
    u = (w[:, None] * (died - dj[:, None] * share)).sum(0)
    with np.errstate(divide="ignore", invalid="ignore"):
        size = np.where(y > 1, w**2 * dj * (y - dj) / (y - 1), 0.0)
    v = np.diag((size[:, None] * share).sum(0)) - (share * size[:, None]).T @ share
    return u, v, died.sum(0), (dj[:, None] * share).sum(0)


def _weight(d: Floats, y: Floats, method: str, rho: float, gamma: float) -> Floats:
    if method == "wilcoxon":
        return y
    if method == "tarone-ware":
        return np.asarray(np.sqrt(y))
    if method in ("peto", "modified peto"):
        near = np.cumprod(1 - d / (y + 1))
        return np.asarray(near if method == "peto" else near * y / (y + 1))
    if method == "fleming-harrington":
        before = np.append(1.0, np.cumprod(1 - d / y))[: len(y)]
        return np.asarray(before**rho * (1 - before) ** gamma)
    return np.ones(len(y))


def _rank_quadratic(u: Floats, v: Floats) -> tuple[float, int]:
    """U' V^- u and the rank of V."""
    size = np.sqrt(np.diag(v))
    use = size > 1e-9 * max(size.max(initial=0), 1e-300)
    if use.sum() < 2:
        return NAN, 0
    s = size[use]
    corr = v[np.ix_(use, use)] / np.outer(s, s)
    value, vectors = np.linalg.eigh(corr)
    keep = value > 1e-9
    along = vectors[:, keep].T @ (u[use] / s)
    return float((along**2 / value[keep]).sum()), int(keep.sum())


def _trend(
    out: Answer,
    u: Floats,
    v: Floats,
    names: list[Any],
    scores: Sequence[float] | None,
    alternative: str,
) -> Answer:
    if scores is not None:
        a = np.asarray(scores, dtype=np.float64)
        if len(a) != len(names):
            raise InputError(f"scores= needs one number for each of {names}.")
    elif all(isinstance(n, int | float) for n in names):
        a = np.array(names, dtype=np.float64)
    else:
        a = np.arange(1, len(names) + 1, dtype=np.float64)
    a = a - a.mean() if len(a) else a
    var = float(a @ v @ a)
    z = float(a @ u) / np.sqrt(var) if var > 1e-12 * max(np.trace(v), 1e-300) else NAN
    p = {
        "two-sided": 2 * stats.norm.sf(abs(z)),
        "less": stats.norm.cdf(z),
        "greater": stats.norm.sf(z),
    }[alternative]
    return out.with_(
        statistic=float(z), p_value=float(p), method=f"{out.method} for trend"
    )


def log_rank_one_sample(
    time: ArrayLike,
    event: ArrayLike,
    *,
    median: float | None = None,
    cumulative_hazard: Callable[[Floats], Any] | None = None,
    alternative: str = "two-sided",
) -> Answer:
    """Compare the survival of one group with a known curve.

    ``median=`` stands for an exponential curve with that median. For another curve
    give ``cumulative_hazard=``, a function of time: minus the log of the survival.
    The statistic is (observed - expected) / sqrt(expected), Breslow (1975),
    International Statistical Review 43. ``"less"`` means fewer events than known.
    """
    one_of(alternative, SIDES, "alternative")
    if (median is None) == (cumulative_hazard is None):
        raise InputError("Give median= or cumulative_hazard=, one of the two.")
    t, d, _, _ = read(time, event)
    if cumulative_hazard is None:
        assert median is not None
        if not median > 0:
            raise InputError(f"median= must be above 0, not {median!r}.")
        hazard = np.log(2) * t / median
    else:
        hazard = np.asarray(cumulative_hazard(t), dtype=np.float64)
    observed, expected = float(d.sum()), float(hazard.sum())
    z = (observed - expected) / np.sqrt(expected) if expected > 0 else NAN
    p = {
        "two-sided": 2 * stats.norm.sf(abs(z)),
        "less": stats.norm.cdf(z),
        "greater": stats.norm.sf(z),
    }[alternative]
    return Answer(
        measure="ratio of observed to expected events",
        estimate=observed / expected if expected > 0 else NAN,
        statistic=float(z),
        p_value=float(p),
        method="one-sample log-rank test",
        n=len(t),
        more={"observed": observed, "expected": expected},
    )


# ---- Hazard ratio ----

_TESTS = ("wald", "score", "likelihood ratio")


def hazard_ratio(
    time: ArrayLike,
    event: ArrayLike,
    treated: ArrayLike,
    *,
    strata: ArrayLike | None = None,
    ties: str = "efron",
    covariates: ArrayLike | Mapping[str, ArrayLike] | None = None,
    test: str = "wald",
    reference: Any = None,
    confidence: float = 0.95,
) -> Answer:
    """Estimate the hazard ratio of two groups with a Cox model.

    The hazard in the treated group divided by that in the other group.

    ``treated`` is 1 or 0, or labels with ``reference=`` for the group to divide by.
    From a Cox model, as SAS ``PROC PHREG``. ``ties`` says how events at the same time
    count:

    - ``"efron"``: a close approximation of ``"exact"``. The default.
    - ``"breslow"``: a simple approximation. The default of SAS.
    - ``"exact"``: the true times differ, but their order is not known.
    - ``"discrete"``: the events happened at the same time. R calls it "exact".

    Without events at the same time all four give the same.

    ``test`` is the way to the p-value:

    - ``"wald"``: the estimate divided by its standard error. The default. It agrees
      with the interval.
    - ``"score"``: without ties and covariates, the ``log_rank`` test.
    - ``"likelihood ratio"``: compares the models with and without the group.

    The interval is always the Wald one. If one group has no event, the ratio is
    ``nan``, and the score and likelihood ratio tests still give a p-value.
    """
    one_of(test, _TESTS, "test")
    level = confidence_level(confidence)
    code, compared = two_groups(treated, reference, "treated")
    block = np.zeros(len(code), dtype=np.int64) if strata is None else labels(strata)[0]
    t, d, (code, block), extra = read(
        time, event, code, block, others=matrix(covariates)
    )
    x = np.column_stack([code.astype(float), *extra])
    fit = fit_cox(t, d, x, strata=block, ties=ties)
    checked = {
        "wald": fit.wald,
        "score": fit.score,
        "likelihood ratio": fit.likelihood_ratio,
    }[test]([0])
    how = "Cox model, "
    how += f"{named_ties(ties)} method for ties"
    if strata is not None:
        how = "stratified " + how
    return _ratio(
        float(fit.coef[0]), float(np.sqrt(fit.cov[0, 0])), level, "hazard ratio"
    ).with_(
        statistic=checked.statistic,
        df=1.0,
        p_value=checked.p_value,
        method=f"{checked.method}, {how}",
        n=fit.n,
        note=fit.note,
        more={
            "log_estimate": float(fit.coef[0]),
            "log_std_error": float(np.sqrt(fit.cov[0, 0])),
            "events": fit.events,
            "compared": compared,
        },
    )


def _ratio(log: float, se: float, level: float, measure: str) -> Answer:
    """A ratio with its Wald interval on the log scale."""
    half = _z(level) * se
    return Answer(
        measure=measure,
        estimate=float(np.exp(log)),
        conf_low=float(np.exp(log - half)),
        conf_high=float(np.exp(log + half)),
        confidence=level,
        conf_method="Wald, log scale",
        more={"log_estimate": log, "log_std_error": se},
    )


def _wald(
    estimate: float, se: float, level: float, measure: str, **more: Any
) -> Answer:
    """An estimate with its Wald interval and test against 0."""
    if not se > 0:
        se = NAN
    z = estimate / se
    half = _z(level) * se
    return Answer(
        measure=measure,
        estimate=estimate,
        std_error=se,
        conf_low=estimate - half,
        conf_high=estimate + half,
        confidence=level,
        conf_method="Wald",
        statistic=z,
        p_value=float(2 * stats.norm.sf(abs(z))),
        more=more,
    )


# ---- Two curves at one time, and the areas under them ----


def _two_curves(
    time: Any, event: Any, group: Any, reference: Any, conf_type: str, level: float
) -> tuple[Curve, Curve, str]:
    code, compared = two_groups(group, reference)
    t, d, (code,), _ = read(time, event, code)
    first, second = (
        _curve(t[code == g], d[code == g], conf_type, level) for g in (1, 0)
    )
    return first, second, compared


def rmst(
    time: ArrayLike,
    event: ArrayLike,
    group: ArrayLike,
    until: float,
    *,
    measure: str = "difference",
    reference: Any = None,
    confidence: float = 0.95,
) -> Answer:
    """Compare the restricted mean survival time of two groups (RMST).

    This is the mean time without the event until ``until``.

    The group with 1 minus the group with 0, or with ``measure="ratio"`` divided by
    it. ``group`` can hold labels, with ``reference=`` for the second group. As SAS
    ``PROC LIFETEST RMST(TAU=)`` with ``STRATA / DIFF``. The ratio has its interval
    on the log scale: Royston and Parmar (2013), BMC Medical Research Methodology 13.
    ``more`` holds the mean of each group.
    """
    one_of(measure, ("difference", "ratio"), "measure")
    level = confidence_level(confidence)
    a, b, compared = _two_curves(time, event, group, reference, "log-log", level)
    first, second = a.mean_until(until), b.mean_until(until)
    m1, m2, s1, s2 = (
        float(v or 0) if v is not None else NAN
        for v in (first.estimate, second.estimate, first.std_error, second.std_error)
    )
    # A group without an event until then has a spread of 0, not an unknown one.
    s1, s2 = (
        0.0 if m == m and not c.events[c.time <= until].any() else s
        for c, m, s in ((a, m1, s1), (b, m2, s2))
    )
    more = {"first": first, "second": second, "compared": compared}
    note = first.note or second.note
    if measure == "difference":
        name = f"difference in mean time until {until:g}"
        out = _wald(m1 - m2, float(np.hypot(s1, s2)), level, name)
    else:
        name = f"ratio of mean times until {until:g}"
        log = _wald(
            float(np.log(m1 / m2)) if m1 > 0 and m2 > 0 else NAN,
            float(np.hypot(s1 / m1, s2 / m2)) if m1 > 0 and m2 > 0 else NAN,
            level,
            name,
        )
        out = _ratio(log.estimate or 0.0, log.std_error or 0.0, level, name).with_(
            statistic=log.statistic, p_value=log.p_value
        )
    return out.with_(
        method="restricted mean, Wald test",
        n=a.n + b.n,
        note=note,
        more=out.more | more,
    )


def survival_difference(
    time: ArrayLike,
    event: ArrayLike,
    group: ArrayLike,
    at: float,
    *,
    reference: Any = None,
    confidence: float = 0.95,
) -> Answer:
    """Compare the survival of two groups at one time.

    The proportion without the event, first group minus the second.

    Kaplan-Meier with the variance of Greenwood in each group, and a Wald interval.
    """
    level = confidence_level(confidence)
    a, b, compared = _two_curves(time, event, group, reference, "log-log", level)
    first, second = a.at(at)[0], b.at(at)[0]
    p1, p2 = (float(NAN if x.estimate is None else x.estimate) for x in (first, second))
    s1, s2 = (
        0.0 if p in (0.0, 1.0) else float(x.std_error or 0)
        for p, x in ((p1, first), (p2, second))
    )
    out = _wald(p1 - p2, float(np.hypot(s1, s2)), level, f"difference at {at:g}")
    unknown = p1 != p1 or p2 != p2
    return out.with_(
        method="Kaplan-Meier, Wald test",
        n=a.n + b.n,
        note="In one group, no subject was followed for that long."
        if unknown
        else None,
        more={"first": first, "second": second, "compared": compared},
    )


def survival_quantile_difference(
    time: ArrayLike,
    event: ArrayLike,
    group: ArrayLike,
    p: float = 0.5,
    *,
    reference: Any = None,
    window: float | None = None,
    confidence: float = 0.95,
) -> Answer:
    """Compare the median time of two groups, or another quantile.

    The time by which a proportion ``p`` had the event, first group minus the second.
    ``p=0.5`` is the median and ``p=0.25`` the first quartile.

    The interval is that of Kosorok (1999), "Two-sample quantile tests under general
    conditions", Biometrika 86:909-921. The standard error of a quantile is the one of
    the curve at that time (Greenwood), divided by the density of the events around it.
    The density is a mean over a window of time with a triangular weight. Without
    ``window=`` its width is ``2 * (Q3 - Q1) / n ** 0.2`` in each group, as in the
    paper. If a group does not reach its third quartile, this width is unknown, and so
    is the interval. Then write the width yourself, in units of time: ``window=6``.

    There is no p-value: ``log_rank`` compares the whole curves.
    """
    level = confidence_level(confidence)
    number = isinstance(window, int | float) and not isinstance(window, bool)
    if window is not None and not (number and 0 < window < np.inf):
        raise InputError(f"window= is a time above 0, such as 6, not {window!r}.")
    a, b, compared = _two_curves(time, event, group, reference, "log-log", level)
    first, second = a.quantile(p), b.quantile(p)
    gap = float(first.estimate or 0) - float(second.estimate or 0)
    errors = [_quantile_error(c, p, window) for c in (a, b)]
    name = "medians" if p == 0.5 else f"times until {100 * p:g}%"
    note = None
    if gap != gap:
        note = "Not reached in one group: its curve does not fall to this level."
    elif any(e != e for e in errors):
        note = (
            "The interval is unknown: too few events around this time, or a group "
            "does not reach its third quartile. Write the window of time to look at, "
            "such as window=6."
        )
    out = _wald(gap, float(np.hypot(*errors)), level, f"difference in {name}")
    return out.with_(
        conf_method="Kosorok",
        statistic=None,
        p_value=None,
        method="Kaplan-Meier",
        n=a.n + b.n,
        note=note,
        more={"first": first, "second": second, "compared": compared},
    )


def _quantile_error(c: Curve, p: float, window: float | None) -> float:
    """The standard error of a quantile: formulas 3 and 4 of Kosorok (1999)."""
    q, q1, q3 = (float(c.quantile(x).estimate or 0) for x in (p, 0.25, 0.75))
    if not c.n or q != q:
        return NAN
    width = window or 2 * (q3 - q1) * c.n**-0.2
    if not width > 0:
        return NAN
    near = np.clip(1 - np.abs(q - c.time[1:]) / width, 0, None)
    density = float((near * -np.diff(c.survival)).sum()) / width
    i = int(np.searchsorted(c.time, q, side="right")) - 1
    return float(c.std_error[i]) / density if density > 0 else NAN


# ---- Is the hazard ratio the same over time ----

_TRANSFORMS = ("km", "rank", "identity", "log")


def proportional_hazards(
    time: ArrayLike,
    event: ArrayLike,
    covariates: ArrayLike | Mapping[str, ArrayLike],
    *,
    strata: ArrayLike | None = None,
    ties: str = "efron",
    transform: str = "km",
) -> list[Answer]:
    """Test whether a hazard ratio changes over time.

    One test for each variable, and one for all together.

    The score test for covariate times g(time), Grambsch and Therneau (1994), Biometrika
    81, as R ``cox.zph``. ``PROC PHREG ZPH`` of SAS uses an older form and gives other
    numbers. ``transform`` is g, the scale on which the ratio could change:

    - ``"km"``: 1 minus the Kaplan-Meier curve just before each time. The default.
    - ``"rank"``: the rank among all times, those of censored subjects too.
    - ``"identity"``: the time itself.
    - ``"log"``: the logarithm of the time. It stretches the start.

    The choice can change the p-value. A small p-value speaks against one hazard ratio
    for the whole time.
    """
    one_of(transform, _TRANSFORMS, "transform")
    one_of(ties, ("efron", "breslow"), "ties")
    covariates = _columns(covariates) or covariates
    columns = matrix(covariates) or [np.zeros(0)]
    names = (
        [str(k) for k in covariates]
        if isinstance(covariates, dict)
        else [f"covariate {i + 1}" for i in range(len(columns))]
    )
    t0 = numbers(time, "time", keep_missing=True)
    block = np.zeros(len(t0), dtype=np.int64) if strata is None else labels(strata)[0]
    t, d, (block,), columns = read(t0, event, block, others=columns)
    fit = fit_cox(t, d, np.column_stack(columns), strata=block, ties=ties)
    title = f"score test on scaled Schoenfeld residuals, {transform} of time"

    def answer(name: str, value: float, df: int) -> Answer:
        return Answer(
            measure=f"proportional hazards, {name}",
            statistic=value,
            df=float(df),
            p_value=float(stats.chi2.sf(value, df)) if df else NAN,
            method=title,
            n=len(t),
            note=fit.note,
        )

    everything = [*names, "all"]
    if not np.isfinite(fit.coef).all():
        return Several(answer(name, NAN, 0) for name in everything)
    g = _of_time(t, d, transform)
    problem = fit.problem
    g = g - g[d > 0].mean()
    score, own, cross = problem.drift(fit.coef, g)
    left = own - cross.T @ fit.cov @ cross
    size = np.diag(left)
    ok = size > 1e-9 * np.maximum(np.diag(own), 1e-300)
    single = np.where(ok, score**2 / np.where(ok, size, 1), NAN)
    value, df = _rank_quadratic(score, left) if len(score) > 1 else (single[0], 1)
    out = [answer(n, float(v), int(v == v)) for n, v in zip(names, single, strict=True)]
    return Several([*out, answer("all", float(value), df if value == value else 0)])


def _of_time(t: Floats, d: Floats, transform: str) -> Floats:
    if transform == "identity":
        return t
    if transform == "rank":
        return np.asarray(stats.rankdata(t), dtype=np.float64)
    if transform == "log":
        if (t[d > 0] <= 0).any():
            raise InputError('An event at time 0 has no log. Use transform="km".')
        return np.asarray(np.log(np.maximum(t, 1e-300)))
    times, y, e, _ = _table(t, d)
    before = np.append(1.0, np.cumprod(1 - e / y))[:-1]
    return np.asarray(1 - before[np.searchsorted(times, t)])


# ---- Life table ----


@dataclass(frozen=True, eq=False, repr=False)
class LifeTable(Shown):
    """An actuarial life table: one row for each interval, start included."""

    start: Floats
    end: Floats
    """``inf`` for the last interval."""
    events: Floats
    censored: Floats
    effective: Floats
    """At risk, where a subject censored in the interval counts as a half."""
    failure: Floats
    """The chance of an event in the interval, for those who reached it."""
    failure_se: Floats
    survival: Floats
    """The proportion without the event at the start of the interval."""
    std_error: Floats
    median_left: Floats
    """Median time still to go, for those who reached the interval."""
    median_left_se: Floats
    density: Floats
    density_se: Floats
    hazard: Floats
    hazard_se: Floats

    @property
    def at_risk(self) -> Floats:
        """How many subjects are still followed at the start of the interval."""
        return self.effective + self.censored / 2


def life_table(
    time: ArrayLike,
    event: ArrayLike,
    breaks: Sequence[float],
    *,
    counts: ArrayLike | None = None,
    closed: str = "left",
) -> LifeTable:
    """Estimate survival in intervals of time (life table).

    As SAS ``PROC LIFETEST METHOD=LT INTERVALS=``.

    ``breaks`` are the starts of the intervals: ``range(0, 16)``. 0 is added in
    front, and the last interval has no end. ``counts=`` says how many subjects each
    row stands for, as the statement ``FREQ``.

    ``closed=`` says which end of an interval belongs to it. With ``"left"`` an event at
    time 2 is in the interval from 2 on. With ``"right"`` it is in the one up to 2, as
    in "months 1 to 2". Time 0 is always in the first interval.
    """
    one_of(closed, ("left", "right"), "closed")
    many = [] if counts is None else [numbers(counts, "counts", keep_missing=True)]
    t, d, _, more = read(time, event, others=many)
    w = more[0] if more else np.ones(len(t))
    if (w < 0).any():
        raise InputError("counts= must not be negative.")
    edge = numbers(breaks, "breaks")
    if (np.diff(edge) <= 0).any() or (edge < 0).any():
        raise InputError("breaks must rise and start at 0 or later.")
    if not len(edge) or edge[0] > 0:
        edge = np.append(0.0, edge)
    k = len(edge)
    if closed == "left":
        place = np.searchsorted(edge, t, side="right") - 1
    else:
        place = np.maximum(np.searchsorted(edge, t, side="left") - 1, 0)
    died = np.bincount(place, w * d, k)
    gone = np.bincount(place, w * (1 - d), k)
    entered = np.cumsum((died + gone)[::-1])[::-1]
    n = entered - gone / 2
    width = np.append(np.diff(edge), np.inf)
    with np.errstate(divide="ignore", invalid="ignore"):
        q = np.where(n > 0, died / n, NAN)
        p = 1 - q
        s = np.append(1.0, np.cumprod(p))[:-1]
        running = np.append(0.0, np.cumsum(q / (n * p)))[:-1]
        s_se = s * np.sqrt(running)
        f = s * q / width
        f_se = np.where(q > 0, f * np.sqrt(running + p / (n * q)), NAN)
        h = 2 * q / (width * (1 + p))
        h_se = np.where(q > 0, h * np.sqrt((1 - (width * h / 2) ** 2) / (n * q)), NAN)
        left, left_se = _median_left(edge, width, s, f, n)
    for a in (f, f_se, h, h_se):
        a[-1] = NAN
    return LifeTable(
        start=edge,
        end=np.append(edge[1:], np.inf),
        events=died,
        censored=gone,
        effective=n,
        failure=q,
        failure_se=np.sqrt(q * p / np.where(n > 0, n, NAN)),
        survival=s,
        std_error=s_se,
        median_left=left,
        median_left_se=left_se,
        density=f,
        density_se=f_se,
        hazard=h,
        hazard_se=h_se,
    )


def _median_left(
    edge: Floats, width: Floats, s: Floats, f: Floats, n: Floats
) -> tuple[Floats, Floats]:
    out, se = np.full(len(s), NAN), np.full(len(s), NAN)
    for i in range(len(s)):
        half = s[i] / 2
        later = np.flatnonzero(s[i + 1 :] < half)
        if s[i] > 0 and len(later):
            j = i + int(later[0])
            out[i] = edge[j] - edge[i] + width[j] * (s[j] - half) / (s[j] - s[j + 1])
            se[i] = s[i] / (2 * f[j] * np.sqrt(n[i]))
    return out, se


# ---- Repeated events ----


@dataclass(frozen=True, eq=False, repr=False)
class MeanCurve(Shown):
    """The mean number of events for each subject, over time."""

    time: Floats
    at_risk: Floats
    events: Floats
    mean: Floats
    std_error: Floats
    """Robust: events of one subject may hang together."""
    conf_low: Floats
    conf_high: Floats
    confidence: float

    def at(self, time: float) -> Answer:
        """The mean number of events until ``time``."""
        i = int(np.searchsorted(self.time, time, side="right")) - 1
        known = time <= self.time[-1] and i >= 0
        value = [
            float(a[i]) if known else NAN
            for a in (self.mean, self.std_error, self.conf_low, self.conf_high)
        ]
        return Answer(
            measure=f"mean number of events until {time:g}",
            estimate=value[0],
            std_error=value[1],
            conf_low=value[2],
            conf_high=value[3],
            confidence=self.confidence,
            conf_method="log",
            method="Nelson-Aalen, robust variance",
            note=None if known else "No subject was followed for that long.",
        )


def _intervals(
    start: Any, stop: Any, event: Any, subject: Any, *codes: Ints, others: Any = ()
) -> tuple[Floats, Floats, Floats, Ints, list[Ints], list[Floats]]:
    begin = numbers(start, "start", keep_missing=True)
    who, _ = labels(subject)
    t, d, kept, more = read(stop, event, who, *codes, others=[begin, *others])
    begin = more[0]
    if (begin < 0).any():
        raise InputError("A start is negative. Times start at 0.")
    if (begin >= t).any():
        raise InputError("start must be before stop in every row.")
    both = snap(np.concatenate([t, begin]))
    who = kept[0]
    order = np.lexsort((both[len(t) :], who))
    s, e, w = both[len(t) :][order], both[: len(t)][order], who[order]
    if ((s[1:] < e[:-1]) & (w[1:] == w[:-1])).any():
        raise InputError("Two rows of one subject overlap in time.")
    return both[len(t) :], both[: len(t)], d, who, kept[1:], more[1:]


def mean_events(
    start: ArrayLike,
    stop: ArrayLike,
    event: ArrayLike,
    id: ArrayLike,
    *,
    confidence: float = 0.95,
) -> MeanCurve:
    """Estimate the mean number of events for each subject over time.

    This is the mean cumulative function.

    One row for each stretch of time of a subject: after ``start`` up to ``stop``,
    ``event`` is 1 if an event ends it. The Nelson-Aalen estimate with the robust
    variance of Lawless and Nadeau (1995), Technometrics 37. The interval is made on
    the log scale. As SAS ``PROC PHREG`` with ``BASELINE CMF=`` and
    ``COVS(AGGREGATE)``.
    """
    level = confidence_level(confidence)
    s, t, d, who, _, _ = _intervals(start, stop, event, id)
    times = np.unique(np.append(t, 0.0)) if len(t) else np.zeros(1)
    k = int(who.max()) + 1 if len(who) else 0
    risk = (
        len(t)
        - np.searchsorted(np.sort(t), times)
        - (len(s) - np.searchsorted(np.sort(s), times))
    )
    died = np.bincount(np.searchsorted(times, t), d, len(times))
    part = np.zeros(k)
    variance = np.zeros(len(times))
    for i in np.flatnonzero(died > 0):
        now = times[i]
        in_time = (s < now) & (now <= t)
        np.add.at(part, who[in_time], -died[i] / risk[i] ** 2)
        hit = in_time & (t == now) & (d > 0)
        np.add.at(part, who[hit], 1 / risk[i])
        variance[i] = part @ part
    # Between events the variance stays.
    last = np.maximum.accumulate(np.where(died > 0, np.arange(len(times)), 0))
    with np.errstate(divide="ignore", invalid="ignore"):
        mean = np.cumsum(np.where(risk > 0, died / np.maximum(risk, 1), 0.0))
        se = np.sqrt(variance[last])
        wide = np.exp(_z(level) * se / mean)
    unknown = ~(se > 0)
    low, high = np.where(unknown, NAN, mean / wide), np.where(unknown, NAN, mean * wide)
    return MeanCurve(
        time=times,
        at_risk=risk.astype(float),
        events=died,
        mean=mean,
        std_error=np.where(unknown, NAN, se),
        conf_low=low,
        conf_high=high,
        confidence=level,
    )


def recurrent_ratio(
    start: ArrayLike,
    stop: ArrayLike,
    event: ArrayLike,
    treated: ArrayLike,
    id: ArrayLike,
    *,
    covariates: ArrayLike | Mapping[str, ArrayLike] | None = None,
    strata: ArrayLike | None = None,
    ties: str = "efron",
    method: str = "lwyy",
    reference: Any = None,
    confidence: float = 0.95,
) -> Answer:
    """Compare the rate of repeated events in two groups by their ratio.

    The rate in the treated group divided by that in the other group.

    ``method`` changes the interval and the p-value, not the ratio:

    - ``"lwyy"``: the variance of Lin, Wei, Yang and Ying (2000), JRSS B 62, as SAS
      ``PROC PHREG COVS(AGGREGATE)`` with ``ID``. It allows for events of one subject
      that belong together. The default.
    - ``"andersen-gill"``: the variance of the model. It is right only if the events of
      a subject are independent of each other.

    SAS takes ``ties="breslow"`` if nothing is said.
    """
    one_of(method, ("lwyy", "andersen-gill"), "method")
    level = confidence_level(confidence)
    code, compared = two_groups(treated, reference, "treated")
    block = np.zeros(len(code), dtype=np.int64) if strata is None else labels(strata)[0]
    s, t, d, who, (code, block), extra = _intervals(
        start, stop, event, id, code, block, others=matrix(covariates)
    )
    x = np.column_stack([code.astype(float), *extra])
    robust = method == "lwyy"
    one_of(ties, TIES[:2] if robust else TIES, "ties")
    fit = fit_cox(
        t, d, x, start=s, strata=block, ties=ties, cluster=who if robust else None
    )
    cov = fit.cov if fit.robust_cov is None else fit.robust_cov
    b, se = float(fit.coef[0]), float(np.sqrt(cov[0, 0]))
    z = b / se if se > 0 else NAN
    out = _ratio(b, se, level, "rate ratio")
    names = {
        "lwyy": "Andersen-Gill model with robust variance (LWYY)",
        "andersen-gill": "Andersen-Gill model",
    }
    return out.with_(
        statistic=z**2,
        df=1.0,
        p_value=float(2 * stats.norm.sf(abs(z))),
        method=names[method],
        n=len(np.unique(who)),
        note=fit.note,
        more=out.more | {"events": fit.events, "compared": compared},
    )


# ---- Win ratio ----

_WIN = ("ratio", "odds", "net benefit")


def win_ratio(
    treated: ArrayLike,
    outcomes: Sequence[Any],
    *,
    measure: str = "ratio",
    reference: Any = None,
    confidence: float = 0.95,
) -> Answer:
    """Compare two groups on several outcomes by the win ratio.

    Every treated subject is compared with every other one.

    ``outcomes`` go from the most to the least important. Each is a pair
    ``(time, event)``, where later is better, or one variable of numbers, where higher
    is better (turn the sign if lower is better). A pair of subjects is decided by
    the first outcome that can tell them apart: Pocock, Ariti, Collier and Wang
    (2012), European Heart Journal 33. With times, a subject wins if the other one
    had the event while the first was still followed without it.

    ``measure`` is what the result says:

    - ``"ratio"``: wins divided by losses. Ties are left out. 1 is no effect. The
      default.
    - ``"odds"``: the same, with a tie as half a win for both. Ties bring it closer to
      1.
    - ``"net benefit"``: the proportion of wins minus that of losses, from -1 to 1. 0 is
      no effect.

    Variance of U statistics: Bebu and Lachin (2016), Biostatistics 17. The interval of
    the ratio and the odds is made on the log scale. ``more`` holds the wins, losses and
    ties.
    """
    one_of(measure, _WIN, "measure")
    level = confidence_level(confidence)
    code, compared = two_groups(treated, reference, "treated")
    columns, timed = _outcomes(outcomes)
    if any(len(c) != len(code) for c in columns):
        raise InputError("treated and the outcomes have different lengths.")
    keep = code >= 0
    for c in columns:
        keep &= ~np.isnan(c)
    code, columns = code[keep], [c[keep] for c in columns]
    one, two = code == 1, code == 0
    a, b = [c[one] for c in columns], [c[two] for c in columns]
    n, m = int(one.sum()), int(two.sum())
    name = {
        "ratio": "win ratio",
        "odds": "win odds",
        "net benefit": "net benefit",
    }[measure]
    if not n or not m:
        return Answer(
            measure=name,
            estimate=NAN,
            conf_low=NAN,
            conf_high=NAN,
            confidence=level,
            p_value=NAN,
            n=n + m,
            note="Not estimable: one group has no subjects.",
        )
    wins, losses = _pairs(a, b, timed)
    pw, pl = wins[0].sum() / (n * m), losses[0].sum() / (n * m)
    # How much each subject moves the two shares.
    rows = np.stack([wins[0] / m - pw, losses[0] / m - pl])
    cols = np.stack([wins[1] / n - pw, losses[1] / n - pl])
    cov = rows @ rows.T / n**2 + cols @ cols.T / m**2
    more = {
        "wins": int(wins[0].sum()),
        "losses": int(losses[0].sum()),
        "ties": n * m - int(wins[0].sum()) - int(losses[0].sum()),
        "win_share": pw,
        "loss_share": pl,
        "compared": compared,
    }
    if measure == "net benefit":
        se = float(np.sqrt(cov[0, 0] + cov[1, 1] - 2 * cov[0, 1]))
        out = _wald(float(pw - pl), se, level, name)
    else:
        tie = 1 - pw - pl
        up, down = (pw, pl) if measure == "ratio" else (pw + tie / 2, pl + tie / 2)
        if up > 0 and down > 0:
            slope = (
                np.array([1 / pw, -1 / pl])
                if measure == "ratio"
                else np.array([1, -1]) * (1 / up + 1 / down) / 2
            )
            se = float(np.sqrt(slope @ cov @ slope))
            out = _wald(float(np.log(up / down)), se, level, name)
            out = _ratio(
                float(np.log(up / down)), out.std_error or 0.0, level, name
            ).with_(statistic=out.statistic, p_value=out.p_value)
        else:
            out = _ratio(NAN, NAN, level, name).with_(
                estimate=0.0 if down > 0 else NAN,
                p_value=NAN,
                note="No wins or no losses: the interval is not estimable.",
            )
    return out.with_(
        method="all pairs, prioritized outcomes", n=n + m, more=out.more | more
    )


def _outcomes(outcomes: Any) -> tuple[list[Floats], list[bool]]:
    columns: list[Floats] = []
    timed: list[bool] = []
    if not isinstance(outcomes, list | tuple) or not outcomes:
        raise InputError("outcomes= is a list, as [(time, event), score].")
    for o in outcomes:
        if isinstance(o, tuple):
            if len(o) != 2:
                raise InputError("An outcome over time is a pair: (time, event).")
            t = numbers(o[0], "time", keep_missing=True)
            d = numbers(o[1], "event", keep_missing=True)
            if (t < 0).any():
                raise InputError("A time is negative. Times start at 0.")
            if (~np.isnan(d) & (d != 0) & (d != 1)).any():
                raise InputError("event must be 1 for an event and 0 for censored.")
            columns += [t, d]
            timed.append(True)
        else:
            columns.append(numbers(o, "outcome", keep_missing=True))
            timed.append(False)
    return columns, timed


def _pairs(
    a: list[Floats], b: list[Floats], timed: list[bool]
) -> tuple[tuple[Floats, Floats], tuple[Floats, Floats]]:
    """Wins and losses of the first group, for each subject of ``a`` and of ``b``."""
    n, m = len(a[0]), len(b[0])
    win, loss = (np.zeros(n), np.zeros(m)), (np.zeros(n), np.zeros(m))
    size = max(1, 4_000_000 // max(m, 1))
    for begin in range(0, n, size):
        part = slice(begin, begin + size)
        shape = (len(a[0][part]), m)
        better, worse = np.zeros(shape, dtype=bool), np.zeros(shape, dtype=bool)
        i = 0
        for has_time in timed:
            x, y = a[i][part, None], b[i][None, :]
            if has_time:
                dx, dy = a[i + 1][part, None] > 0, b[i + 1][None, :] > 0
                up = dy & ((x > y) | ((x == y) & ~dx))
                low = dx & ((y > x) | ((x == y) & ~dy))
                i += 2
            else:
                up, low = x > y, y > x
                i += 1
            open_ = ~(better | worse)
            better |= open_ & up
            worse |= open_ & low
        win[0][part], loss[0][part] = better.sum(1), worse.sum(1)
        win[1][:] += better.sum(0)
        loss[1][:] += worse.sum(0)
    return win, loss


CATALOGUE: tuple[Entry, ...] = (
    Entry(
        "Kaplan-Meier curve",
        "What percentage of the subjects is event-free at each time?",
        "ts.stat.kaplan_meier(time, event).at([6, 12])",
        '.add_survival(time="months", time_unit="months", event={"died": 1}, '
        "times=[6, 12])",
        "PROC LIFETEST TIMELIST=",
        "survival::survfit(conf.type = 'log-log')",
        ("KM", "survival rate", "event-free", "product-limit"),
    ),
    Entry(
        "Median time to event",
        "By what time have half of the subjects had the event?",
        "ts.stat.kaplan_meier(time, event).median()",
        '.add_survival(time="months", time_unit="months", event={"died": 1})',
        "PROC LIFETEST, Quartile Estimates",
        "quantile(survival::survfit())",
        ("median survival", "quartiles", "Brookmeyer-Crowley"),
    ),
    Entry(
        "Log-rank test",
        "Do the survival curves of the groups differ?",
        "ts.stat.log_rank(time, event, group, strata=sex)",
        '.add_comparison("p-value")',
        "PROC LIFETEST, STRATA / TEST=LOGRANK",
        "survival::survdiff()",
        ("Mantel-Cox", "stratified log-rank"),
    ),
    Entry(
        "Weighted log-rank tests",
        "Do the survival curves differ, with more weight on early or late events?",
        "ts.stat.log_rank(time, event, group, method='wilcoxon')",
        '.add_comparison("p-value", tests="wilcoxon")',
        "PROC LIFETEST, STRATA / TEST=(WILCOXON TARONE PETO MODPETO FLEMING(1,0))",
        "survival::survdiff(rho = 1)",
        (
            "Gehan",
            "Breslow",
            "Tarone-Ware",
            "Peto",
            "Fleming-Harrington",
            "non-proportional hazards",
        ),
    ),
    Entry(
        "Log-rank test for trend",
        "Does survival improve or worsen with the dose?",
        "ts.stat.log_rank(time, event, dose, trend=True)",
        "",
        "PROC LIFETEST, STRATA / TREND",
        "",
        ("ordered groups", "dose response"),
    ),
    Entry(
        "One group against a known curve",
        "Does survival differ from a known curve?",
        "ts.stat.log_rank_one_sample(time, event, median=12)",
        "",
        "",
        "survival::survdiff(~ offset())",
        ("single arm", "historical control"),
    ),
    Entry(
        "Hazard ratio",
        "What is the ratio of the hazards in two groups?",
        "ts.stat.hazard_ratio(time, event, treated)",
        '.add_comparison("hazard ratio (ci)", reference="Placebo")',
        "PROC PHREG TIES=EFRON",
        "survival::coxph()",
        ("HR", "Cox", "proportional hazards model"),
    ),
    Entry(
        "Restricted mean survival time",
        "What is the mean event-free time up to a given time?",
        "ts.stat.rmst(time, event, treated, until=365)",
        '.add_survival(time="months", time_unit="months", event={"died": 1}, '
        'stats="mean time to 12 (ci)")',
        "PROC LIFETEST RMST(TAU=365)",
        "survRM2::rmst2()",
        ("RMST", "RMTL", "area under the curve", "non-proportional hazards"),
    ),
    Entry(
        "Difference of survival at a time",
        "How do the event-free percentages of two groups differ at a given time?",
        "ts.stat.survival_difference(time, event, treated, at=365)",
        '.add_comparison("difference at 12 (ci)", reference="Placebo")',
        "",
        "summary(survival::survfit(), times = 365)",
        ("landmark", "milestone"),
    ),
    Entry(
        "Difference of median times",
        "How do the median times of two groups differ, or their quartiles?",
        "ts.stat.survival_quantile_difference(time, event, treated, p=0.5)",
        '.add_comparison("median difference (ci)", reference="Placebo")',
        "",
        "",
        ("median survival", "quantile", "quartiles", "Kosorok"),
    ),
    Entry(
        "Follow-up time",
        "What is the median follow-up time?",
        "ts.stat.follow_up(time, event)",
        '.add_survival(time="months", time_unit="months", event={"died": 1}, '
        'stats="follow-up")',
        "PROC LIFETEST with events and censoring exchanged",
        "",
        ("reverse Kaplan-Meier", "median follow-up"),
    ),
    Entry(
        "Is the hazard ratio constant",
        "Does the hazard ratio change over time?",
        "ts.stat.proportional_hazards(time, event, treated)",
        "",
        "",
        "survival::cox.zph()",
        ("Schoenfeld residuals", "Grambsch-Therneau", "non-proportional hazards"),
    ),
    Entry(
        "Life table",
        "What is the survival in time intervals, such as years?",
        "ts.stat.life_table(time, event, breaks=range(0, 16))",
        "",
        "PROC LIFETEST METHOD=LT INTERVALS=",
        "",
        ("actuarial",),
    ),
    Entry(
        "Mean number of events",
        "What is the mean number of events per subject by a given time?",
        "ts.stat.mean_events(start, stop, event, subject).at(12)",
        "",
        "PROC PHREG COVS(AGGREGATE), BASELINE CMF=",
        "survival::survfit(id = )",
        ("mean cumulative function", "Nelson-Aalen", "recurrent events"),
    ),
    Entry(
        "Rate ratio of repeated events",
        "What is the ratio of the event rates, including repeated events?",
        "ts.stat.recurrent_ratio(start, stop, event, treated, subject)",
        "",
        "PROC PHREG COVS(AGGREGATE), ID",
        "survival::coxph(cluster = )",
        ("Andersen-Gill", "LWYY", "recurrent events", "hospitalizations"),
    ),
    Entry(
        "Win ratio",
        "Which group has better outcomes, comparing the most important outcome first?",
        "ts.stat.win_ratio(treated, [(time, death), score])",
        "",
        "",
        "WINS::win.stat(), BuyseTest::BuyseTest()",
        ("win odds", "net benefit", "hierarchical composite", "Finkelstein-Schoenfeld"),
    ),
)
