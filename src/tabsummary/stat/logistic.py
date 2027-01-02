"""Yes or no, and ordered answers: logistic regression as PROC LOGISTIC."""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import special, stats

from .._errors import InputError, one_of
from ._catalogue import Entry
from ._design import WEIGHTS, Design, Floats, as_list, by_column, find_level, is_missing
from ._design import make_design as _make_design
from ._fit import (
    NAN,
    TESTS,
    Fit,
    FitRow,
    Likelihood,
    More,
    Row,
    Scale,
    Solution,
    TestRow,
    _Record,
    coefficient_rows,
    estimate_row,
    flat_direction,
    level_rows,
    limits_name,
    newton,
    no_reference,
    not_estimable,
    outcome,
    subject_count,
    term_tests,
    undecided,
    wald_tests_on_part,
    with_means,
)
from ._input import confidence_level
from ._show import Rows

__all__ = ["logistic", "ordinal"]

METHODS = ("maximum likelihood", "firth")
INTERVALS = ("wald", "profile")

_ODDS = Scale(
    "log odds ratio",
    "log odds ratio",
    "adjusted proportion",
    "odds ratio",
    lambda x: float(special.expit(x)),
    lambda x: float(special.expit(x) * special.expit(-x)),
)
_HIGHER = Scale("log odds ratio", "log odds ratio", "", "odds ratio")


