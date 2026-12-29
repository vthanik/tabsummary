"""Fit a Cox model. The engine behind hazard ratios, not for direct use.

Written from the formulas: Cox (1972) for the partial likelihood, Breslow (1974)
and Efron (1977) for ties, DeLong, Guirguis and So (1994) for the exact likelihood,
Gail, Lubin and Rubinstein (1981) for the discrete one, Lin and Wei (1989) for the
robust variance.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import pairwise
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray
from scipy import stats

from .._errors import InputError, one_of
from ._answer import Answer
from ._input import Floats

Ints = NDArray[np.int64]
Bools = NDArray[np.bool_]
TIES = ("efron", "breslow", "exact", "discrete")


def named_ties(ties: str) -> str:
    """The method in a sentence. Two of them are the names of people."""
    return ties.capitalize() if ties in ("efron", "breslow") else ties


_NO_MAXIMUM = (
    "The hazard ratio has no finite estimate: one group has no events, "
    "or a covariate separates the events completely."
)
_NO_INFORMATION = (
    "A covariate is constant or a combination of the others: not estimable."
)
_NOT_CONVERGED = "The model did not converge. Do not use these estimates."


@dataclass(frozen=True, eq=False)
class CoxFit:
    """A fitted Cox model. ``nan`` stands for a coefficient without an estimate."""

    coef: Floats
    cov: Floats
    """The covariance from the model."""
    robust_cov: Floats | None
    """The sandwich covariance, summed over ``cluster``. Else ``None``."""
    loglik0: float
    loglik: float
    score_test: float
    """Chi-square of the score test that all coefficients are 0."""
    n: int
    events: int
    converged: bool
    """False also when a coefficient runs to infinity."""
    note: str | None = None
    score_test_df: int = 0
    _problem: _Problem | None = field(default=None, repr=False)

    @property
    def problem(self) -> _Problem:
        """The sorted data, for further tests on this fit."""
        assert self._problem is not None
        return self._problem

    def wald(
        self, columns: Sequence[int] | None = None, *, robust: bool | None = None
    ) -> Answer:
        """The Wald test that these coefficients are 0.

        With ``cluster`` the robust covariance is used, unless ``robust=False``.
        """
        use = self._columns(columns)
        if robust is None:
            robust = self.robust_cov is not None
        cov = self.robust_cov if robust else self.cov
        if cov is None:
            raise InputError("The robust test needs cluster=.")
        b, v = self.coef[use], cov[np.ix_(use, use)]
        value = float("nan")
        if len(use) and np.isfinite(b).all() and np.isfinite(v).all():
            value = _quadratic(b, v)
        return _chi_square(value, len(use), "Wald test", self.n, self.note)

    def score(self, columns: Sequence[int] | None = None) -> Answer:
        """The score test that these coefficients are 0, given the others."""
        problem, use = self.problem, self._columns(columns)
        rest = [j for j in problem.usable if j not in use]
        tested = [j for j in problem.usable if j in use]
        beta = _maximise(problem, rest).beta
        _, u, info = problem.evaluate(beta)
        every = sorted(rest + tested)
        inverse = _inverse(info[np.ix_(every, every)])
        at = [every.index(j) for j in tested]
        value = float(u[tested] @ inverse[np.ix_(at, at)] @ u[tested])
        value = value if tested else float("nan")
        return _chi_square(value, len(tested), "score test", self.n)

    def likelihood_ratio(self, columns: Sequence[int] | None = None) -> Answer:
        """The likelihood ratio test that these coefficients are 0."""
        problem, use = self.problem, self._columns(columns)
        rest = [j for j in problem.usable if j not in use]
        df = len(problem.usable) - len(rest)
        value = 2 * (self.loglik - _maximise(problem, rest).loglik)
        value = max(value, 0.0) if df else float("nan")
        return _chi_square(value, df, "likelihood ratio test", self.n)

    def _columns(self, columns: Sequence[int] | None) -> list[int]:
        if columns is None:
            return list(range(len(self.coef)))
        return [int(j) for j in columns]


def fit_cox(
    time: Any,
    event: Any,
    x: Any,
    *,
    start: Any = None,
    strata: Any = None,
    ties: str = "efron",
    weights: Any = None,
    cluster: Any = None,
    offset: Any = None,
) -> CoxFit:
    """Fit a Cox model with ``x`` (n rows, one column for each covariate).

    ``start=`` gives data in intervals: at risk after ``start`` up to ``time``.
    The names of the four ``ties`` are those of SAS. In R ``"discrete"`` is "exact".
    """
    one_of(ties, TIES, "ties")
    t = np.asarray(time, dtype=np.float64)
    d = np.asarray(event, dtype=np.float64)
    z = np.asarray(x, dtype=np.float64)
    if z.ndim == 1:
        z = z[:, None]
    n = len(t)
    begin = None if start is None else np.asarray(start, dtype=np.float64)
    w = np.ones(n) if weights is None else np.asarray(weights, dtype=np.float64)
    shift = np.zeros(n) if offset is None else np.asarray(offset, dtype=np.float64)
    _check(t, d, z, begin, w, shift)
    if begin is None:
        t = snap(t)
    else:
        t, begin = np.split(snap(np.concatenate([t, begin])), 2)
    if ties in ("exact", "discrete") and not (weights is None and cluster is None):
        raise InputError(f'ties="{ties}" does not go with weights= or cluster=.')
    block = np.zeros(n, dtype=np.int64) if strata is None else _codes(strata, n)
    problem = _Problem(t, d > 0, z, begin, block, w, shift, ties)
    return _fit(problem, None if cluster is None else _codes(cluster, n))


def _check(
    t: Floats, d: Floats, x: Floats, start: Floats | None, w: Floats, shift: Floats
) -> None:
    columns = [t, d, x, w, shift] + ([] if start is None else [start])
    if any(len(c) != len(t) for c in columns):
        raise InputError("All columns of a Cox model must have the same length.")
    if any(not np.isfinite(c).all() for c in columns):
        raise InputError("A Cox model needs complete rows. Leave out missing values.")
    if (t < 0).any():
        raise InputError("A time is negative. Times start at 0.")
    if ((d != 0) & (d != 1)).any():
        raise InputError("event must be 1 for an event and 0 for censored.")
    if (w < 0).any():
        raise InputError("weights= must not be negative.")
    if start is not None and (start >= t).any():
        raise InputError("start= must be before time in every row.")


def snap(times: Floats) -> Floats:
    """Times that differ only by rounding become the same: 0.3 and 0.1 + 0.2."""
    levels, code = np.unique(times, return_inverse=True)
    if len(levels) < 2:
        return times
    new = np.diff(levels, prepend=-np.inf) > 1e-9 * np.abs(levels)
    return np.asarray(levels[new][np.cumsum(new) - 1][code])


def _codes(values: Any, n: int) -> Ints:
    """0, 1, 2, ... for each different value, or for each different row."""
    a = np.asarray(values)
    if a.dtype == object:
        a = np.array([str(v) for v in a.ravel()]).reshape(a.shape)
    if len(a) != n:
        raise InputError("strata= and cluster= need one value for each row.")
    if not n:
        return np.zeros(0, dtype=np.int64)
    out = np.unique(a, return_inverse=True, axis=0 if a.ndim > 1 else None)[1]
    return np.asarray(out, dtype=np.int64).ravel()


def _within(values: Floats, edges: Ints, backward: bool = False) -> Floats:
    """Running sums that start again in each block.

    Block by block, because the difference of two long sums loses digits.
    """
    out = np.empty_like(values)
    for a, b in pairwise(edges):
        if backward:
            np.cumsum(values[a:b][::-1], axis=0, out=out[a:b][::-1])
        else:
            np.cumsum(values[a:b], axis=0, out=out[a:b])
    return out


def _look(running: Floats, at: Ints, exists: Bools) -> Floats:
    """``running[at]``, or 0 where nothing exists."""
    out = np.zeros((len(at), *running.shape[1:]))
    out[exists] = running[at[exists]]
    return out


def _centred(x: Floats, block: Ints, lives: Bools) -> Floats:
    """``x`` around 0 in each stratum. Rows that are never at risk become 0.

    Neither changes the likelihood, but a far value would hide the others.
    """
    out = np.zeros_like(x)
    if x.shape[1] and lives.any():
        z, at = x[lives], block[lives]
        _, first, code = np.unique(at, return_index=True, return_inverse=True)
        # First minus one of the values: then a constant is exactly 0.
        z = z - z[first][code]
        size = np.bincount(code)
        mean = np.column_stack([np.bincount(code, c) / size for c in z.T])
        out[lives] = z - mean[code]
    return out


class Likelihood(Protocol):
    """What can be maximised."""

    n: int
    p: int
    x: Floats
    span: Floats
    """Largest minus smallest value of each column."""

    def evaluate(self, beta: Floats) -> tuple[float, Floats, Floats]: ...


class _Problem:
    """The data, sorted once, so that each step of the fit is a few sums."""

    def __init__(
        self,
        time: Floats,
        event: Bools,
        x: Floats,
        start: Floats | None,
        block: Ints,
        w: Floats,
        offset: Floats,
        ties: str,
    ) -> None:
        self.n, self.p = x.shape
        order = np.lexsort((time, block))
        self.order = order
        self.event = event[order]
        self.w, self.offset, self.ties = w[order], offset[order], ties
        self.block = block[order]
        blocks = int(block.max()) + 1 if self.n else 0
        self.edges = np.searchsorted(self.block, np.arange(blocks + 1))

        values = time if start is None else np.concatenate([time, start])
        levels, code = np.unique(values, return_inverse=True)
        wide = len(levels) + 1
        key = self.block * wide + code[: self.n][order]
        event_keys = key[self.event]
        self.keys, self.group, self.deaths = np.unique(
            event_keys, return_inverse=True, return_counts=True
        )
        self.group = self.group.ravel()
        self.g_block = self.keys // wide
        self.g_edges = np.searchsorted(self.g_block, np.arange(blocks + 1))
        self.first = np.searchsorted(key, self.keys)
        # Which groups of tied events does a row live through: low <= g < high.
        self.high = np.searchsorted(self.keys, key, side="right")
        self.low = self.g_edges[self.block] if self.n else np.zeros(0, dtype=np.int64)
        self.late: Ints | None = None
        if start is not None:
            s_key = self.block * wide + code[self.n :][order]
            self.low = np.searchsorted(self.keys, s_key, side="right")
            self.late = np.argsort(s_key, kind="stable")
            self.late_first = np.searchsorted(s_key[self.late], self.keys)
            self.late_exists = self.late_first < self.edges[self.g_block + 1]
        self.x = _centred(x[order], self.block, self.low < self.high)

        g = len(self.keys)
        w_event = self.w[self.event]
        self.w_group = np.bincount(self.group, w_event, g)
        self.x_event = self.x[self.event].T @ w_event
        # One line for each step of Efron's rule, one for each group else.
        if ties == "efron":
            self.line = np.repeat(np.arange(g), self.deaths)
            begin = np.cumsum(self.deaths) - self.deaths
            self.f = (np.arange(len(self.line)) - begin[self.line]) / self.deaths[
                self.line
            ]
            self.a = (self.w_group / self.deaths)[self.line]
        else:
            self.line = np.arange(g)
            self.f = np.zeros(g)
            self.a = self.w_group.copy()
        self.tied: Ints = np.zeros(0, dtype=np.int64)
        self.tied_events = np.zeros(int(self.event.sum()), dtype=bool)
        if ties in ("exact", "discrete"):
            self._prepare_tied(g)
        self.span = np.ptp(self.x, axis=0) if self.n else np.zeros(self.p)
        self.usable: list[int] = []

    def _prepare_tied(self, g: int) -> None:
        inside = np.zeros(g + 1)
        np.add.at(inside, self.low, 1)
        np.add.at(inside, self.high, -1)
        at_risk = np.cumsum(inside)[:g]
        many = self.deaths > 1
        # If everybody at risk has the event, the group says nothing.
        self.a[many] = 0
        self.tied = np.flatnonzero(many & (self.deaths < at_risk))
        # The exact method counts tied events in its own sum, not one by one.
        own = self.ties == "exact"
        skip = many if own else many & (self.deaths >= at_risk)
        self.tied_events = skip[self.group]
        keep = ~self.tied_events
        self.x_event = self.x[self.event][keep].sum(0)

    def risk(self, beta: Floats) -> tuple[Floats, Floats]:
        """The linear predictor and the relative hazard of each row.

        The largest in each stratum is set to 1: it cancels in the likelihood.
        """
        eta = self.x @ beta + self.offset
        if self.n:
            filled = self.edges[:-1]
            eta = eta - np.maximum.reduceat(eta, filled)[self.block]
        return eta, self.w * np.exp(np.maximum(eta, -700))

    def _sums(self, r: Floats) -> tuple[Floats, Floats, Floats]:
        """For each line: denominator, mean of x, step of the hazard."""
        lines = self._over_risk_sets(np.column_stack([r, r[:, None] * self.x]))
        with np.errstate(divide="ignore", invalid="ignore"):
            step = np.where(self.a > 0, self.a / lines[:, 0], 0.0)
            mean = np.where(self.a[:, None] > 0, lines[:, 1:] / lines[:, :1], 0.0)
        return lines[:, 0], mean, step

    def _over_risk_sets(self, z: Floats) -> Floats:
        """Sums over those at risk, one for each line. ``z`` has a row per subject.

        The first column holds the hazards.
        """
        total = _within(z, self.edges, backward=True)[self.first]
        if self.late is not None:
            later = _within(z[self.late], self.edges, backward=True)
            whole = total[:, 0]
            total = total - _look(later, self.late_first, self.late_exists)
            # Little is left of a large sum: add up those at risk instead.
            for i in np.flatnonzero(total[:, 0] < 1e-6 * whole):
                total[i] = z[(self.low <= i) & (i < self.high)].sum(0)
        if self.ties != "efron":
            return total
        g = len(self.keys)
        own = np.column_stack([np.bincount(self.group, c, g) for c in z[self.event].T])
        return np.asarray(total[self.line] - self.f[:, None] * own[self.line])

    def _lived(self, per_line: Floats) -> Floats:
        """For each row, the sum over the event times that it lived through."""
        g = len(self.keys)
        wide = per_line.reshape(len(per_line), -1)
        by_group = np.column_stack([np.bincount(self.line, c, g) for c in wide.T])
        running = _within(by_group, self.g_edges)
        first = self.g_edges[self.block]
        out = _look(running, self.high - 1, self.high > first)
        if self.late is not None:
            whole = out[:, 0]
            out = out - _look(running, self.low - 1, self.low > first)
            some = (self.low < self.high) & (out[:, 0] < 1e-6 * whole)
            for i in np.flatnonzero(some):
                out[i] = by_group[self.low[i] : self.high[i]].sum(0)
        if self.ties == "efron":
            part = np.column_stack(
                [np.bincount(self.line, self.f * c, g) for c in wide.T]
            )
            out[self.event] -= part[self.group]
        return out

    def evaluate(self, beta: Floats) -> tuple[float, Floats, Floats]:
        """Log likelihood, its slope, and the information."""
        if not len(self.keys):
            return 0.0, np.zeros(self.p), np.zeros((self.p, self.p))
        eta, r = self.risk(beta)
        below, mean, step = self._sums(r)
        used = self.a > 0
        counted = (self.w * eta)[self.event][~self.tied_events]
        loglik = float(counted.sum() - self.a[used] @ np.log(below[used]))
        slope = self.x_event - self.a @ mean
        lived = self._lived(step)[:, 0]
        info = (self.x * (r * lived)[:, None]).T @ self.x
        info -= (mean * self.a[:, None]).T @ mean
        if len(self.tied):
            more = self._exact(r) if self.ties == "exact" else self._discrete(r)
            loglik -= more[0]
            slope = slope - more[1]
            info = info + more[2]
        return loglik, slope, (info + info.T) / 2

    def _exact(self, r: Floats) -> tuple[float, Floats, Floats]:
        """The chance that the tied events come before the end of all others.

        Time is continuous and the true order of the tied events is not known. With
        a = the hazard of those who live on, each group of ties is worth the integral of
        exp(-t) prod(1 - exp(-t r / a)) over t > 0. In log(t) a plain sum is precise.
        """
        total, slope, info = 0.0, np.zeros(self.p), np.zeros((self.p, self.p))
        for g in self.tied:
            mine = self.event & (self.low <= g) & (self.high == g + 1)
            rest = (self.low <= g) & (g < self.high) & ~mine
            share = r[rest] / r[rest].sum()
            middle = share @ self.x[rest]
            away = self.x[rest] - middle
            spread = (away * share[:, None]).T @ away
            z = self.x[mine] - middle
            size = len(z) + 1.0
            end = np.log(size + 12 * np.sqrt(size) + 60)
            s = np.arange(-40.0, end, min(0.2, 0.5 / np.sqrt(size)))
            y = np.outer(np.exp(s), r[mine] / r[rest].sum())
            height = np.log(-np.expm1(-y)).sum(1) - np.exp(s) + s
            top = height.max()
            w = np.exp(height - top)
            total -= float(top + np.log(w.sum() * (s[1] - s[0])))
            w /= w.sum()
            y = np.minimum(y, 700)
            part = y / np.expm1(y)
            each = part @ z
            mean = w @ each
            slope -= mean
            info += (w @ part).sum() * spread + np.outer(mean, mean)
            info -= (z * (w @ (part * (1 - y - part)))[:, None]).T @ z
            info -= (each * w[:, None]).T @ each
        return total, slope, info

    def _discrete(self, r: Floats) -> tuple[float, Floats, Floats]:
        """The sum over all ways to choose the tied events from those at risk.

        The recursion of Gail, Lubin and Rubinstein, for all groups at once. The
        hazards are scaled for each group to chances that add up to its number of
        events: then every number stays between 0 and 1, whatever the size.
        """
        tied, p = self.tied, self.p
        want = self.deaths[tied].astype(float)
        inside = (self.low[:, None] <= tied) & (tied < self.high[:, None])
        inside &= (r > 0)[:, None]
        scale = _scale(r, inside, want)
        top = int(want.max())
        m = len(tied)
        e0 = np.zeros((m, top + 1))
        e1 = np.zeros((m, top + 1, p))
        e2 = np.zeros((m, top + 1, p, p))
        e0[:, 0] = 1
        log_size = np.zeros(m)
        for i in np.flatnonzero(inside.any(1)):
            at = np.flatnonzero(inside[i])
            u = scale[at] * r[i]
            keep, take = 1 / (1 + u), u / (1 + u)
            log_size[at] += np.log1p(u)
            v = self.x[i]
            a0, a1, a2 = e0[at], e1[at], e2[at]
            t1, t2, t3 = take[:, None], take[:, None, None], take[:, None, None, None]
            old0, old1 = a0[:, :-1], a1[:, :-1]
            cross = old1[..., None] * v
            new2 = a2 * keep[:, None, None, None]
            new2[:, 1:] += t3 * (
                a2[:, :-1]
                + cross
                + np.swapaxes(cross, 2, 3)
                + old0[..., None, None] * np.outer(v, v)
            )
            new1 = a1 * keep[:, None, None]
            new1[:, 1:] += t2 * (old1 + old0[..., None] * v)
            new0 = a0 * keep[:, None]
            new0[:, 1:] += t1 * old0
            e0[at], e1[at], e2[at] = new0, new1, new2
        row, col = np.arange(m), want.astype(int)
        bottom = e0[row, col]
        mean = e1[row, col] / bottom[:, None]
        second = e2[row, col] / bottom[:, None, None]
        loglik = float((np.log(bottom) + log_size - want * np.log(scale)).sum())
        return loglik, mean.sum(0), second.sum(0) - mean.T @ mean

    def residuals(self, beta: Floats) -> Floats:
        """The score residual of each row, in the order of the user."""
        out = np.zeros((self.n, self.p))
        if len(self.keys):
            _, r = self.risk(beta)
            _, mean, step = self._sums(r)
            lived = self._lived(np.column_stack([step, step[:, None] * mean]))
            inner = -r[:, None] * (self.x * lived[:, :1] - lived[:, 1:])
            size = np.bincount(self.line, minlength=len(self.keys))
            middle = np.column_stack(
                [np.bincount(self.line, c, len(self.keys)) / size for c in mean.T]
            )
            mine = self.x[self.event] - middle[self.group]
            inner[self.event] += self.w[self.event][:, None] * mine
            out[self.order] = inner
        return out

    def drift(self, beta: Floats, moment: Floats) -> tuple[Floats, Floats, Floats]:
        """Score and information for x times a function of time, added to the model.

        ``moment`` is that function at the time of each row. Gives the score of the
        added terms, and the information within and between them and the others.
        """
        _, r = self.risk(beta)
        below, mean, _ = self._sums(r)
        up, down = np.triu_indices(self.p)
        square = self.x[:, up] * self.x[:, down] * r[:, None]
        with np.errstate(divide="ignore", invalid="ignore"):
            sums = self._over_risk_sets(np.column_stack([r, square]))
            second = sums[:, 1:] / below[:, None]
        g = np.zeros(len(self.keys))
        mine = moment[self.order][self.event]
        g[self.group] = mine
        g = g[self.line]
        spread = np.zeros((len(self.line), self.p, self.p))
        spread[:, up, down] = spread[:, down, up] = np.where(
            self.a[:, None] > 0, second - mean[:, up] * mean[:, down], 0.0
        )
        w = self.w[self.event] * mine
        score = self.x[self.event].T @ w - (self.a * g) @ mean
        cross = np.einsum("l,lij->ij", self.a * g, spread)
        own = np.einsum("l,lij->ij", self.a * g**2, spread)
        return score, own, cross


def _scale(r: Floats, inside: Bools, want: Floats) -> Floats:
    """For each group the factor c with sum(c r / (1 + c r)) = wanted events."""
    log_r = np.log(np.where(r > 0, r, 1))
    low = np.full(len(want), -800.0)
    high = np.full(len(want), 800.0)
    for _ in range(40):  # A rough factor is enough: it cancels.
        c = (low + high) / 2
        with np.errstate(over="ignore"):
            chance = 1 / (1 + np.exp(-(log_r[:, None] + c)))
        less = (chance * inside).sum(0) < want
        low, high = np.where(less, c, low), np.where(less, high, c)
    return np.asarray(np.exp(np.clip((low + high) / 2, -700, 700)))


@dataclass(frozen=True)
class _Top:
    """Where the climb ended."""

    beta: Floats
    loglik: float
    info: Floats
    infinite: list[int]
    converged: bool


def _maximise(problem: Likelihood, free: list[int]) -> _Top:
    """Newton's method from 0, on the columns ``free``. The others stay 0."""
    beta = np.zeros(problem.p)
    infinite: list[int] = []
    loglik, u, info = problem.evaluate(beta)
    start = info
    flat = 0
    for _ in range(80):
        move = [j for j in free if j not in infinite]
        if not move:
            return _Top(beta, loglik, info, infinite, True)
        step = np.zeros(problem.p)
        step[move] = _inverse(info[np.ix_(move, move)]) @ u[move]
        size = np.abs(step) * problem.span
        if size.max() < 1e-9:
            return _Top(beta, loglik, info, infinite, True)
        if flat >= 3:
            # The likelihood stands still but the coefficient runs on.
            gone = _gone_flat(start, info, move)[0]
            infinite += sorted(gone) or [j for j in move if size[j] > 0.1]
            flat = 0
            continue
        new, found = _climb(problem, beta, step, loglik)
        gain = found[0] - loglik
        still = gain < 1e-9 * (abs(loglik) + 1)
        flat = flat + 1 if still and size.max() > 0.1 else 0
        if still and np.array_equal(new, beta):
            done = size.max() < 1e-5
            if done or size.max() <= 0.1:
                return _Top(beta, loglik, info, infinite, bool(done))
        beta, (loglik, u, info) = new, found
    return _Top(beta, loglik, info, infinite, False)


