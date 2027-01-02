"""Proportions and scores compared inside strata, such as centres or age groups.

Tables are given as a list, one for each stratum, one row for each group:
``cmh([[[16, 11], [5, 20]], [[12, 16], [7, 19]]])``. For yes and no you can write
the events and the group sizes instead, one row for each stratum:
``cmh([[16, 5], [12, 7]], denominator=[[27, 25], [28, 26]])``.

Formulas: SAS/STAT 15.4, "The FREQ Procedure", Statistical Computations, and
the papers named at each function.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import exp, inf, isnan, nan, sqrt
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import stats
from scipy.special import ndtr

from .._errors import InputError, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._input import Floats, confidence_level, counts, numbers
from .shares import (
    _TOL,
    Limits,
    _chi_p,
    _Conditional,
    _Difference,
    _difference_fit,
    _less_likely,
    _margin_test,
    _margins,
    _merge,
    _open_end,
    _root,
    _score_variance,
    _table,
    _too_large,
    _two_sided,
    _wilson,
    _z,
    _z_of_limit,
)

__all__ = [
    "breslow_day",
    "cmh",
    "common_odds_ratio",
    "common_risk_difference",
    "common_risk_ratio",
    "gail_simon",
    "mantel_fleiss",
    "stratified_proportion",
    "van_elteren",
    "zelen",
]

# ---- input ---------------------------------------------------------------


def _layers(tables: Any, denominator: Any) -> list[Floats]:
    """Checked tables of one size, one for each stratum."""
    if denominator is not None:
        x, n = _wide(tables, "events"), _wide(denominator, "denominator")
        if x.shape != n.shape:
            raise InputError(
                f"events has {x.shape[0]} strata with {x.shape[1]} groups, "
                f"denominator= has {n.shape[0]} with {n.shape[1]}."
            )
        return [_table(a, b) for a, b in zip(x, n, strict=True)]
    try:
        out = [_table(t) for t in tables]
    except TypeError:
        raise InputError(_HOW) from None
    if not out or len({t.shape for t in out}) != 1:
        raise InputError(f"All strata need a table of the same size. {_HOW}")
    return out


_HOW = (
    "Give a list of tables, one for each stratum, such as "
    "[[[16, 11], [5, 20]], [[12, 16], [7, 19]]]."
)


def _wide(values: Any, name: str) -> Floats:
    try:
        out = np.asarray(values, dtype=np.float64)
    except (TypeError, ValueError):
        out = np.zeros(0)
    if out.ndim != 2 or out.size == 0:
        raise InputError(
            f"{name} needs one row for each stratum and one column for each "
            "group: [[16, 5], [12, 7]]."
        )
    return out


@dataclass(frozen=True, slots=True)
class _Two:
    """Yes and no in two groups, one entry for each stratum with both groups."""

    x1: Floats
    n1: Floats
    x2: Floats
    n2: Floats
    all: int
    """Every subject, also those in strata that cannot compare."""
    note: str | None

    @classmethod
    def read(cls, tables: Any, denominator: Any) -> _Two:
        layers = _layers(tables, denominator)
        if layers[0].shape != (2, 2):
            rows, columns = layers[0].shape
            raise InputError(
                "This needs two groups and two answers (2 by 2) in each stratum. "
                f"Yours are {rows} by {columns}. For larger tables use cmh()."
            )
        t = np.array(layers)
        n = t.sum(2)
        ok = (n > 0).all(1)
        left_out = int((~ok & (n.sum(1) > 0)).sum())
        note = None
        if left_out:
            some = "1 stratum" if left_out == 1 else f"{left_out} strata"
            note = f"Excluded: {some} with only one group (weight 0)."
        t, n = t[ok], n[ok]
        return cls(t[:, 0, 0], n[:, 0], t[:, 1, 0], n[:, 1], int(np.sum(layers)), note)

    @property
    def n(self) -> Floats:
        return self.n1 + self.n2

    @property
    def p1(self) -> Floats:
        return self.x1 / self.n1

    @property
    def p2(self) -> Floats:
        return self.x2 / self.n2

    @property
    def d(self) -> Floats:
        return self.p1 - self.p2

    @property
    def var(self) -> Floats:
        p1, p2 = self.p1, self.p2
        return p1 * (1 - p1) / self.n1 + p2 * (1 - p2) / self.n2

    @property
    def weight(self) -> Floats:
        """Mantel-Haenszel weights that add up to 1."""
        w = self.n1 * self.n2 / self.n
        return np.asarray(w / w.sum())

    def rows(self) -> list[tuple[float, float, float, float]]:
        return [
            (float(a), float(b), float(c), float(d))
            for a, b, c, d in zip(self.x1, self.n1, self.x2, self.n2, strict=True)
        ]


# ---- Cochran-Mantel-Haenszel ---------------------------------------------

_KINDS = {
    "any difference": "Cochran-Mantel-Haenszel test",
    "row means": "Cochran-Mantel-Haenszel test of row mean scores",
    "correlation": "Cochran-Mantel-Haenszel test of correlation",
}
_SCORES = ("table", "rank", "ridit", "modridit")


def _scores(total: Floats, how: str, own: Floats | None) -> Floats:
    """Scores of the columns (or rows) of one stratum."""
    if own is not None:
        return own
    if how == "table":
        return np.arange(1.0, len(total) + 1)
    ranks = np.cumsum(total) - total + (total + 1) / 2
    if how == "rank":
        return ranks
    return np.asarray(ranks / (total.sum() + (how == "modridit")))


def _own(values: Any, size: int, name: str) -> Floats | None:
    if values is None:
        return None
    out = numbers(values, name)
    if len(out) != size:
        raise InputError(f"{name}= has {len(out)} numbers, the tables need {size}.")
    return out


def cmh(
    tables: ArrayLike,
    denominator: ArrayLike | None = None,
    kind: str = "any difference",
    scores: str = "table",
    *,
    row_scores: ArrayLike | None = None,
    column_scores: ArrayLike | None = None,
) -> Answer:
    """Compare groups within strata with the Cochran-Mantel-Haenszel test.

    ``cmh(tables)``: a list of tables, one for each stratum, any size. One row for
    each group. Or ``cmh(events, denominator)`` for yes and no.

    ``kind`` is the question, as the three lines of SAS ``TABLES s*g*r / CMH``:

    - ``"any difference"`` (general association): do the groups differ in any way? It
      needs no order and has no scores. The default.
    - ``"row means"`` (row mean scores differ): do the groups differ in their mean
      score? The categories have an order.
    - ``"correlation"`` (nonzero correlation): does the score rise or fall from group to
      group? Groups and categories have an order.

    For two groups with yes and no, all three give the same result with the default
    scores.

    ``scores`` are the numbers of the ordered categories for the last two questions
    (``SCORES=``):

    - ``"table"``: 1, 2, 3 and so on, with equal steps. The default.
    - ``"rank"``: the mean rank of the category in its stratum. The size of a step then
      depends on the number of subjects.
    - ``"ridit"``: the rank divided by the number of subjects in the stratum.
    - ``"modridit"``: the rank divided by this number plus 1. With ``"row means"`` and
      two groups it is the test of ``van_elteren``.

    Your own numbers come first: ``column_scores`` for the categories, and
    ``row_scores`` for the groups, such as doses, with ``"correlation"``. SAS takes the
    values of the categories themselves when they are numbers. Landis, Heyman and Koch
    1978, Int Stat Rev 46:237.
    """
    one_of(kind, _KINDS, "kind")
    one_of(scores, _SCORES, "scores")
    if kind == "any difference" and (
        scores != "table" or row_scores is not None or column_scores is not None
    ):
        raise InputError(
            'kind="any difference" has no scores. Write kind="row means" or '
            'kind="correlation" with them.'
        )
    if kind == "row means" and row_scores is not None:
        raise InputError(
            'kind="row means" has no scores for the groups. Write '
            'kind="correlation" for them, or column_scores= for the categories.'
        )
    layers = _layers(tables, denominator)
    r, c = layers[0].shape
    own_rows = _own(row_scores, r, "row_scores")
    own_columns = _own(column_scores, c, "column_scores")
    whole = np.sum(layers, axis=0)
    rows, columns = whole.sum(1) > 0, whole.sum(0) > 0
    use = [t for t in layers if t.sum() > 1]
    out = Answer(
        "association",
        statistic=nan,
        p_value=nan,
        method=_KINDS[kind],
        n=int(whole.sum()),
    )
    if rows.sum() < 2 or columns.sum() < 2:
        return out.with_(note="Not estimable: only one group or one category.")
    top: Any = 0.0
    var: Any = 0.0
    lonely = 0
    for t in use:
        n, pr, pc = t.sum(), t.sum(1) / t.sum(), t.sum(0) / t.sum()
        lonely += int((pr > 0).sum() < 2)
        # B: what is compared of the rows and of the columns.
        b_row = np.eye(r)[rows][:-1]
        b_column = np.eye(c)[columns][:-1]
        if kind != "any difference":
            b_column = _scores(t.sum(0), scores, own_columns)[None, :]
        if kind == "correlation":
            b_row = _scores(t.sum(1), scores, own_rows)[None, :]
        top = top + (b_row @ (t - n * np.outer(pr, pc)) @ b_column.T).ravel()
        of_rows = b_row @ (np.diag(pr) - np.outer(pr, pr)) @ b_row.T
        of_columns = b_column @ (np.diag(pc) - np.outer(pc, pc)) @ b_column.T
        var = var + n * n / (n - 1) * np.kron(of_rows, of_columns)
    df = int(np.linalg.matrix_rank(var, hermitian=True)) if use else 0
    if df == 0:
        return out.with_(
            note="Not estimable: no stratum has two groups with different responses."
        )
    value = float(top @ np.linalg.pinv(var, hermitian=True) @ top)
    note = None
    if lonely:
        some = "1 stratum" if lonely == 1 else f"{lonely} strata"
        note = f"Excluded: {some} with only one group (weight 0)."
    return out.with_(statistic=value, df=df, p_value=_chi_p(value, df), note=note)


# ---- common ratios -------------------------------------------------------

_COMMON_ODDS = {"mantel-haenszel": "Mantel-Haenszel", "exact": "exact conditional"}


def common_odds_ratio(
    tables: ArrayLike,
    denominator: ArrayLike | None = None,
    method: str = "mantel-haenszel",
    confidence: float = 0.95,
) -> Answer:
    """Estimate one odds ratio for all strata, first group against second.

    - ``"mantel-haenszel"``: the variance of Robins, Breslow and Greenland 1986,
      Biometrics 42:311 (SAS: ``TABLES / CMH``). The p-value is the CMH test. The
      default. ``mantel_fleiss`` tells if the counts are large enough for it.
    - ``"exact"``: exact limits and p-value (SAS: ``EXACT COMOR``), for small counts.

    The estimate is always that of Mantel-Haenszel; ``more["conditional_estimate"]`` of
    the exact method is the one of R, ``mantelhaen.test(exact = TRUE)``. Without events
    in the second group ``estimate`` and ``conf_high`` are ``nan``, and the exact method
    still gives ``conf_low``.
    """
    name = _COMMON_ODDS[one_of(method, _COMMON_ODDS, "method")]
    level = confidence_level(confidence)
    s = _Two.read(tables, denominator)
    y1, y2, n = s.n1 - s.x1, s.n2 - s.x2, s.n
    r, q = s.x1 * y2 / n, s.x2 * y1 / n
    ratio = float(r.sum() / q.sum()) if q.sum() > 0 else nan
    out = Answer(
        "common odds ratio",
        ratio,
        None,
        nan,
        nan,
        level,
        name,
        p_value=nan,
        n=s.all,
        note=s.note,
    )
    events = float((s.x1 + s.x2).sum())
    if len(n) == 0 or events in (0, float(n.sum())):
        return out.with_(estimate=nan, note=s.note or "All responses are the same.")
    if method == "exact":
        rows = s.rows()
        law, seen = _Conditional.of(rows), int(s.x1.sum())
        if len(law.log_weight) == 1:
            return out.with_(
                estimate=nan, note="Not estimable: no stratum has both groups."
            )
        low, high = law.interval(seen, float(ndtr(-_z(level))), 1.0)
        out = out.with_(
            p_value=_less_likely(law.chances(0.0), seen - law.low),
            method="Exact test of the common odds ratio",
            more={"conditional_estimate": law.estimate(seen)},
        )
        return _open_end(out, low, high)
    test = cmh(np.stack([np.stack([s.x1, y1], 1), np.stack([s.x2, y2], 1)], 1))
    out = out.with_(statistic=test.statistic, df=test.df, p_value=test.p_value)
    out = out.with_(method=test.method)
    if not r.sum() or not q.sum():
        return out.with_(note=out.note or _NO_LIMITS)
    good, bad = (s.x1 + y2) / n, (s.x2 + y1) / n
    v = float(
        (good * r).sum() / (2 * r.sum() ** 2)
        + (good * q + bad * r).sum() / (2 * r.sum() * q.sum())
        + (bad * q).sum() / (2 * q.sum() ** 2)
    )
    return _log_limits(out, ratio, v, _z(level))


_EMPTY = "The strata have no subjects."
_NO_LIMITS = 'A group has no events in any stratum. method="exact" gives a limit.'


def _log_limits(out: Answer, ratio: float, v: float, z: float) -> Answer:
    se = sqrt(v)
    return out.with_(
        conf_low=ratio * exp(-z * se),
        conf_high=ratio * exp(z * se),
        more={"log_std_error": se},
    )


def common_risk_ratio(
    tables: ArrayLike, denominator: ArrayLike | None = None, confidence: float = 0.95
) -> Answer:
    """Estimate one risk ratio for all strata, first group divided by second.

    Mantel-Haenszel with the variance of Greenland and Robins 1985, Biometrics
    41:55. The p-value is the CMH test. SAS: ``TABLES / CMH``, relative risk.
    """
    level = confidence_level(confidence)
    s = _Two.read(tables, denominator)
    r, q = s.x1 * s.n2 / s.n, s.x2 * s.n1 / s.n
    ratio = float(r.sum() / q.sum()) if q.sum() > 0 else nan
    out = Answer(
        "common risk ratio",
        ratio,
        None,
        nan,
        nan,
        level,
        "Mantel-Haenszel",
        n=s.all,
        note=s.note,
        p_value=nan,
    )
    if len(r) == 0:
        return out.with_(note=s.note or _EMPTY)
    y1, y2 = s.n1 - s.x1, s.n2 - s.x2
    test = cmh(np.stack([np.stack([s.x1, y1], 1), np.stack([s.x2, y2], 1)], 1))
    out = out.with_(
        statistic=test.statistic, df=test.df, p_value=test.p_value, method=test.method
    )
    top = s.n1 * s.n2 * (s.x1 + s.x2) - s.x1 * s.x2 * s.n
    if not r.sum() or not q.sum() or not (top / s.n**2).sum():
        return out.with_(
            note=out.note
            or "Not estimable: a group with no events, or events in all subjects."
        )
    v = float((top / s.n**2).sum() / (r.sum() * q.sum()))
    return _log_limits(out, ratio, v, _z(level))


# ---- common difference ---------------------------------------------------

_COMMON = {
    "mantel-haenszel": ("Mantel-Haenszel, Sato variance", "Mantel-Haenszel test"),
    "miettinen-nurminen": (
        "stratified Miettinen-Nurminen",
        "Stratified Miettinen-Nurminen score test",
    ),
    "miettinen-nurminen cmh weights": (
        "stratified Miettinen-Nurminen, CMH weights",
        "Stratified Miettinen-Nurminen score test, CMH weights",
    ),
    "newcombe": ("stratified Newcombe, CMH weights", ""),
    "minimum risk": ("minimum risk", "Minimum risk test"),
    "minimum risk uncorrected": (
        "minimum risk, no continuity correction",
        "Minimum risk test, no continuity correction",
    ),
    "summary score": ("summary score", "Summary score test"),
}


def common_risk_difference(
    tables: ArrayLike,
    denominator: ArrayLike | None = None,
    method: str = "mantel-haenszel",
    confidence: float | None = None,
    *,
    not_worse_by: float | None = None,
    higher_is_better: bool | None = None,
    equal_within: float | Sequence[float] | None = None,
) -> Answer:
    """Estimate one difference of two proportions for all strata.

    First group minus second.

    ``common_risk_difference([[16, 5], [12, 7]], denominator=[[27, 25], [28, 26]])``.

    ``method``, with n1 and n2 the group sizes of a stratum:

    - ``"mantel-haenszel"``: weights n1 n2 / (n1 + n2), variance of Sato 1989,
      Biometrics 45:1323. SAS: ``COMMONRISKDIFF(CL=MH)``, the default there.
    - ``"miettinen-nurminen"``: the score method of Miettinen and Nurminen 1985
      with their own weights, 1 / (v / n1 + 1 / n2). v is R1 (1 - R1) divided by
      R2 (1 - R2); R1 and R2 are the weighted means of the most likely proportions
      under the tested difference, so the weights are found by repetition, at each
      limit again. The estimate is where the score is 0.
    - ``"miettinen-nurminen cmh weights"``: the same score, but always with the
      weights n1 n2 / (n1 + n2). Most analysis plans mean this one. The estimate
      is that of Mantel-Haenszel.
    - ``"newcombe"``: from stratified Wilson limits with the CMH weights, Yan and
      Su 2010, Stat Biopharm Res 2:329. SAS: ``CL=NEWCOMBE``.
    - ``"minimum risk"``: weights of Mehrotra and Railkar 2000, Stat Med 19:811,
      with continuity correction. SAS: ``CL=MR``; ``"minimum risk uncorrected"``
      is ``CORRECT=NO``.
    - ``"summary score"``: score limits of each stratum, joined by their width.
      SAS: ``CL=SCORE``. It is not a stratified score method.

    All methods but ``"newcombe"`` have a p-value. Newcombe has one only with a margin.

    A stratum with only one group has weight 0; the note counts them.
    ``not_worse_by``, ``higher_is_better`` and ``equal_within`` work as in
    ``risk_difference``. The p-value then belongs to the interval.
    ``more["weights"]`` holds the weights, where they are fixed.
    """
    one_of(method, _COMMON, "method")
    limits = _margins(not_worse_by, higher_is_better, equal_within)
    level = confidence_level(
        (0.90 if equal_within is not None else 0.95)
        if confidence is None
        else confidence
    )
    s = _Two.read(tables, denominator)
    name, test = _COMMON[method]
    out = Answer(
        "common risk difference", nan, nan, nan, nan, level, name, n=s.all, note=s.note
    )
    if len(s.n) == 0:
        return out.with_(note=s.note or _EMPTY)
    how = _HOW_COMMON[method](s, _z(level))
    if how is None:
        return out.with_(
            estimate=float((s.weight * s.d).sum()),
            note=s.note
            or "The variance is 0 in a stratum, so this method has no weight for it. "
            'Use method="mantel-haenszel".',
        )
    low, high = how.interval(_z(level))
    out = out.with_(
        estimate=how.estimate,
        std_error=how.std_error,
        conf_low=low,
        conf_high=high,
        more={} if how.weights is None else {"weights": how.weights},
    )
    if isnan(low):
        out = out.with_(note=s.note or 'The variance is 0. Use method="newcombe".')
    if limits is not None:
        return _margin_test(
            out,
            limits,
            lambda d: float(ndtr(-how.against(d))),
            lambda d: float(ndtr(how.against(d))),
            test or name,
        )
    if test:
        z = how.test
        out = out.with_(
            statistic=z, p_value=nan if isnan(z) else _two_sided(z), method=test
        )
    return out


@dataclass(frozen=True, slots=True)
class _Common:
    estimate: float
    std_error: float | None
    interval: Callable[[float], Limits]
    against: Callable[[float], float]
    """The z against a given difference."""
    test: float
    """The z of the test of no difference."""
    weights: Floats | None = None


def _normal(d: float, se: float, weights: Floats) -> _Common:
    def interval(z: float) -> Limits:
        if se == 0:
            return nan, nan
        return max(d - z * se, -1.0), min(d + z * se, 1.0)

    def against(d0: float) -> float:
        return (d - d0) / se if se > 0 else nan

    return _Common(d, se, interval, against, against(0.0), weights)


def _by_mantel_haenszel(s: _Two) -> _Common:
    d, w = float((s.weight * s.d).sum()), s.n1 * s.n2 / s.n
    p = s.n1**2 * s.x2 - s.n2**2 * s.x1 + s.n1 * s.n2 * (s.n2 - s.n1) / 2
    q = (s.x1 * (s.n2 - s.x2) + s.x2 * (s.n1 - s.x1)) / (2 * s.n)
    var = (d * float((p / s.n**2).sum()) + float(q.sum())) / float(w.sum()) ** 2
    return _normal(d, sqrt(max(var, 0)), s.weight)


def _own_weights(s: _Two, d: float) -> Floats:
    """The weights of Miettinen and Nurminen 1985 at the difference ``d``."""
    q1, q2 = _difference_fit(s.p1, s.n1, s.p2, s.n2, d)
    w = s.weight
    for _ in range(500):
        r1, r2 = float((w * q1).sum()), float((w * q2).sum())
        v1, v2 = r1 * (1 - r1), r2 * (1 - r2)
        if v1 + v2 <= 0:
            return w
        new = 1 / (v1 / s.n1 + v2 / s.n2)
        new = new / new.sum()
        if np.abs(new - w).max() < 1e-14:
            return new
        w = new
    return w


def _by_score(s: _Two, fixed: bool) -> _Common:
    def score(d: float) -> float:
        w = s.weight if fixed else _own_weights(s, d)
        var = _score_variance(s.p1, s.n1, s.p2, s.n2, d, True)
        top, under = float((w * (s.d - d)).sum()), sqrt(float((w**2 * var).sum()))
        if abs(top) < 1e-15:
            return 0.0
        return top / under if under > 0 else inf * top

    middle = float((s.weight * s.d).sum())
    if not fixed and score(middle) != 0:
        up = score(middle) > 0
        middle = _root(score, *((middle, 1.0) if up else (-1.0, middle)))

    def interval(z: float) -> Limits:
        return (
            _root(lambda d: score(d) - z, -1.0, middle),
            _root(lambda d: score(d) + z, middle, 1.0),
        )

    weights = s.weight if fixed else _own_weights(s, middle)
    return _Common(middle, None, interval, score, score(0.0), weights)


def _wilson_strata(x: Floats, n: Floats, w: Floats, z: float) -> tuple[float, float]:
    """Stratified Wilson limits for given weights, Yan and Su 2010."""
    p = x / n
    v = p * (1 - p) / n
    if v.sum() == 0:
        v = 1 / n
    own = z * sqrt(float((w**2 * v).sum())) / float((w * np.sqrt(v)).sum())
    each = [_wilson(float(a), float(b), own) for a, b in zip(x, n, strict=True)]
    low, high = (w[:, None] * np.array(each)).sum(0)
    return float(low), float(high)


def _by_newcombe(s: _Two) -> _Common:
    w, d = s.weight, float((s.weight * s.d).sum())
    a1, a2 = float((w**2 / s.n1).sum()), float((w**2 / s.n2).sum())

    def interval(z: float) -> Limits:
        l1, u1 = _wilson_strata(s.x1, s.n1, w, z)
        l2, u2 = _wilson_strata(s.x2, s.n2, w, z)
        low = d - z * sqrt(max(a1 * l1 * (1 - l1) + a2 * u2 * (1 - u2), 0))
        high = d + z * sqrt(max(a2 * l2 * (1 - l2) + a1 * u1 * (1 - u1), 0))
        return max(low, -1.0), min(high, 1.0)

    return _Common(d, None, interval, lambda d0: _z_of_limit(interval, d0), nan, w)


def _by_minimum_risk(s: _Two, correct: bool) -> _Common | None:
    d, v, f = s.d, s.var, s.n / s.n.sum()
    if (v == 0).any():
        return None
    u = 1 / v
    a = d * u.sum() - (d * u).sum()
    b = u * (1 + a * float((f * d).sum()))
    under = u.sum() + float((a * d * u).sum())
    w = b / u.sum() - a * u / under * float((d * b).sum()) / u.sum()
    mean, se = float((w * d).sum()), sqrt(float((w**2 * v).sum()))
    c = 0.1875 / float((s.n1 * s.n2 / s.n).sum()) if correct else 0.0
    if c >= abs(mean):
        c = 0.0

    def interval(z: float) -> Limits:
        return max(mean - c - z * se, -1.0), min(mean + c + z * se, 1.0)

    p = (s.x1 + s.x2) / s.n
    null = float((w**2 * p * (1 - p) * (1 / s.n1 + 1 / s.n2)).sum())
    test = (mean - (c if mean > 0 else -c)) / sqrt(null)
    return _Common(mean, se, interval, lambda d0: _z_of_limit(interval, d0), test, w)


def _by_summary_score(s: _Two, quantile: float) -> _Common:
    def at(z: float) -> tuple[float, float, Floats]:
        ends = np.array(
            [_Difference(*r, "miettinen-nurminen").interval(z) for r in s.rows()]
        )
        middle, se = ends.mean(1), (ends[:, 1] - ends[:, 0]) / (2 * z)
        u = 1 / se**2
        return float((middle * u).sum() / u.sum()), 1 / sqrt(u.sum()), u / u.sum()

    def interval(z: float) -> Limits:
        d, se, _ = at(max(z, 1e-6))
        return max(d - z * se, -1.0), min(d + z * se, 1.0)

    d, se, w = at(quantile)
    return _Common(d, se, interval, lambda d0: _z_of_limit(interval, d0), d / se, w)


_HOW_COMMON: dict[str, Callable[[_Two, float], _Common | None]] = {
    "mantel-haenszel": lambda s, _: _by_mantel_haenszel(s),
    "miettinen-nurminen": lambda s, _: _by_score(s, False),
    "miettinen-nurminen cmh weights": lambda s, _: _by_score(s, True),
    "newcombe": lambda s, _: _by_newcombe(s),
    "minimum risk": lambda s, _: _by_minimum_risk(s, True),
    "minimum risk uncorrected": lambda s, _: _by_minimum_risk(s, False),
    "summary score": _by_summary_score,
}


# ---- one share over strata -----------------------------------------------


def stratified_proportion(
    events: ArrayLike,
    denominator: ArrayLike,
    weights: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Answer:
    """Estimate one proportion over strata, with a stratified Wilson interval.

    ``stratified_proportion([20, 35, 12], denominator=[50, 60, 20])``, one number for
    each stratum. Without ``weights`` they are those of Yan and Su 2010, Stat
    Biopharm Res 2:329, that make the interval narrow: proportional to
    (1 + z^2/n)^2 / (p (1 - p) / n + z^2 / (4 n^2)), where z is the quantile of
    the strata, found by repetition. Your own ``weights`` are divided by their
    sum. The estimate is the weighted mean; ``more["weights"]`` holds the weights.
    """
    level = confidence_level(confidence)
    x, n = counts(events, denominator)
    own = None
    if weights is not None:
        own = numbers(weights, "weights")
        if len(own) != len(x) or (own < 0).any() or own[n > 0].sum() <= 0:
            raise InputError("weights= needs one number, 0 or more, for each stratum.")
        own = own[n > 0]
    x, n = x[n > 0], n[n > 0]
    out = Answer(
        "stratified proportion",
        nan,
        None,
        nan,
        nan,
        level,
        "stratified Wilson",
        n=int(n.sum()),
    )
    if len(n) == 0:
        return out.with_(note="The strata have no subjects.")
    z, p = _z(level), x / n
    w = _yan_su(p, n, z) if own is None else own / own.sum()
    low, high = _wilson_strata(x, n, w, z)
    return out.with_(
        estimate=float((w * p).sum()),
        conf_low=low,
        conf_high=high,
        more={"weights": w, "shares": p},
    )


def _yan_su(p: Floats, n: Floats, z: float) -> Floats:
    v = p * (1 - p) / n
    spread = v if v.sum() > 0 else 1 / n
    w = np.full(len(n), 1 / len(n))
    for _ in range(1000):
        own = z * sqrt(float((w**2 * spread).sum()))
        own /= float((w * np.sqrt(spread)).sum()) or 1.0
        new = (1 + own**2 / n) ** 2 / (v + own**2 / (4 * n**2))
        new = new / new.sum()
        if np.abs(new - w).max() < 1e-14:
            break
        w = new
    return np.asarray(new)


# ---- is the effect equal in all strata -----------------------------------


def breslow_day(
    tables: ArrayLike, denominator: ArrayLike | None = None, tarone: bool = True
) -> Answer:
    """Test whether the odds ratio is the same in all strata (Breslow-Day).

    ``breslow_day(tables)``. ``tarone=True`` is the adjusted statistic (SAS:
    ``TABLES / CMH(BDT)``), ``tarone=False`` the one that ``TABLES / CMH`` prints.
    A stratum without events, or where everybody has the event, says nothing about
    it and does not count for the degrees of freedom.
    Breslow and Day 1980, page 142; Tarone 1985, Biometrika 72:91.
    """
    s = _Two.read(tables, denominator)
    m = s.x1 + s.x2
    ok = (m > 0) & (m < s.n)
    name = "Breslow-Day test" + (" with Tarone's adjustment" if tarone else "")
    k = int(ok.sum())
    out = Answer(
        "equal odds ratios",
        statistic=nan,
        df=max(k - 1, 0),
        p_value=nan,
        method=name,
        n=s.all,
        note=s.note,
    )
    r = float((s.x1 * (s.n2 - s.x2) / s.n).sum())
    q = float((s.x2 * (s.n1 - s.x1) / s.n).sum())
    if k < 2 or r == 0 or q == 0:
        few = "Not estimable: no common odds ratio, or fewer than two strata."
        return out.with_(note=s.note or few)
    psi = r / q
    x1, n1, n2, m = s.x1[ok], s.n1[ok], s.n2[ok], m[ok]
    # Expected events of the first group: a (n2 - m + a) = psi (n1 - a) (m - a).
    b = n2 - m + psi * (n1 + m)
    root = np.sqrt(b**2 + 4 * (1 - psi) * psi * n1 * m)
    a = 2 * psi * n1 * m / (b + root)
    var = 1 / (1 / a + 1 / (m - a) + 1 / (n1 - a) + 1 / (n2 - m + a))
    value = float(((x1 - a) ** 2 / var).sum())
    if tarone:
        value -= float((x1 - a).sum()) ** 2 / float(var.sum())
    return out.with_(
        statistic=value, p_value=_chi_p(value, k - 1), more={"odds_ratio": psi}
    )


def zelen(
    tables: ArrayLike, denominator: ArrayLike | None = None, limit: int = 30_000_000
) -> Answer:
    """Test exactly whether the odds ratio is the same in all strata (Zelen).

    The chance of all sets of tables that are not more likely than yours, with all
    margins and the total number of events in the first group fixed. SAS: ``EXACT
    EQOR``. Zelen 1971, Biometrika 58:129. ``limit`` stops a set that is too large.
    """
    s = _Two.read(tables, denominator)
    out = Answer(
        "equal odds ratios",
        p_value=nan,
        method="Zelen exact test of equal odds ratios",
        n=s.all,
        note=s.note,
    )
    laws = [(_Conditional.of([row]), int(row[0])) for row in s.rows()]
    laws = [(law, x) for law, x in laws if len(law.log_weight) > 1]
    if len(laws) < 2:
        return out.with_(
            note=s.note or "Not estimable: fewer than two strata have both groups."
        )
    laws.sort(key=lambda v: len(v[0].log_weight))
    each = [(law.k - law.low, np.log(law.chances(0.0)), x - law.low) for law, x in laws]
    goal = sum(x for _, _, x in each)
    edge = sum(float(w[x]) for _, w, x in each) + _TOL
    # A place is the events so far; for each all different chances are kept.
    at, value, often = np.zeros(1, np.int64), np.zeros(1), np.ones(1)
    work = 0
    for k, w, _ in each[:-1]:
        work += len(at) * len(k)
        if work > limit:
            raise _too_large("Zelen's exact test", "Use breslow_day() instead.")
        at, value, often = _merge(
            np.add.outer(at, k).ravel(),
            np.add.outer(value, w).ravel(),
            np.repeat(often, len(k)),
        )
        at, value, often = (v[at <= goal] for v in (at, value, often))
    k, w, _ = each[-1]
    rest = goal - at
    fits = rest < len(k)
    value, often = value[fits] + w[rest[fits]], often[fits]
    chance = often * np.exp(value)
    p = float(chance[value <= edge].sum() / chance.sum())
    return out.with_(p_value=min(p, 1.0))


def gail_simon(
    tables: ArrayLike | None = None,
    denominator: ArrayLike | None = None,
    *,
    estimates: ArrayLike | None = None,
    std_errors: ArrayLike | None = None,
) -> Answer:
    """Test whether the direction of an effect differs between strata (Gail-Simon).

    Is one group better in some strata and worse in others?

    ``gail_simon(tables)`` uses the difference of proportions in each stratum. For
    any other effect give ``estimates=`` and ``std_errors=``, one for each stratum. A
    small p-value says that the direction really changes (a qualitative
    interaction). SAS: ``TABLES / GAILSIMON``. ``more`` holds the two one-sided
    statistics. Gail and Simon 1985, Biometrics 41:361.
    """
    note: str | None = None
    if tables is not None:
        if estimates is not None or std_errors is not None:
            raise InputError("Give tables, or estimates= and std_errors=, not both.")
        s = _Two.read(tables, denominator)
        d, var, n, note = s.d, s.var, s.all, s.note
    else:
        if estimates is None or std_errors is None:
            raise InputError("Give tables, or both estimates= and std_errors=.")
        d = numbers(estimates, "estimates", True)
        se = numbers(std_errors, "std_errors", True)
        if len(d) != len(se):
            raise InputError(f"There are {len(d)} estimates, {len(se)} errors.")
        both = ~np.isnan(d) & ~np.isnan(se)
        d, var, n = d[both], se[both] ** 2, None
    ok = var > 0
    if not ok.all():
        note = note or "Excluded: strata with a variance of 0."
    z = d[ok] / np.sqrt(var[ok])
    k = len(z)
    out = Answer(
        "change of direction",
        statistic=nan,
        p_value=nan,
        method="Gail-Simon test",
        n=n,
        note=note,
    )
    if k < 2:
        return out.with_(note=note or "Two or more strata are required.")
    up, down = float((z[z > 0] ** 2).sum()), float((z[z < 0] ** 2).sum())

    def p(q: float, of: int) -> float:
        h = np.arange(1, of + 1)
        return float((stats.chi2.sf(q, h) * stats.binom.pmf(h, of, 0.5)).sum())

    # With q = 0 the chance of no positive (negative) one at all is added: p = 1.
    q = min(up, down)
    more = {
        "positive": up,
        "negative": down,
        "p_positive": p(up, k) if up else 1.0,
        "p_negative": p(down, k) if down else 1.0,
    }
    return out.with_(statistic=q, p_value=p(q, k - 1) if q else 1.0, more=more)


def mantel_fleiss(tables: ArrayLike, denominator: ArrayLike | None = None) -> Answer:
    """Check whether the counts are large enough for the CMH test (Mantel-Fleiss).

    The statistic is the criterion of Mantel and Fleiss 1980, Am J Epidemiol
    112:129: how far the expected events of the first group are from the smallest
    and the largest possible number. 5 or more is enough; ``more["enough"]`` says
    so. If not, use ``common_odds_ratio(method="exact")``.
    SAS: ``TABLES / CMH(MANTELFLEISS)``.
    """
    s = _Two.read(tables, denominator)
    m = s.x1 + s.x2
    out = Answer("Mantel-Fleiss criterion", statistic=nan, n=s.all, note=s.note)
    if len(m) == 0:
        return out.with_(note=s.note or _EMPTY)
    mean = float((s.n1 * m / s.n).sum())
    low = float(np.maximum(0, m - s.n2).sum())
    high = float(np.minimum(s.n1, m).sum())
    value = min(mean - low, high - mean)
    enough = value >= 5
    if not enough:
        out = out.with_(
            note=f"The criterion is {value:.1f}, below 5: the CMH test may be invalid. "
            'Use common_odds_ratio(..., method="exact").'
        )
    return out.with_(statistic=value, more={"enough": enough})


# ---- van Elteren ---------------------------------------------------------


def _labels(values: Any, size: int, name: str) -> list[Any]:
    out = values.to_list() if hasattr(values, "to_list") else list(values)
    if len(out) != size:
        raise InputError(f"{name} has {len(out)} entries for {size} values.")
    return [None if v is None or v != v else v for v in out]


def van_elteren(
    x: ArrayLike, y: ArrayLike, x_strata: ArrayLike, y_strata: ArrayLike
) -> Answer:
    """Compare two groups within strata with the van Elteren test.

    This is the Wilcoxon rank sum test within strata.

    ``van_elteren(high, placebo, high_site, placebo_site)``: the values of both
    groups, and the stratum of each value. The rank sums of the strata are
    weighted by 1 / (n + 1). SAS: ``TABLES s*g*y / CMH2 SCORES=MODRIDIT``, row
    mean scores. ``more["z"]`` is above 0 if the first group has higher values.
    van Elteren 1960, Bull Inst Int Stat 37:351. For three or more groups use
    ``cmh(kind="row means", scores="modridit")``.
    """
    values, places = [], []
    for v, g, name in ((x, x_strata, "x_strata"), (y, y_strata, "y_strata")):
        a = numbers(v, name[0], keep_missing=True)
        labels = _labels(g, len(a), name)
        keep = [i for i, w in enumerate(labels) if w is not None and a[i] == a[i]]
        values.append(a[keep])
        places.append([labels[i] for i in keep])
    order = {label: i for i, label in enumerate(dict.fromkeys(places[0] + places[1]))}
    in_x, in_y = (np.array([order[v] for v in p], dtype=np.int64) for p in places)
    top = var = 0.0
    used = lonely = 0
    for i in range(len(order)):
        a, b = values[0][in_x == i], values[1][in_y == i]
        if len(a) == 0 or len(b) == 0:
            lonely += 1
            continue
        used += 1
        n = len(a) + len(b)
        ranks = stats.rankdata(np.concatenate([a, b]))
        spread = float(((ranks - (n + 1) / 2) ** 2).sum())
        top += float(ranks[: len(a)].sum() - len(a) * (n + 1) / 2) / (n + 1)
        var += len(a) * len(b) / (n * (n - 1)) * spread / (n + 1) ** 2
    note = None
    if lonely:
        some = "1 stratum" if lonely == 1 else f"{lonely} strata"
        note = f"Excluded: {some} with only one group (weight 0)."
    out = Answer(
        "shift",
        statistic=nan,
        df=1,
        p_value=nan,
        method="van Elteren test",
        n=len(in_x) + len(in_y),
        note=note,
        more={"strata": used},
    )
    if var <= 0:
        return out.with_(note=note or "Not estimable: no stratum has both groups.")
    z = top / sqrt(var)
    return out.with_(
        statistic=z * z, p_value=_two_sided(z), more={"strata": used, "z": z}
    )


# ---- catalogue -----------------------------------------------------------

_T = "[[16, 5], [12, 7]], denominator=[[27, 25], [28, 26]]"

CATALOGUE: tuple[Entry, ...] = (
    Entry(
        "cmh",
        "Do the groups differ, when compared within strata?",
        f"ts.stat.cmh({_T})",
        '.add_comparison("p-value", strata=["center"])',
        "PROC FREQ; TABLES s*g*r / CMH;",
        "mantelhaen.test",
        ("Cochran-Mantel-Haenszel", "stratified", "row mean scores", "centre"),
    ),
    Entry(
        "common_odds_ratio",
        "What is the odds ratio over all strata?",
        f"ts.stat.common_odds_ratio({_T})",
        '.add_comparison("odds ratio (ci)", reference="Placebo", strata=["center"])',
        "PROC FREQ; TABLES s*g*r / CMH; EXACT COMOR;",
        "mantelhaen.test",
        ("Mantel-Haenszel", "Robins-Breslow-Greenland", "stratified"),
    ),
    Entry(
        "common_risk_ratio",
        "What is the risk ratio over all strata?",
        f"ts.stat.common_risk_ratio({_T})",
        '.add_comparison("risk ratio (ci)", reference="Placebo", strata=["center"])',
        "PROC FREQ; TABLES s*g*r / CMH;",
        "",
        ("relative risk", "Mantel-Haenszel", "Greenland-Robins", "stratified"),
    ),
    Entry(
        "common_risk_difference",
        "What is the difference between two percentages over all strata?",
        f"ts.stat.common_risk_difference({_T})",
        '.add_comparison("difference (ci)", reference="Placebo", strata=["center"])',
        "PROC FREQ; TABLES s*g*r / COMMONRISKDIFF(CL=MH);",
        "ratesci::scoreci(stratified = TRUE)",
        (
            "Sato",
            "stratified Miettinen-Nurminen",
            "stratified Newcombe",
            "minimum risk",
            "adjusted difference",
        ),
    ),
    Entry(
        "stratified_proportion",
        "What is the percentage over all strata?",
        "ts.stat.stratified_proportion([20, 35, 12], denominator=[50, 60, 20])",
        "",
        "",
        "cardx::proportion_ci_strat_wilson",
        ("stratified Wilson", "Yan-Su", "weighted percent"),
    ),
    Entry(
        "breslow_day",
        "Is the odds ratio equal in all strata?",
        f"ts.stat.breslow_day({_T})",
        "",
        "PROC FREQ; TABLES s*g*r / CMH(BDT);",
        "DescTools::BreslowDayTest",
        ("homogeneity", "Tarone", "interaction"),
    ),
    Entry(
        "zelen",
        "Is the odds ratio equal in all strata, when counts are small?",
        f"ts.stat.zelen({_T})",
        "",
        "PROC FREQ; EXACT EQOR;",
        "",
        ("homogeneity", "exact test", "interaction"),
    ),
    Entry(
        "gail_simon",
        "Is a treatment better in some strata and worse in others?",
        f"ts.stat.gail_simon({_T})",
        "",
        "PROC FREQ; TABLES s*g*r / GAILSIMON;",
        "",
        ("qualitative interaction", "crossover interaction", "subgroups"),
    ),
    Entry(
        "mantel_fleiss",
        "Are there enough subjects for the CMH test?",
        f"ts.stat.mantel_fleiss({_T})",
        "",
        "PROC FREQ; TABLES s*g*r / CMH(MANTELFLEISS);",
        "",
        ("sample size", "valid", "small counts"),
    ),
    Entry(
        "van_elteren",
        "Are the values in one group higher, when compared within strata?",
        "ts.stat.van_elteren(high, placebo, high_site, placebo_site)",
        '.add_comparison("p-value", tests="wilcoxon", strata=["center"])',
        "PROC FREQ; TABLES s*g*y / CMH2 SCORES=MODRIDIT;",
        "",
        ("stratified Wilcoxon", "ranks", "modified ridit"),
    ),
)