def logistic(
    event: ArrayLike,
    data: Mapping[str, Any],
    predictors: Iterable[str] | None = None,
    *,
    reference: Mapping[str, Any] | None = None,
    levels: Mapping[str, Sequence[Any]] | None = None,
    per: Mapping[str, float] | None = None,
    method: str = "maximum likelihood",
    ci: str = "wald",
    test: str = "wald",
    means: str | None = None,
    weights: str = "equal",
    id: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Fit:
    """Fit a logistic model and estimate odds ratios.

    What makes an event more likely?

    ``logistic(responder, {"TRT01A": arm, "AGE": age}, per={"AGE": 10})``.

    As PROC LOGISTIC: ``class trt01a / param=glm; model y(event='1') = trt01a age;``.
    ``ci="profile"`` is ``clodds=pl``, ``method="firth"`` is ``/ firth``.
    ``.more["roc_area"]`` is ``c``, and ``.more["hosmer_lemeshow"]`` is ``/ lackfit``.

    If a level has no event at all, or only events, its odds ratio has no value
    (separation). Then it is ``nan`` with a note. ``method="firth"`` gives a number.

    Parameters
    ----------
    event
        1 or ``True`` for the event, 0 or ``False`` for none.
    method
        ``"maximum likelihood"``, or ``"firth"``, which has a result also for a level
        without events or with events only.
    ci
        The limits of the ratios: ``"wald"``, the estimate plus and minus 1.96 standard
        errors on the log scale, or ``"profile"``, from the likelihood.
    test
        The test of each predictor in ``.tests``: ``"wald"`` or ``"likelihood ratio"``.
        The p-value of each ratio stays the Wald one.
    means
        The category that gets adjusted proportions and their odds ratios.

    The other words are those of ``linear``.
    """
    confidence = confidence_level(confidence)
    data = by_column(data)
    one_of(method, METHODS, "method")
    one_of(ci, INTERVALS, "ci")
    one_of(test, TESTS, "test")
    one_of(weights, WEIGHTS, "weights")
    y = outcome(event, "event")
    seen = y[~np.isnan(y)]
    if not np.isin(seen, (0, 1)).all():
        raise InputError(
            "event must be 1 for the event and 0 for none. Write a comparison: "
            "[r == 'Yes' for r in response]."
        )
    design = _make_design(
        data,
        predictors,
        reference=reference,
        levels=levels,
        per=per,
        complete=~np.isnan(y),
    )
    y = y[design.used]
    n, notes = design.n, [*design.notes, *design.overlap_notes()]
    firth = method == "firth"
    whole = _Binary(design.x, y, firth)
    everything = np.eye(design.rank)
    beta, loglik, converged = whole.fit(np.zeros(design.rank), everything)
    _, zero = whole.maximise(np.zeros(design.rank), flat_direction(design))
    rank = design.rank
    shown, model = design, whole
    if not firth and not whole.safe(beta):
        keep = undecided(design.x * np.where(y > 0, 1.0, -1.0)[:, None])
        if not keep.all():
            shown = design.with_(keep=keep)
            model = _Binary(shown.x, y[keep], False)
            beta, loglik, converged = model.fit(
                np.zeros(shown.rank), np.eye(shown.rank)
            )
            notes += _separation_notes(design, shown, y)
    if not converged:
        notes.append("The model did not converge. Do not use these estimates.")
    solution = Likelihood(beta, model.covariance(beta), loglik, model.maximise)
    limits = (lambda c: solution.profile(c, confidence)) if ci == "profile" else None
    name = "Profile likelihood" if ci == "profile" else "Wald"
    estimates, ratios = coefficient_rows(
        shown, solution, _ODDS, confidence, limits=limits, conf_method=name
    )
    tests = term_tests(shown, solution, test)
    if shown is not design:
        tests = wald_tests_on_part(
            design, shown, solution, whole.maximise, loglik, tests, test
        )
    chi = max(2 * (loglik - zero), 0.0)
    df = rank - flat_direction(design).shape[1]
    share = y.mean()
    score = NAN
    if 0 < share < 1:
        u = design.x.T @ (y - share)
        score = float(u @ u) / (n * share * (1 - share))
    of_rows = (shown, solution, y)
    fit = Fit(
        kind="logistic",
        method=(
            f"Logistic regression{', Firth penalty' if firth else ''}, "
            f"{limits_name(ci)}, "
            f"{'Wald' if test == 'wald' else 'likelihood ratio'} tests, type 3"
        ),
        confidence=confidence,
        estimates=estimates,
        ratios=ratios,
        tests=tests,
        overall_test=TestRow(
            "all predictors",
            df,
            None,
            chi if df else NAN,
            float(stats.chi2.sf(chi, df)) if df else NAN,
            "Likelihood ratio test of all predictors",
        ),
        fit=FitRow(
            "logistic",
            design.rows_read,
            n,
            subject_count(id, design, data),
            int(y.sum()),
            loglik,
            -2 * loglik + 2 * rank,
            -2 * loglik + math.log(n) * rank,
            converged,
        ),
        levels=level_rows(design, y),
        notes=tuple(notes),
        more=More(
            {
                "score_statistic": score,
                "log_likelihood_without_predictors": zero,
                # Cox and Snell: "R-Square" of PROC LOGISTIC / RSQUARE
                "r_squared": -math.expm1(2 * (zero - loglik) / n),
            },
            {
                "roc_area": partial(roc_area, *of_rows),
                "hosmer_lemeshow": partial(hosmer_lemeshow, *of_rows),
                "hosmer_lemeshow_groups": partial(hosmer_lemeshow_groups, *of_rows),
            },
        ),
        _design=shown,
        _solution=solution,
        _scale=_ODDS,
        _weights=weights,
    )
    return with_means(fit, means)


@dataclass(frozen=True, slots=True, repr=False)
class GroupRow(_Record):
    """Rows of alike probability: how many events they have and should have."""

    group: int
    rows: int
    events: int
    expected_events: float
    no_events: int
    expected_no_events: float


def _log_odds(design: Design, solution: Solution, y: Floats) -> Floats:
    """The expected log odds of each row. Equal rows have exactly the same.

    A row whose predictors tell the event has -inf or inf (see separation).
    """
    inside = np.round(design.x @ solution.beta, 10)
    if design.keep is None:
        return np.asarray(inside, dtype=np.float64)
    out = np.where(y > 0, math.inf, -math.inf)
    out[design.keep] = inside
    return out


def roc_area(design: Design, solution: Solution, y: Floats) -> float:
    """The area under the ROC curve of the model: c of PROC LOGISTIC."""
    yes, size = y.sum(), len(y)
    if yes in (0, size):
        return NAN
    ranks = stats.rankdata(_log_odds(design, solution, y))
    above = ranks[y > 0].sum() - yes * (yes + 1) / 2
    return float(above / (yes * (size - yes)))


def hosmer_lemeshow(design: Design, solution: Solution, y: Floats) -> TestRow:
    """Do the groups have as many events as the model expects? LACKFIT of SAS."""
    groups = hosmer_lemeshow_groups(design, solution, y)
    df, chi = max(len(groups) - 2, 0), NAN
    if df > 0:
        chi = math.fsum(
            (g.events - g.expected_events) ** 2 * g.rows / spread
            for g in groups
            if (spread := g.expected_events * g.expected_no_events) > 0
        )
    return TestRow(
        "all predictors",
        df,
        None,
        chi,
        float(stats.chi2.sf(chi, df)) if df > 0 else NAN,
        "Hosmer-Lemeshow test",
    )


def hosmer_lemeshow_groups(design: Design, solution: Solution, y: Floats) -> Rows:
    """At most 10 groups of alike probability.

    The groups are those of PROC LOGISTIC / LACKFIT, which are not always equal parts:
    rows of one probability stay together. SAS/STAT 15.1, "The Hosmer-Lemeshow
    Goodness-of-Fit Test".
    """
    p, size, most = _log_odds(design, solution, y), len(y), 10
    values, place, many = np.unique(p, return_inverse=True, return_counts=True)
    target = int(size / most + 0.5)
    group = np.zeros(len(values), dtype=np.intp)
    now = have = 0
    for i, count in enumerate(many.tolist()):
        # The first value of all always opens the first group.
        if i and now < most - 1 and not (
            have < target and have + count // 2 <= target
        ):  # fmt: skip
            now, have = now + 1, 0
        have += count
        group[i] = now
    if now and have < size / (2 * most):
        group[group == now] = now - 1
    of = group[place]
    rows, events = np.bincount(of), np.bincount(of, y)
    expected = np.bincount(of, special.expit(p))
    against = np.bincount(of, special.expit(-p))
    return Rows(
        GroupRow(
            group=i + 1,
            rows=int(rows[i]),
            events=int(events[i]),
            expected_events=float(expected[i]),
            no_events=int(rows[i] - events[i]),
            expected_no_events=float(against[i]),
        )
        for i in range(len(rows))
    )


class _Binary:
    """The likelihood of yes and no."""

    def __init__(self, x: Floats, y: Floats, firth: bool) -> None:
        self.x, self.y, self.firth = x, y, firth

    def value(self, b: Floats) -> float:
        eta = self.x @ b
        out = float((self.y * eta - np.logaddexp(0, eta)).sum())
        if self.firth:
            sign, logdet = np.linalg.slogdet(self.information(eta))
            out += 0.5 * logdet if sign > 0 else -math.inf
        return out

    def information(self, eta: Floats) -> Floats:
        w = special.expit(eta) * special.expit(-eta)
        return np.asarray((self.x * w[:, None]).T @ self.x, dtype=np.float64)

    def slopes(self, b: Floats) -> tuple[Floats, Floats]:
        eta = self.x @ b
        p = special.expit(eta)
        info = self.information(eta)
        rest = self.y - p
        if self.firth:
            root = self.x * np.sqrt(p * special.expit(-eta))[:, None]
            h = np.einsum("ij,ji->i", root, np.linalg.solve(info, root.T))
            rest = rest + h * (0.5 - p)
        return self.x.T @ rest, info

    def fit(self, start: Floats, free: Floats) -> tuple[Floats, float, bool]:
        return newton(start, free, self.value, self.slopes, 200, 5.0)

    def maximise(self, start: Floats, free: Floats) -> tuple[Floats, float]:
        b, best, _ = self.fit(start, free)
        return b, best

    def covariance(self, b: Floats) -> Floats:
        return np.linalg.inv(self.information(self.x @ b))

    def safe(self, b: Floats) -> bool:
        """No proportion is near 0 or 1, so the best point is a real one."""
        return float(np.abs(self.x @ b).max(initial=0.0)) < 12.0


def _separation_notes(design: Design, shown: Design, y: Floats) -> list[str]:
    lost = not_estimable(design, shown)
    if not lost:
        return []
    if y.min() == y.max():
        who = "all" if y[0] else "none"
        return [f"Odds ratio not estimable: {who} of the subjects have the event."]
    out = []
    for row in level_rows(design, y):
        if row.events in (0, row.rows):
            who = "none" if row.events == 0 else "all"
            text = f"{row.column} {row.level!r}: {who} of the subjects had the event."
            out.append(text + no_reference(row))
    out.append(
        f"Not estimable: {lost}. The predictors determine the event completely "
        "(separation). method='firth' gives an estimate."
    )
    return out


# ---- ordered answers ---------------------------------------------------------


def ordinal(
    value: ArrayLike,
    data: Mapping[str, Any],
    predictors: Iterable[str] | None = None,
    *,
    order: Sequence[Any] | None = None,
    reference: Mapping[str, Any] | None = None,
    levels: Mapping[str, Sequence[Any]] | None = None,
    per: Mapping[str, float] | None = None,
    ci: str = "wald",
    test: str = "wald",
    means: str | None = None,
    id: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Fit:
    """Fit an ordinal logistic model and estimate odds ratios.

    What raises the odds of a higher category?

    ``ordinal(severity, {"TRT01A": arm}, order=["Mild", "Moderate", "Severe"])``.
    One odds ratio holds for every cut of the scale (proportional odds). An odds
    ratio above 1 means: more often a category that stands later in ``order``.

    As PROC LOGISTIC with ``descending``. ``.more["proportional_odds"]`` is its score
    test of the assumption that one odds ratio is enough.

    Parameters
    ----------
    value
        The answer. Numbers or words.
    order
        The categories from low to high. Needed for words.
    means
        The category that gets odds ratios for each pair of its levels.

    The other words are those of ``linear`` and ``logistic``.
    """
    confidence = confidence_level(confidence)
    data = by_column(data)
    one_of(ci, INTERVALS, "ci")
    one_of(test, TESTS, "test")
    raw = as_list(value, "value")
    present = [v for v in raw if not is_missing(v)]
    if not present:
        raise InputError("value has only missing values.")
    if order is None:
        if any(isinstance(v, str) for v in present):
            raise InputError(
                "Give the order of the words, from low to high: "
                f"order={sorted(set(map(str, present)))!r}."
            )
        order = sorted(set(present))
    order = list(order)
    places = {v: find_level(v, order, "value", "order=") for v in set(present)}
    complete = np.array([not is_missing(v) for v in raw], dtype=bool)
    design = _make_design(
        data, predictors, reference=reference, levels=levels, per=per, complete=complete
    )
    codes = np.array(
        [places[v] for v, u in zip(raw, design.used, strict=True) if u], dtype=np.intp
    )
    notes = [*design.notes, *design.overlap_notes()]
    used = np.unique(codes)
    if len(used) < len(order):
        gone = [repr(order[i]) for i in range(len(order)) if i not in used]
        notes.append(f"Category not present in any complete row: {', '.join(gone)}.")
    if len(used) < 2:
        raise InputError("value has only one category. Nothing can be compared.")
    codes = np.searchsorted(used, codes)
    order = [order[i] for i in used]
    # The cuts take the place of the intercept.
    design = design.with_(groups=np.zeros(design.n, dtype=np.intp))
    model = _Ordered(design.x, codes, len(order))
    cuts, p, n = len(order) - 1, design.rank, design.n
    everything = np.eye(cuts + p)
    beta, loglik, converged = model.fit(model.start(), everything)
    _, zero, _ = model.fit(model.start(), everything[:, :cuts])
    design = design.with_(lead=cuts)
    whole = design
    eta = float(np.abs(design.x @ beta[cuts:]).max(initial=0.0))
    if not converged or loglik > -1e-6:
        converged = False
        notes.append(
            "The model did not converge, probably because a predictor determines the "
            "category completely (separation). No effect is estimable. Combine "
            "categories, or leave it out."
        )
        beta, cov = np.full(len(beta), NAN), np.full((len(beta),) * 2, NAN)
    elif eta > 12:
        # Where a coefficient ran away, no information is left. The rest is finite.
        values, vectors = np.linalg.eigh(model.expected(beta))
        lost = values < 1e-9 * values[-1]
        cov = (vectors[:, ~lost] / values[~lost]) @ vectors[:, ~lost].T
        if lost.any():
            design = design.with_(away=vectors[:, lost])
            if names := not_estimable(whole, design):
                notes.append(
                    f"Not estimable: {names}. The predictors determine the category "
                    "completely (separation). Leave one out, or combine categories."
                )
    else:
        cov = np.linalg.pinv(model.expected(beta))
    solution = Likelihood(beta, cov, loglik, model.maximise)
    profile = ci == "profile" and converged
    limits = (lambda c: solution.profile(c, confidence)) if profile else None
    name = "Profile likelihood" if ci == "profile" else "Wald"
    estimates, ratios = coefficient_rows(
        design,
        solution,
        _HIGHER,
        confidence,
        intercept=False,
        limits=limits,
        conf_method=name,
    )
    # The cuts are for the middle of the data. Move them to the reference.
    to_zero = whole.to_basis(design.intercept() - design.full.mean(0))
    thresholds = []
    for k in range(cuts):
        c = None if to_zero is None else np.eye(cuts + p)[k] - to_zero
        if c is not None and design.runs_away(c[None, :])[0]:
            c = None
        thresholds.append(
            estimate_row(
                solution,
                c,
                ("threshold",),
                (f"{order[k]} or lower",),
                (None,),
                "log odds",
                confidence,
                (),
            )
        )
    tests = term_tests(whole, solution, test)
    if design is not whole and test == "wald":
        tests = wald_tests_on_part(
            whole, design, solution, model.maximise, loglik, tests, test
        )
    chi = max(2 * (loglik - zero), 0.0)
    size = cuts + p
    fit = Fit(
        kind="ordinal",
        method=(
            f"Proportional odds model for a higher category, {limits_name(ci)}, "
            f"{'Wald' if test == 'wald' else 'likelihood ratio'} tests, type 3"
        ),
        confidence=confidence,
        estimates=(*thresholds, *estimates),
        ratios=ratios,
        tests=tests,
        overall_test=TestRow(
            "all predictors",
            p,
            None,
            chi if p else NAN,
            float(stats.chi2.sf(chi, p)) if p else NAN,
            "Likelihood ratio test of all predictors",
        ),
        fit=FitRow(
            "ordinal",
            design.rows_read,
            n,
            subject_count(id, design, data),
            None,
            loglik,
            -2 * loglik + 2 * size,
            -2 * loglik + math.log(n) * size,
            converged,
        ),
        levels=level_rows(design),
        notes=tuple(notes),
        more={
            "categories": tuple(order),
            "counts": tuple(int(i) for i in np.bincount(codes)),
            "proportional_odds": (
                model.assumption(beta) if converged and design is whole else None
            ),
        },
        _design=design,
        _solution=solution,
        _scale=_HIGHER,
        _predict=lambda new: _shares(design, solution, new, order, confidence),
    )
    return with_means(fit, means)


def _between(below: Floats, above: Floats) -> Floats:
    """The share between two cuts, away from 1 so that small ones keep their digits."""
    out = np.where(
        below > 0,
        special.expit(-below) - special.expit(-above),
        special.expit(above) - special.expit(below),
    )
    return np.asarray(out, dtype=np.float64)


class _Ordered:
    """The likelihood of an ordered answer.

    First the cuts, then the slopes: ``logit P(answer <= k) = cut[k] - x @ slope``.
    """

    def __init__(self, x: Floats, codes: Any, size: int) -> None:
        self.x, self.codes, self.cuts = x, codes, size - 1
        n = len(x)
        # Rows of the linear predictor above and below the answer.
        self.above = np.hstack([np.zeros((n, self.cuts)), -x])
        self.below = self.above.copy()
        self.top, self.low = codes == self.cuts, codes == 0
        self.above[np.flatnonzero(~self.top), codes[~self.top]] = 1.0
        self.below[np.flatnonzero(~self.low), codes[~self.low] - 1] = 1.0

    def start(self) -> Floats:
        share = np.cumsum(np.bincount(self.codes))[:-1] / len(self.codes)
        return np.concatenate([special.logit(share), np.zeros(self.x.shape[1])])

    def _parts(self, b: Floats) -> tuple[Floats, Floats, Floats]:
        above = np.where(self.top, np.inf, self.above @ b)
        below = np.where(self.low, -np.inf, self.below @ b)
        return above, below, _between(below, above)

    def value(self, b: Floats) -> float:
        share = self._parts(b)[2]
        return float(np.log(share).sum()) if (share > 0).all() else -math.inf

    def _curves(self, b: Floats) -> tuple[Floats, ...]:
        """First and second slopes of each row by its upper and lower cut."""
        above, below, share = self._parts(b)
        up = special.expit(above) * special.expit(-above)
        down = special.expit(below) * special.expit(-below)
        u, d = up / share, -down / share
        uu = up * (1 - 2 * special.expit(above)) / share - u**2
        dd = -down * (1 - 2 * special.expit(below)) / share - d**2
        return u, d, uu, dd

    def slopes(self, b: Floats) -> tuple[Floats, Floats]:
        u, d, uu, dd = self._curves(b)
        gradient = self.above.T @ u + self.below.T @ d
        cross = (self.above * (-u * d)[:, None]).T @ self.below
        curve = (
            (self.above * uu[:, None]).T @ self.above
            + (self.below * dd[:, None]).T @ self.below
            + cross
            + cross.T
        )
        return gradient, -curve

    def fit(self, start: Floats, free: Floats) -> tuple[Floats, float, bool]:
        return newton(start, free, self.value, self.slopes, 200, 5.0)

    def maximise(self, start: Floats, free: Floats) -> tuple[Floats, float]:
        """From any start: the cuts are put back in order first."""
        moved = start.copy()
        if not math.isfinite(self.value(moved)):
            # Add the usual cuts, as far as the allowed directions reach.
            moved = moved + free @ (free.T @ (self.start() - moved))
            slopes = moved[self.cuts :]
            if not math.isfinite(self.value(moved)):
                moved = np.concatenate([self.start()[: self.cuts], slopes])
        b, best, _ = self.fit(moved, free)
        return b, best

    def expected(self, b: Floats) -> Floats:
        """The expected information: PROC LOGISTIC takes its errors from it."""
        eta = b[: self.cuts] - (self.x @ b[self.cuts :])[:, None]
        f = special.expit(eta) * special.expit(-eta)
        end = np.full((len(eta), 1), np.inf)
        share = _between(np.hstack([-end, eta]), np.hstack([eta, end]))
        k = np.arange(self.cuts)
        w = np.zeros((len(eta), self.cuts, self.cuts))
        w[:, k, k] = f**2 * (1 / share[:, :-1] + 1 / share[:, 1:])
        between = -f[:, :-1] * f[:, 1:] / share[:, 1:-1]
        w[:, k[:-1], k[1:]] = between
        w[:, k[1:], k[:-1]] = between
        out = np.zeros((len(b), len(b)))
        c = self.cuts
        out[:c, :c] = w.sum(0)
        out[:c, c:] = -np.einsum("nkl,np->kp", w, self.x)
        out[c:, :c] = out[:c, c:].T
        out[c:, c:] = (self.x * w.sum((1, 2))[:, None]).T @ self.x
        return out

    def assumption(self, b: Floats) -> TestRow:
        """Score test: does each cut need slopes of its own?

        SAS/STAT, PROC LOGISTIC, "Score Statistics and Tests". With the observed
        information, which is what gives the number that SAS prints.
        """
        p, c = self.x.shape[1], self.cuts
        df = p * (c - 1)
        method = "Score test of proportional odds"
        if df == 0:
            return TestRow("proportional odds", 0, None, NAN, NAN, method)
        u, d, uu, dd = self._curves(b)
        z = np.hstack([np.ones((len(self.x), 1)), -self.x])
        size = p + 1
        info = np.zeros((c, size, c, size))
        score = np.zeros((c, size))
        for k in range(c):
            on, under = self.codes == k, self.codes == k + 1
            score[k] = z[on].T @ u[on] + z[under].T @ d[under]
            info[k, :, k] = -(z[on].T * uu[on]) @ z[on]
            info[k, :, k] -= (z[under].T * dd[under]) @ z[under]
            if k:
                both = (z[on].T * (u[on] * d[on])) @ z[on]
                info[k, :, k - 1] = info[k - 1, :, k] = both
        flat = score.ravel()
        inverse = np.linalg.pinv(info.reshape(c * size, c * size), rcond=1e-10)
        chi = float(flat @ inverse @ flat)
        return TestRow(
            "proportional odds", df, None, chi, float(stats.chi2.sf(chi, df)), method
        )


def _shares(
    design: Design,
    solution: Likelihood,
    data: Mapping[str, Any],
    order: Sequence[Any],
    confidence: float,
) -> list[Row]:
    """The expected proportion of each category, for each new row."""
    full, ok = design.rows(data)
    inside = design.all_to_basis(full - design.full.mean(0))
    cuts = design.lead
    out = []
    for c, fine in zip(inside, ok, strict=True):
        lines = np.eye(cuts, len(c)) - c
        eta = lines @ solution.beta
        eta[design.runs_away(lines)] = NAN
        p = np.concatenate([[0.0], special.expit(eta), [1.0]])
        f = special.expit(eta) * special.expit(-eta)
        slope = np.zeros((cuts + 2, len(c)))
        slope[1:-1] = f[:, None] * lines
        for k, name in enumerate(order):
            g = slope[k + 1] - slope[k]
            error = math.sqrt(float(g @ solution.cov @ g)) if fine else NAN
            share = float(p[k + 1] - p[k]) if fine else NAN
            q = float(stats.norm.ppf((1 + confidence) / 2)) * error
            low = max(share - q, 0.0) if fine else NAN
            high = min(share + q, 1.0) if fine else NAN
            out.append(
                Row(
                    ("answer",),
                    (name,),
                    (None,),
                    "expected proportion",
                    share,
                    error,
                    conf_low=low,
                    conf_high=high,
                    conf_method="Wald",
                )
            )
    return out


CATALOGUE = (
    Entry(
        name="Logistic regression (odds ratios)",
        question="Which predictors are associated with a binary outcome?",
        direct='ts.stat.logistic(responder, {"group": arm, "age": age})',
        in_table='.add_model("logistic", event={"died": 1}, '
        'predictors=["group", "age"], classes=["group"], '
        'reference={"group": "Placebo"})',
        sas="PROC LOGISTIC; MODEL y(EVENT='1') = ... / CLODDS=WALD, CLODDS=PL",
        r="glm(family = binomial)",
        words=(
            "odds ratio",
            "binary",
            "logit",
            "separation",
            "LACKFIT",
            "Hosmer-Lemeshow",
            "goodness of fit",
        ),
    ),
    Entry(
        name="Logistic regression with rare events (Firth)",
        question="Which predictors are associated with a rare event?",
        direct='ts.stat.logistic(event, {"group": arm}, method="firth")',
        in_table='.add_model("logistic", event={"died": 1}, '
        'predictors=["group"], classes=["group"], '
        'reference={"group": "Placebo"}, options={"method": "firth"})',
        sas="PROC LOGISTIC; MODEL / FIRTH",
        r="logistf::logistf()",
        words=("penalized likelihood", "separation", "zero events"),
    ),
    Entry(
        name="Proportional odds model",
        question="Which predictors are associated with an ordinal outcome, such as "
        "severity?",
        direct='ts.stat.ordinal(severity, {"group": arm}, order=["Mild", "Severe"])',
        in_table='.add_model("ordinal", value="severity", '
        'predictors=["group"], classes=["group"], '
        'reference={"group": "Placebo"})',
        sas="PROC LOGISTIC DESCENDING; MODEL with an ordered outcome",
        r="MASS::polr()",
        words=("ordinal", "cumulative logit", "ordered categories"),
    ),
)