def _climb(
    problem: Likelihood, beta: Floats, step: Floats, loglik: float
) -> tuple[Floats, tuple[float, Floats, Floats]]:
    """One step, made shorter until the likelihood does not fall."""
    if problem.n:  # Far out nothing changes any more, but exp() has an end.
        room = max(1000 - float(np.ptp(problem.x @ beta)), 0.0)
        step = step * min(1.0, room / max(float(np.ptp(problem.x @ step)), 1e-300))
    for _ in range(30):
        new = beta + step
        found = problem.evaluate(new)
        if np.isfinite(found[0]) and found[0] >= loglik - 1e-11 * (abs(loglik) + 1):
            return new, found
        step = step / 2
    return beta, problem.evaluate(beta)


@dataclass(frozen=True)
class Solved:
    """The maximum, told honestly: ``nan`` where there is none."""

    coef: Floats
    cov: Floats
    beta: Floats
    """The coefficients where the climb ended, for residuals."""
    spread: Floats
    """The covariance of all columns, 0 along what has no estimate."""
    finite: list[int]
    usable: list[int]
    loglik0: float
    loglik: float
    score: float
    converged: bool
    note: str | None


def solve(problem: Likelihood, events: int) -> Solved:
    """Maximise, and find the columns that have no estimate."""
    p = problem.p
    loglik0, u, info = problem.evaluate(np.zeros(p))
    use = _independent(info, problem)
    score = float("nan")
    if use:
        score = float(u[use] @ _inverse(info[np.ix_(use, use)]) @ u[use])
    top = _maximise(problem, use)
    gone, spread = _gone_flat(info, top.info, use)
    lost = set(top.infinite) | gone
    if not lost:
        spread[np.ix_(use, use)] = _inverse(top.info[np.ix_(use, use)])
    finite = [j for j in use if j not in lost]
    converged = top.converged or not finite
    if not converged:
        # Perhaps only the lost ones kept it from standing still.
        step = spread @ problem.evaluate(top.beta)[1]
        converged = bool((np.abs(step) * problem.span)[finite].max() < 1e-5)
    if not converged:
        finite = []
    coef = np.full(p, np.nan)
    cov = np.full((p, p), np.nan)
    coef[finite] = top.beta[finite]
    cov[np.ix_(finite, finite)] = spread[np.ix_(finite, finite)]
    notes = [
        text
        for text, true in (
            ("There are no events.", events == 0),
            (_NO_MAXIMUM, bool(lost)),
            (_NO_INFORMATION, events > 0 and len(use) < p),
            (_NOT_CONVERGED, not converged),
        )
        if true
    ]
    return Solved(
        coef=coef,
        cov=cov,
        beta=top.beta,
        spread=spread,
        finite=finite,
        usable=use,
        loglik0=loglik0,
        loglik=top.loglik,
        score=score,
        converged=len(finite) == p,
        note=" ".join(notes) or None,
    )


