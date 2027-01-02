"""Competing events: the event of interest, and others that prevent it.

``kind`` says how a subject ended: 0 is censored, 1 the event of interest, any other
value a competing event. Labels work too: ``cause="Relapse", censored="Alive"``.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import stats

from .._errors import InputError, nearest, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._cox import _centred, sandwich, solve
from ._input import Floats, confidence_level
from ._show import Several, Shown
from .survival import (
    CONF_TYPES,
    Ints,
    _rank_quadratic,
    _ratio,
    _times,
    _z,
    labels,
    matrix,
    read,
    two_groups,
)

__all__ = ["IncidenceCurve", "cumulative_incidence", "fine_gray", "gray_test"]

NAN = float("nan")


@dataclass(frozen=True, eq=False, repr=False)
class IncidenceCurve(Shown):
    """The proportion with the event of interest, over time. First row: time 0."""

    time: Floats
    at_risk: Floats
    events: Floats
    competing: Floats
    censored: Floats
    incidence: Floats
    std_error: Floats
    conf_low: Floats
    """``nan`` as long as there was no event."""
    conf_high: Floats
    free: Floats
    """The proportion without any event, by Kaplan-Meier."""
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

    def at(self, times: float | Sequence[float]) -> list[Answer]:
        """The proportion with the event until each of these times.

        ``nan`` after the last subject, unless everybody had an event by then.
        """
        return Several(self._at(t) for t in _times(times))

    def _at(self, t: float) -> Answer:
        known = self.n > 0 and (t <= self.time[-1] or self.free[-1] <= 0)
        i = int(np.searchsorted(self.time, t, side="right")) - 1
        value = [
            float(a[i]) if known else NAN
            for a in (self.incidence, self.std_error, self.conf_low, self.conf_high)
        ]
        note = None if known else "No subject was followed for that long."
        if value[0] == 0:
            note = "No events up to this time."
        return Answer(
            measure=f"cumulative incidence at {t:g}",
            estimate=value[0],
            std_error=value[1],
            conf_low=value[2],
            conf_high=value[3],
            confidence=self.confidence,
            conf_method=self.conf_type,
            method="Aalen-Johansen",
            n=self.n,
            note=note,
        )

    def steps(self) -> tuple[Floats, Floats]:
        """Corners of the curve, for drawing it."""
        x = np.repeat(self.time, 2)[1:]
        return x, np.repeat(self.incidence, 2)[:-1]


def _kinds(kind: Any, cause: Any, censored: Any) -> Ints:
    """0 censored, 1 the event of interest, 2 another event, -1 missing."""
    code, names = labels(kind)
    words = any(isinstance(n, str) for n in names)
    for what, value in (("cause", cause), ("censored", censored)):
        if words and value is not None and value not in names:
            hint = nearest(value, names, "There are")
            raise InputError(
                f"{what}={value!r} is not in kind. {hint} "
                'Write for example cause="Relapse", censored="Alive". '
                "If nobody was censored: censored=None."
            )
    if cause == censored:
        raise InputError("cause= and censored= must be different.")
    meaning = [0 if n == censored else 1 if n == cause else 2 for n in names]
    return np.where(code < 0, -1, np.array([*meaning, 0], dtype=np.int64)[code])


def _read(
    time: Any, kind: Any, cause: Any, censored: Any, *codes: Ints, others: Any = ()
) -> tuple[Floats, Ints, list[Ints], list[Floats]]:
    ended = _kinds(kind, cause, censored)
    t, _, kept, more = read(time, np.zeros(len(ended)), ended, *codes, others=others)
    return t, kept[0], kept[1:], more


# ---- Cumulative incidence ----


def cumulative_incidence(
    time: ArrayLike,
    kind: ArrayLike,
    group: ArrayLike | None = None,
    cause: Any = 1,
    *,
    censored: Any = 0,
    conf_type: str = "log-log",
    error: str = "aalen",
    confidence: float = 0.95,
) -> IncidenceCurve | dict[Any, IncidenceCurve]:
    """Estimate the cumulative incidence of an event with competing events.

    One curve, or with ``group`` a dict with one for each group. The estimate of
    Aalen and Johansen (1978), as SAS ``PROC LIFETEST`` with ``EVENTCODE=``. 1 minus
    Kaplan-Meier would be too high here. ``error="delta"`` is the SAS option
    ``ERROR=DELTA``.
    """
    one_of(conf_type, CONF_TYPES, "conf_type")
    one_of(error, ("aalen", "delta"), "error")
    level = confidence_level(confidence)
    if group is None:
        t, s, _, _ = _read(time, kind, cause, censored)
        return _incidence(t, s, conf_type, error, level)
    code, names = labels(group)
    t, s, (code,), _ = _read(time, kind, cause, censored, code)
    return {
        name: _incidence(t[code == i], s[code == i], conf_type, error, level)
        for i, name in enumerate(names)
    }


def _incidence(
    t: Floats, s: Ints, conf_type: str, error: str, level: float
) -> IncidenceCurve:
    times, code = np.unique(t, return_inverse=True)
    m = len(times)
    d1, d2, c = (
        np.bincount(code[s == k], minlength=m).astype(float) for k in (1, 2, 0)
    )
    y = np.cumsum((d1 + d2 + c)[::-1])[::-1]
    d = d1 + d2
    free = np.cumprod(1 - d / y)
    before = np.append(1.0, free)[:m]
    f = np.cumsum(before * d1 / y)
    ok = y > d  # In the last row, if everybody is gone, nothing is added.
    left = np.where(ok, y - d, 1)
    if error == "aalen":
        # The two kinds count as independent, also at the same time. The formula in the
        # SAS manual takes d / (less * left) here, the program SAS itself does not.
        less = np.where(y > 1, y - 1, 1)
        both = d1 * (y - d1) + d2 * (y - d2)
        whole = np.where(ok, both / (less * left**2), 0)
        own = before**2 * d1 * (y - d1) / (y**2 * less)
        cross = np.where(ok, before * d1 * (y - d1) / (y * left * less), 0)
    else:
        whole = np.where(ok, d / (y * left), 0)
        own = before**2 * d1 * (y - d1) / y**3
        cross = before * d1 / y**2
    # Sums of (F(t) - F(u))^2 a(u) + b(u) - 2 (F(t) - F(u)) c(u) over u up to t.
    variance = (
        f**2 * np.cumsum(whole)
        - 2 * f * np.cumsum(whole * f)
        + np.cumsum(whole * f**2)
        + np.cumsum(own)
        - 2 * (f * np.cumsum(cross) - np.cumsum(cross * f))
    )
    se = np.sqrt(np.maximum(variance, 0))
    low, high = _limits(f, se, conf_type, _z(level))

    def start(a: Floats, value: float) -> Floats:
        return np.concatenate([[value], a])

    return IncidenceCurve(
        time=start(times, 0),
        at_risk=start(y, float(len(t))),
        events=start(d1, 0),
        competing=start(d2, 0),
        censored=start(c, 0),
        incidence=start(f, 0),
        std_error=start(se, 0),
        conf_low=start(low, NAN),
        conf_high=start(high, NAN),
        free=start(free, 1),
        confidence=level,
        conf_type=conf_type,
    )


def _limits(f: Floats, se: Floats, conf_type: str, z: float) -> tuple[Floats, Floats]:
    with np.errstate(divide="ignore", invalid="ignore", over="ignore"):
        if conf_type == "log-log":
            wide = np.exp(z * se / (f * np.abs(np.log(f))))
            low, high = f**wide, f ** (1 / wide)
        elif conf_type == "log":
            wide = np.exp(z * se / f)
            low, high = f / wide, f * wide
        else:
            low, high = f - z * se, f + z * se
    unknown = (f <= 0) | (f >= 1) | (se <= 0)
    low, high = np.clip(low, 0, 1), np.clip(high, 0, 1)
    return np.where(unknown, NAN, low), np.where(unknown, NAN, high)


# ---- Gray's test ----


def gray_test(
    time: ArrayLike,
    kind: ArrayLike,
    group: ArrayLike,
    *,
    strata: ArrayLike | None = None,
    cause: Any = 1,
    censored: Any = 0,
    rho: float = 0,
) -> Answer:
    """Compare the cumulative incidence of several groups with Gray's test.

    Gray (1988), Annals of Statistics 16, as SAS ``PROC LIFETEST`` with
    ``EVENTCODE=`` and ``STRATA``. ``rho`` weighs with (1 - incidence)^rho.
    """
    if rho < 0:
        raise InputError("rho= must be 0 or above.")
    code, names = labels(group)
    block = np.zeros(len(code), dtype=np.int64) if strata is None else labels(strata)[0]
    t, s, (code, block), _ = _read(time, kind, cause, censored, code, block)
    k = len(names)
    z, v = np.zeros(k), np.zeros((k, k))
    for b in np.unique(block):
        at = block == b
        part = _gray(t[at], s[at], code[at], k, rho)
        z, v = z + part[0], v + part[1]
    note = None
    size = np.linalg.eigvalsh(v) if k else np.zeros(1)
    if size.min() < -1e-9 * size.max():
        v, note = v * 0, "Not estimable: too many events at the same time."
    value, df = _rank_quadratic(z, v)
    seen = [int(((code == i) & (s == 1)).sum()) for i in range(k)]
    return Answer(
        measure="difference of cumulative incidence",
        statistic=value,
        df=float(df),
        p_value=float(stats.chi2.sf(value, df)) if df else NAN,
        method="Gray's test" if strata is None else "stratified Gray's test",
        n=len(t),
        note=note,
        more={"groups": names, "observed": seen},
    )


def _gray(t: Floats, s: Ints, code: Ints, k: int, rho: float) -> tuple[Floats, Floats]:
    """The score of each group and its covariance.

    With h = at risk / proportion without any event just before, G = 1 - incidence
    and R = h G in each group: the score is the sum of events - R (all events / all R).
    The covariance follows from the martingales of both kinds of events, including
    that h and G are themselves estimated.
    """
    times, place = np.unique(t, return_inverse=True)
    m = len(times)
    cell = place * k + code

    def count(of: Any) -> Floats:
        return np.bincount(cell[of], minlength=m * k).reshape(m, k).astype(float)

    d1, d2 = count(s == 1), count(s == 2)
    y = np.cumsum(count(slice(None))[::-1], axis=0)[::-1]
    use = (d1 + d2).sum(1) > 0
    d1, d2, y = d1[use], d2[use], y[use]
    if not d1.sum():
        return np.zeros(k), np.zeros((k, k))
    here = y > 0
    risk = np.where(here, y, 1)
    after = np.cumprod(1 - (d1 + d2) / risk, axis=0)
    first = np.ones((1, k))
    before = np.vstack([first, after[:-1]])
    f = np.cumsum(before * d1 / risk, axis=0)
    h = np.where(here, y / np.where(here, before, 1), 0)
    r = h * (1 - np.vstack([first * 0, f[:-1]]))
    all_h, all_r, events = h.sum(1), r.sum(1), d1.sum(1)
    step = events / all_h
    pooled = np.cumsum(step)
    rest = 1 - pooled
    rest_before = np.append(1.0, rest[:-1])
    w = np.maximum(rest_before, 0) ** rho
    score = (w[:, None] * (d1 - r * _over(events, all_r)[:, None])).sum(0)
    # own[u, k, r]: what an event in group r at u does to the score of group k.
    own = -h[:, :, None] * h[:, None, :] / all_h[:, None, None]
    own[:, range(k), range(k)] += h
    own *= w[:, None, None]
    # The pooled incidence can pass 1 at the end. The formula goes on there.
    known = np.abs(rest_before) > 1e-12
    pace = np.where(known, step / np.where(known, rest_before, 1), 0)
    later = np.cumsum(own * pace[:, None, None], axis=0)
    later = later[-1] - later
    ratio = np.where(
        here & (after > 0), rest[:, None] / np.where(after > 0, after, 1), 0
    )
    from_first = own + (1 - ratio)[:, None, :] * later
    from_other = ratio[:, None, :] * later
    # Fewer ways to share out tied events than separate ones. The manual of SAS does
    # not name this factor, but its printed results have it, as those of Gray do.
    spare = all_h[:, None] * before - 1
    some = np.abs(spare) > 1e-12
    tied1 = 1 - np.where(some, (events - 1)[:, None], 0) / np.where(some, spare, 1)
    tied2 = 1 - _over(np.maximum(d2 - 1, 0), y - 1)
    one_over = np.where(here, 1 / np.where(here, h, 1), 0)
    v = np.einsum(
        "ur,uar,ubr->ab", step[:, None] * tied1 * one_over, from_first, from_first
    )
    v += np.einsum("ur,uar,ubr->ab", d2 * tied2 * one_over**2, from_other, from_other)
    return score, v


def _over(a: Floats, b: Floats) -> Floats:
    """A / b, and 0 where b is not above 0."""
    ok = b > 0
    return np.asarray(np.where(ok, a / np.where(ok, b, 1), 0.0))


# ---- Fine and Gray ----


def fine_gray(
    time: ArrayLike,
    kind: ArrayLike,
    treated: ArrayLike,
    *,
    cause: Any = 1,
    censored: Any = 0,
    covariates: ArrayLike | Mapping[str, ArrayLike] | None = None,
    reference: Any = None,
    confidence: float = 0.95,
) -> Answer:
    """Estimate a subdistribution hazard ratio with competing events (Fine-Gray).

    How does the treatment change the cumulative incidence?

    Fine and Gray (1999), JASA 94, as SAS ``PROC PHREG`` with ``EVENTCODE=``. A
    subject with a competing event stays in the risk set, with a weight that falls
    like the chance to be still followed. The variance is their sandwich, which
    counts that this chance is estimated. ``treated`` is 1 or 0, or labels with
    ``reference=``.
    """
    level = confidence_level(confidence)
    code, compared = two_groups(treated, reference, "treated")
    t, s, (code,), extra = _read(
        time, kind, cause, censored, code, others=matrix(covariates)
    )
    x = np.column_stack([code.astype(float), *extra])
    coef, cov, note = _fit_subdistribution(t, s, x)
    b, se = float(coef[0]), float(np.sqrt(cov[0, 0]))
    z = b / se if se > 0 else NAN
    out = _ratio(b, se, level, "subdistribution hazard ratio")
    return out.with_(
        statistic=z**2,
        df=1.0,
        p_value=float(2 * stats.norm.sf(abs(z))),
        method="Fine-Gray model, Wald test",
        n=len(t),
        note=note,
        more=out.more | {"events": int((s == 1).sum()), "compared": compared},
    )


def _fit_subdistribution(
    t: Floats, s: Ints, x: Floats
) -> tuple[Floats, Floats, str | None]:
    problem = _Subdistribution(t, s, x)
    top = solve(problem, int((s == 1).sum()))
    cov = np.full_like(top.cov, NAN)
    if top.finite:
        at = np.ix_(top.finite, top.finite)
        cov[at] = sandwich(problem.residuals(top.beta), top.spread, None)[at]
    return top.coef, cov, top.note


class _Subdistribution:
    """The weighted partial likelihood of Fine and Gray, ties by Breslow."""

    def __init__(self, t: Floats, s: Ints, x: Floats) -> None:
        self.n, self.p = x.shape
        order = np.argsort(t, kind="stable")
        self.t, self.s = t[order], s[order]
        # The chance to be still followed just before each time: Kaplan-Meier with
        # censoring as the event.
        self.times, place = np.unique(self.t, return_inverse=True)
        m = len(self.times)
        self.y = self.n - np.searchsorted(self.t, self.times).astype(float)
        self.lost = np.bincount(place, self.s == 0, m)
        followed = np.append(1.0, np.cumprod(1 - self.lost / self.y))[:m]
        self.follow = followed[place]
        self.event, self.other = self.s == 1, self.s == 2
        self.deaths = np.bincount(place, self.event, m)
        self.at = np.flatnonzero(self.deaths)
        self.deaths, self.g = self.deaths[self.at], followed[self.at]
        self.when = self.times[self.at]
        self.first = np.searchsorted(self.t, self.when)
        # Who was lost before the first event of interest is never at risk.
        lives = (self.t >= self.when.min(initial=np.inf)) | self.other
        self.x = _centred(x[order], np.zeros(self.n, dtype=np.int64), lives)
        self.span = np.ptp(self.x, axis=0) if self.n else np.zeros(self.p)
        self.x_event = self.x[self.event].sum(0)
        self.up, self.down = np.triu_indices(self.p)

    def _sums(self, z: Floats) -> Floats:
        """Weighted sums over the risk set of each event time."""
        still = np.cumsum(z[::-1], axis=0)[::-1][self.first]
        kept = np.where(self.other[:, None], z / self.follow[:, None], 0.0)
        gone = np.vstack([np.zeros((1, z.shape[1])), np.cumsum(kept, axis=0)])
        return np.asarray(still + self.g[:, None] * gone[self.first])

    def _risk(self, beta: Floats) -> tuple[Floats, Floats]:
        eta = self.x @ beta
        eta = eta - eta.max(initial=-np.inf) if self.n else eta
        return eta, np.exp(np.maximum(eta, -700))

    def evaluate(self, beta: Floats) -> tuple[float, Floats, Floats]:
        if not len(self.at):
            return 0.0, np.zeros(self.p), np.zeros((self.p, self.p))
        eta, r = self._risk(beta)
        square = self.x[:, self.up] * self.x[:, self.down]
        sums = self._sums(
            np.column_stack([np.ones(self.n), self.x, square]) * r[:, None]
        )
        below = sums[:, 0]
        mean = sums[:, 1 : self.p + 1] / below[:, None]
        second = sums[:, self.p + 1 :] / below[:, None]
        loglik = float(eta[self.event].sum() - self.deaths @ np.log(below))
        half = self.deaths @ (second - mean[:, self.up] * mean[:, self.down])
        info = np.zeros((self.p, self.p))
        info[self.up, self.down] = info[self.down, self.up] = half
        return loglik, self.x_event - self.deaths @ mean, info

    def residuals(self, beta: Floats) -> Floats:
        """Eta + psi of Fine and Gray, row group 3, for each subject, by time."""
        _, r = self._risk(beta)
        sums = self._sums(np.column_stack([np.ones(self.n), self.x]) * r[:, None])
        mean = sums[:, 1:] / sums[:, :1]
        hazard = self.deaths / sums[:, 0]
        zero = np.zeros((1, self.p + 1))
        both = np.column_stack([np.ones(len(mean)), mean]) * hazard[:, None]
        # Up to the own time with weight 1, and after it for competing events.
        past = np.vstack([zero, np.cumsum(both, axis=0)])
        future = np.vstack(
            [np.cumsum((both * self.g[:, None])[::-1], axis=0)[::-1], zero]
        )
        i = np.searchsorted(self.when, self.t, side="right")
        lived = past[i] + np.where(
            self.other[:, None], future[i] / self.follow[:, None], 0.0
        )
        out = -r[:, None] * (self.x * lived[:, :1] - lived[:, 1:])
        out[self.event] += self.x[self.event] - mean[i[self.event] - 1]
        out += self._from_weights(r, future)
        return np.asarray(out)

    def _from_weights(self, r: Floats, future: Floats) -> Floats:
        """psi: the weights are estimated from those who were censored."""
        z = np.column_stack([np.ones(self.n), self.x]) * r[:, None]
        kept = np.where(self.other[:, None], z / self.follow[:, None], 0.0)
        gone = np.vstack([np.zeros((1, z.shape[1])), np.cumsum(kept, axis=0)])
        gone = gone[np.searchsorted(self.t, self.times)]
        ahead = future[np.searchsorted(self.when, self.times)]
        q = gone[:, 1:] * ahead[:, :1] - gone[:, :1] * ahead[:, 1:]
        q = q / self.y[:, None]
        spent = np.cumsum(q * (self.lost / self.y)[:, None], axis=0)
        place = np.searchsorted(self.times, self.t)
        return np.asarray(np.where((self.s == 0)[:, None], q[place], 0) - spent[place])


CATALOGUE: tuple[Entry, ...] = (
    Entry(
        "Cumulative incidence",
        "What percentage has the event by a given time, when competing events can "
        "prevent it?",
        "ts.stat.cumulative_incidence(time, kind).at([90, 180])",
        "",
        "PROC LIFETEST, TIME / EVENTCODE=1",
        "cmprsk::cuminc()",
        ("CIF", "competing risks", "Aalen-Johansen", "relapse"),
    ),
    Entry(
        "Gray's test",
        "Do the cumulative incidences of the groups differ?",
        "ts.stat.gray_test(time, kind, group)",
        "",
        "PROC LIFETEST, TIME / EVENTCODE=1, STRATA",
        "cmprsk::cuminc()$Tests",
        ("competing risks",),
    ),
    Entry(
        "Fine-Gray model",
        "What is the ratio of the subdistribution hazards in two groups?",
        "ts.stat.fine_gray(time, kind, treated)",
        "",
        "PROC PHREG, MODEL / EVENTCODE=1",
        "cmprsk::crr()",
        ("subdistribution hazard ratio", "sHR", "competing risks"),
    ),
)