def _gone_flat(start: Floats, end: Floats, use: list[int]) -> tuple[set[int], Floats]:
    """The columns in a direction where the information of the start is gone.

    The likelihood rises for ever there. A first step can go so far that it stands
    still at once, and then the slope does not tell. Also gives the covariance over
    the other directions: two columns can run away together while their difference
    stays, and that is uncertain too.
    """
    at = np.ix_(use, use)
    size = np.sqrt(np.maximum(np.diag(start)[use], 1e-300))
    before, after = (m[at] / np.outer(size, size) for m in (start, end))
    values, vectors = np.linalg.eigh(after)
    flat = values < 1e-8 * np.einsum("ij,ik,kj->j", vectors, before, vectors)
    moved = (np.abs(vectors[:, flat]) > 1e-3).any(1)
    kept = vectors[:, ~flat] / size[:, None]
    cov = np.zeros_like(start)
    cov[at] = (kept / values[~flat]) @ kept.T
    return {j for j, m in zip(use, moved, strict=True) if m}, cov


def sandwich(rows: Floats, cov: Floats, cluster: Ints | None) -> Floats:
    """The robust covariance from the score residual of each row."""
    moved = rows @ cov
    if cluster is not None:
        k = int(cluster.max()) + 1 if len(cluster) else 0
        columns = [np.bincount(cluster, c, k) for c in moved.T]
        moved = np.column_stack(columns) if columns else np.zeros((k, 0))
    out = np.asarray(moved.T @ moved)
    # Residuals that are all 0 show no spread, which is not a perfect estimate.
    flat = ~(np.diag(out) > 1e-20 * np.diag(cov))
    out[flat] = out[:, flat] = np.nan
    return out


def _fit(problem: _Problem, cluster: Ints | None) -> CoxFit:
    events = int(problem.event.sum())
    top = solve(problem, events)
    problem.usable = top.usable
    robust = None
    if cluster is not None:
        at = np.ix_(top.finite, top.finite)
        robust = np.full((problem.p, problem.p), np.nan)
        robust[at] = sandwich(problem.residuals(top.beta), top.spread, cluster)[at]
    return CoxFit(
        coef=top.coef,
        cov=top.cov,
        robust_cov=robust,
        loglik0=top.loglik0,
        loglik=top.loglik,
        score_test=top.score,
        n=problem.n,
        events=events,
        converged=top.converged,
        note=top.note,
        score_test_df=len(top.usable),
        _problem=problem,
    )


def _independent(info: Floats, problem: Likelihood) -> list[int]:
    """The columns that carry information of their own, from left to right."""
    use: list[int] = []
    for j in range(problem.p):
        # Smaller than any real information, in units of the column.
        if not info[j, j] > 1e-12 * problem.span[j] ** 2:
            continue
        left = info[j, j]
        if use:
            c = info[use, j]
            left = left - c @ _inverse(info[np.ix_(use, use)]) @ c
        if left > 1e-9 * info[j, j]:
            use.append(j)
    return use


def _inverse(a: Floats) -> Floats:
    """The inverse, after all columns are brought to the same size."""
    if not len(a):
        return np.zeros((0, 0))
    size = np.sqrt(np.maximum(np.diag(a), 1e-300))
    scaled = a / np.outer(size, size)
    try:
        out = np.linalg.inv(scaled)
    except np.linalg.LinAlgError:
        out = np.linalg.pinv(scaled, hermitian=True)
    return np.asarray(out / np.outer(size, size))


def _quadratic(b: Floats, v: Floats) -> float:
    return float(b @ _inverse(v) @ b)


def _chi_square(
    value: float, df: int, method: str, n: int, note: str | None = None
) -> Answer:
    return Answer(
        measure="hazard ratio",
        statistic=value,
        df=float(df),
        p_value=float(stats.chi2.sf(value, df)) if df else float("nan"),
        method=method,
        n=n,
        note=note,
    )
