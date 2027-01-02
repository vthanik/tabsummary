"""Do two readings agree, do two answers go together, how good is a test.

Formulas: SAS/STAT 15.4, "The FREQ Procedure", Statistical Computations, and the
papers named at each function. Intervals that are "estimate plus and minus z times
the standard error" are not cut at 1 for kappa and the measures of association,
as in PROC FREQ.
"""

from __future__ import annotations

from math import inf, nan, sqrt
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import stats

from .._errors import InputError, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._input import Floats, confidence_level, numbers
from ._show import Several
from .shares import (
    _square,
    _table,
    _two_sided,
    _z,
    chi_square,
    proportion,
    risk_ratio,
)

__all__ = [
    "association",
    "bland_altman",
    "compare_roc",
    "diagnostic",
    "icc",
    "kappa",
    "roc",
]


def _around(out: Answer, z: float) -> Answer:
    """Limits ``z`` standard errors around the estimate, or a note why not."""
    if out.estimate is None or not out.std_error:
        return out.with_(
            std_error=nan,
            conf_low=nan,
            conf_high=nan,
            note=out.note
            or "The standard error is 0, so the interval is not estimable.",
        )
    half = z * out.std_error
    return out.with_(conf_low=out.estimate - half, conf_high=out.estimate + half)


# ---- kappa ---------------------------------------------------------------

_WEIGHTS = ("linear", "quadratic")


def kappa(
    table: ArrayLike, weights: str | None = None, confidence: float = 0.95
) -> Answer:
    """Measure the agreement of two raters with Cohen's kappa.

    How well do they agree, beyond chance?

    ``kappa([[10, 4, 1], [5, 10, 12], [2, 4, 12]])``: one row for each category of
    the first rater, one column for each of the second, in the same order.

    ``weights`` says how much a near miss counts, for d steps between the raters and k
    categories:

    - ``None``: nothing. Cohen's kappa, for categories without an order. The default.
    - ``"linear"``: 1 - d / (k - 1), so 0.5 for one step of three categories
      (Cicchetti-Allison, the default of ``AGREE`` in SAS for weighted kappa).
    - ``"quadratic"``: 1 - (d / (k - 1))^2, so 0.75 for the same step (Fleiss-Cohen,
      ``AGREE(WT=FC)``).
    """
    if weights is not None:
        one_of(weights, _WEIGHTS, "weights")
    level = confidence_level(confidence)
    t = _square(table)
    n, k = float(t.sum()), len(t)
    out = Answer(
        "kappa" if weights is None else "weighted kappa",
        nan,
        nan,
        nan,
        nan,
        level,
        "normal",
        statistic=nan,
        p_value=nan,
        method="Z test of kappa = 0",
        n=int(n),
    )
    if n == 0:
        return out.with_(note="The table is empty.")
    p = t / n
    rows, columns = p.sum(1), p.sum(0)
    apart = np.abs(np.subtract.outer(np.arange(k), np.arange(k))) / max(k - 1, 1)
    w = np.eye(k) if weights is None else 1 - apart ** _WEIGHTS_POWER[weights]
    seen, chance = float((w * p).sum()), float(rows @ w @ columns)
    if chance > 1 - 1e-12:
        return out.with_(note="All ratings are in one category.")
    estimate = (seen - chance) / (1 - chance)
    near = np.add.outer(w @ columns, rows @ w)
    lost = 1 - estimate
    mean = estimate - chance * lost
    spread = max(float((p * (w - near * lost) ** 2).sum()) - mean**2, 0.0)
    null = float((np.outer(rows, columns) * (w - near) ** 2).sum()) - chance**2
    under = (1 - chance) * sqrt(n)
    # A standard error of 1e-9 is rounding, not a result.
    se, se0 = (v if v > 1e-9 else 0.0 for v in (sqrt(spread) / under, _up(null, under)))
    z = estimate / se0 if se0 else nan
    more = {"observed": seen, "expected": chance, "std_error_if_zero": se0}
    out = out.with_(estimate=estimate, std_error=se, more=more)
    if se0:
        out = out.with_(statistic=z, p_value=_two_sided(z))
    return _around(out, _z(level))


_WEIGHTS_POWER = {"linear": 1, "quadratic": 2}


def _up(variance: float, under: float) -> float:
    return sqrt(max(variance, 0.0)) / under


# ---- intraclass correlation ----------------------------------------------

_ICC = {
    1: "one-way random effects",
    2: "two-way random effects, absolute agreement",
    3: "two-way mixed effects, consistency",
}


def _matrix(values: Any) -> tuple[Floats, int]:
    """Rows without a missing value, and how many rows were left out."""
    if hasattr(values, "to_numpy"):
        values = values.to_numpy()
    try:
        out = np.array(
            [numbers(row, "ratings", keep_missing=True) for row in values],
            dtype=np.float64,
        )
    except (TypeError, ValueError):
        out = np.zeros(0)
    if out.ndim != 2 or out.shape[1] < 2:
        raise InputError(
            "ratings needs one row for each subject and one variable for each rater, "
            "two or more: [[9, 2, 5], [6, 1, 3], [8, 4, 6]]."
        )
    whole = ~np.isnan(out).any(1)
    return out[whole], int((~whole).sum())


def _left_out(missing: int, what: str) -> str | None:
    if not missing:
        return None
    return f"Excluded: {missing} {what}{'s' * (missing != 1)} with missing values."


def icc(
    ratings: ArrayLike, model: int = 2, average: bool = False, confidence: float = 0.95
) -> Answer:
    """Calculate the intraclass correlation of several ratings (ICC).

    How alike are the ratings of one subject?

    ``icc([[9, 2, 5, 8], [6, 1, 3, 2], [8, 4, 6, 8]])``: one row for each subject, one
    variable for each rater.

    ``model``, as in Shrout and Fleiss 1979, Psychol Bull 86:420:

    - ``1``: each subject was rated by other raters;
    - ``2``: the same raters rated everybody and stand for all raters. A rater who
      is always higher makes it smaller (absolute agreement);
    - ``3``: the same raters rated everybody and only they count. A rater who is
      always higher does not matter (consistency).

    ``average=True`` is for the mean over the raters, not for one rating. The F test
    is that of no difference between subjects. Limits of model 2: Satterthwaite.
    """
    if model not in _ICC or isinstance(model, bool):
        raise InputError(f"model= is 1, 2 or 3, not {model!r}.")
    level = confidence_level(confidence)
    x, missing = _matrix(ratings)
    n, k = x.shape
    note = _left_out(missing, "subject")
    out = Answer(
        "intraclass correlation",
        nan,
        None,
        nan,
        nan,
        level,
        "F",
        statistic=nan,
        p_value=nan,
        method=f"F test, ICC({model},{k if average else 1}), {_ICC[model]}",
        n=n,
        note=note,
        more={"raters": k},
    )
    if n < 2:
        return out.with_(note=note or "Two or more subjects are required.")
    grand = x.mean()
    by_row, by_column = x.mean(1) - grand, x.mean(0) - grand
    between = k * float((by_row**2).sum()) / (n - 1)
    raters = n * float((by_column**2).sum()) / (k - 1)
    rest = x - grand - by_row[:, None]
    if model == 1:
        df: float = n * (k - 1)
    else:
        rest, df = rest - by_column, (n - 1) * (k - 1)
    error = float((rest**2).sum()) / df
    tiny = 1e-24 * max(float((x**2).mean()), 1e-300)
    error, raters = (0.0 if v < tiny else v for v in (error, raters))
    if between < tiny:
        return out.with_(note=note or "All subjects have the same mean.")
    more = {**out.more, "subjects_ms": between, "raters_ms": raters, "error_ms": error}
    out = out.with_(more=more)

    def whole(one: float) -> float:
        return k * one / (1 + (k - 1) * one) if average else one

    lift = k * (raters - error) / n if model == 2 else 0.0
    one = (between - error) / (between + (k - 1) * error + lift)
    out = out.with_(estimate=whole(one), df=n - 1, df2=df)
    if error == 0:
        return out.with_(
            note=note or "The residual variance is 0, so the interval is not estimable."
        )
    f, a = between / error, (1 - level) / 2
    out = out.with_(statistic=f, p_value=float(stats.f.sf(f, n - 1, df)))
    if model == 2:
        u = k * one / (n * (1 - one))
        v = 1 + u * (n - 1)
        near = (u * raters + v * error) ** 2 / (
            (u * raters) ** 2 / (k - 1) + (v * error) ** 2 / df
        )
        down = float(stats.f.isf(a, n - 1, near))
        up = float(stats.f.isf(a, near, n - 1))
        side = k * raters + (k * n - k - n) * error
        low = n * (between - down * error) / (down * side + n * between)
        high = n * (up * between - error) / (side + n * up * between)
    else:
        lows = f / float(stats.f.isf(a, n - 1, df))
        highs = f * float(stats.f.isf(a, df, n - 1))
        low = (lows - 1) / (lows + k - 1)
        high = (highs - 1) / (highs + k - 1)
    return out.with_(conf_low=whole(low), conf_high=whole(high))


# ---- two methods of measurement ------------------------------------------


def _pairs(*columns: tuple[Any, str]) -> tuple[list[Floats], int]:
    """Columns of one length without the rows that miss a value."""
    read = [numbers(v, name, keep_missing=True) for v, name in columns]
    if len({len(v) for v in read}) != 1:
        sizes = ", ".join(
            f"{n} {len(v)}" for v, (_, n) in zip(read, columns, strict=True)
        )
        raise InputError(
            f"The variables belong together, but differ in length: {sizes}."
        )
    ok = ~np.isnan(np.array(read)).any(0)
    return [v[ok] for v in read], int((~ok).sum())


def bland_altman(
    x: ArrayLike, y: ArrayLike, confidence: float = 0.95, coverage: float = 0.95
) -> Answer:
    """Compare two methods of measurement on the same subjects (Bland-Altman).

    ``bland_altman(new, old)``. The estimate is the mean difference, first minus
    second, with its t interval and the paired t test. ``more["lower"]`` and
    ``more["upper"]`` are the limits of agreement, between which ``coverage`` of the
    differences lie: each one is (limit, low, high). ``more["sd"]`` is the SD of
    the differences.

    The limits are mean plus and minus 1.96 SD. Their standard error is
    SD sqrt(1/n + 1.96^2 / (2 (n - 1))), with a t quantile: Bland and Altman 1999,
    Stat Methods Med Res 8:135. The method assumes that the differences follow a
    normal distribution and do not grow with the size of the value.
    """
    level = confidence_level(confidence)
    if isinstance(coverage, bool) or not 0 < coverage < 1:
        raise InputError(f"coverage= is a proportion such as 0.95, not {coverage!r}.")
    (a, b), missing = _pairs((x, "x"), (y, "y"))
    d, n = a - b, len(a)
    note = _left_out(missing, "pair")
    empty = (nan, nan, nan)
    out = Answer(
        "mean difference",
        nan,
        nan,
        nan,
        nan,
        level,
        "t",
        statistic=nan,
        df=max(n - 1, 0),
        p_value=nan,
        method="Paired t test",
        n=n,
        note=note,
        more={"sd": nan, "lower": empty, "upper": empty},
    )
    if n == 0:
        return out.with_(note=note or "There are no pairs.")
    bias = float(d.mean())
    if n == 1:
        return out.with_(estimate=bias, note=note or "Two or more pairs are required.")
    sd, far = float(d.std(ddof=1)), _z(coverage)
    t = float(stats.t.isf((1 - level) / 2, n - 1))
    ends = {}
    for name, end in (("lower", bias - far * sd), ("upper", bias + far * sd)):
        half = t * sd * sqrt(1 / n + far**2 / (2 * (n - 1)))
        ends[name] = (end, end - half, end + half)
    out = out.with_(estimate=bias, more={"sd": sd, **ends})
    if sd <= 1e-13 * float(np.abs(np.concatenate([a, b])).max()):
        return out.with_(std_error=0.0, note=note or "All differences are equal.")
    se = sd / sqrt(n)
    return _around(
        out.with_(
            std_error=se,
            statistic=bias / se,
            p_value=float(2 * stats.t.sf(abs(bias) / se, n - 1)),
        ),
        t,
    )


# ---- measures of association ---------------------------------------------


_RANK = (
    "gamma",
    "tau-b",
    "tau-c",
    "Somers' D (column | row)",
    "Somers' D (row | column)",
)
_CHI_BASED = ("phi", "contingency coefficient", "Cramer's V")


def association(table: ArrayLike, confidence: float = 0.95) -> list[Answer]:
    """Measure how strongly the rows and columns of a table are related.

    Gives all measures of PROC FREQ.

    ``association([[26, 26, 23, 18, 9], [6, 7, 9, 14, 23]])`` gives eight answers.
    For ordered rows and columns: gamma, tau-b (Kendall), tau-c (Stuart), Somers'
    D of the columns given the rows, and of the rows given the columns. Above 0,
    a later row goes with a later column. For any categories, from the chi-square:
    phi, contingency coefficient, Cramer's V.

    Standard errors, intervals and tests as SAS ``TABLES r*c / MEASURES CL`` and
    ``TEST MEASURES``: the test uses the standard error for no association
    (``more["std_error_if_zero"]``), so all five have the same p-value. The last three
    have that of the chi-square test. Brown and Benedetti 1977, J Am Stat Assoc 72:309.
    """
    level = confidence_level(confidence)
    t = _table(table)
    t = t[t.sum(1) > 0][:, t.sum(0) > 0]
    n = float(t.sum())
    if min(t.shape) < 2:
        why = "Not estimable: only one row or one column has counts."
        first = Answer(
            "", nan, nan, nan, nan, level, "normal", nan, p_value=nan, note=why
        )
        last = Answer("", nan, statistic=nan, p_value=nan, note=why, n=int(n))
        some = [first.with_(measure=m, n=int(n)) for m in _RANK]
        return Several([*some, *(last.with_(measure=m) for m in _CHI_BASED)])
    rows, columns = t.sum(1), t.sum(0)
    # A: later or earlier in both. D: later in one, earlier in the other.
    full = np.pad(t.cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    before = full[:-1, :-1]
    after = n - full[1:, -1:] - full[-1:, 1:] + full[1:, 1:]
    same = before + after
    other = full[:-1, -1:] - full[:-1, 1:] + full[-1:, :-1] - full[1:, :-1]
    p, q = float((t * same).sum()), float((t * other).sum())
    d = same - other
    wr, wc = (n**2 - float((v**2).sum()) for v in (rows, columns))
    null = float((t * d**2).sum()) - (p - q) ** 2 / n
    m, w = min(t.shape), sqrt(wr * wc)
    tau = (p - q) / w

    def by(one: float, margin: Floats) -> float:
        part = one * d - (p - q) * (n - margin)
        return 2 / one**2 * sqrt(float((t * part**2).sum()))

    v = rows[:, None] * wc + columns * wr
    of_tau = (
        float((t * (2 * w * d + tau * v) ** 2).sum()) - n**3 * tau**2 * (wr + wc) ** 2
    )
    parts = float((t * (q * same - p * other) ** 2).sum())
    root = sqrt(max(null, 0.0))
    c = 2 * m / ((m - 1) * n**2)
    rank = [
        ((p - q) / (p + q), 4 * sqrt(parts) / (p + q) ** 2, 2 * root / (p + q)),
        (tau, sqrt(max(of_tau, 0.0)) / w**2, 2 * root / w),
        ((p - q) * c / 2, c * root, c * root),
        ((p - q) / wr, by(wr, rows[:, None]), 2 * root / wr),
        ((p - q) / wc, by(wc, columns), 2 * root / wc),
    ]
    out: list[Answer] = []
    for name, (estimate, se, se0) in zip(_RANK, rank, strict=True):
        z = estimate / se0 if se0 > 1e-9 else nan
        one = Answer(
            name,
            estimate,
            se if se > 1e-9 else 0.0,
            nan,
            nan,
            level,
            "normal",
            z,
            p_value=nan if z != z else _two_sided(z),
            method="Z test of no association",
            n=int(n),
            more={"std_error_if_zero": se0},
        )
        out.append(_around(one, _z(level)))
    test = chi_square(t)
    share = float(test.statistic or 0) / n
    sign = 1.0
    if t.shape == (2, 2):
        sign = -1.0 if t[0, 0] * t[1, 1] < t[0, 1] * t[1, 0] else 1.0
    phi, cramer = sign * sqrt(share), sign * sqrt(share / (m - 1))
    values = phi, sqrt(share / (1 + share)), cramer
    for name, value in zip(_CHI_BASED, values, strict=True):
        out.append(test.with_(measure=name, estimate=value))
    return Several(out)


# ---- a test that says yes or no ------------------------------------------


def diagnostic(
    tp: int,
    fp: int,
    fn: int,
    tn: int,
    method: str = "wilson",
    confidence: float = 0.95,
) -> list[Answer]:
    """Calculate sensitivity, specificity and other measures of a diagnostic test.

    ``diagnostic(tp=231, fp=32, fn=27, tn=54)``: sick with a positive test, healthy
    with a positive test, sick with a negative test, healthy with a negative test.
    Seven answers: sensitivity, specificity, positive predictive value, negative
    predictive value, accuracy, positive likelihood ratio, negative likelihood
    ratio.

    ``method`` is that of ``proportion()`` for the first five (SAS: ``BINOMIAL``
    inside each group). The likelihood ratios have the log interval of Simel and
    others 1991, J Clin Epidemiol 44:763. The predictive values belong to the
    proportion of sick subjects in your data: not for a study that chose how many
    sick and healthy subjects to take.
    """
    level = confidence_level(confidence)
    a, b, c, d = (int(v) for v in _table([[tp, fp], [fn, tn]]).ravel())
    out = [
        proportion(x, n, method, level).with_(measure=name)
        for name, x, n in (
            ("sensitivity", a, a + c),
            ("specificity", d, b + d),
            ("positive predictive value", a, a + b),
            ("negative predictive value", d, c + d),
            ("accuracy", a + d, a + b + c + d),
        )
    ]
    for name, x, y in (
        ("positive likelihood ratio", a, b),
        ("negative likelihood ratio", c, d),
    ):
        r = risk_ratio([x, y], [a + c, b + d], confidence=level)
        note = r.note
        if note and "log method" in note:
            note = (
                "The log interval requires both counts to be above 0. Use "
                f"risk_ratio([{x}, {y}], [{a + c}, {b + d}], "
                '"miettinen-nurminen").'
            )
        out.append(
            r.with_(measure=name, statistic=None, p_value=None, method=None, note=note)
        )
    return Several(out)


# ---- a score -------------------------------------------------------------


def _truth(values: Floats) -> Any:
    if not np.isin(values, (0, 1)).all():
        raise InputError(
            "truth needs 1 (or True) for a subject with the event and 0 for one "
            "without: roc([1, 1, 0], [0.9, 0.6, 0.2])."
        )
    return values == 1


def _delong(yes: Any, *scores: Floats) -> tuple[Floats, Floats]:
    """Areas, and their covariance matrix by DeLong and others 1988."""
    m, n = int(yes.sum()), int((~yes).sum())
    areas, with_event, without = [], [], []
    for s in scores:
        ranks = stats.rankdata(s)
        # The share of the other group that each subject beats, ties count half.
        beats = (ranks[yes] - stats.rankdata(s[yes])) / n
        lost = 1 - (ranks[~yes] - stats.rankdata(s[~yes])) / m
        areas.append(beats.mean())
        with_event.append(beats)
        without.append(lost)
    if m < 2 or n < 2:
        return np.array(areas), np.full((len(scores),) * 2, nan)
    cov = np.atleast_2d(np.cov(with_event)) / m + np.atleast_2d(np.cov(without)) / n
    return np.array(areas), cov


def _no_groups(yes: Any) -> str | None:
    if yes.all() or not yes.any():
        return "Not estimable: subjects with and without the event are required."
    return None


def roc(truth: ArrayLike, score: ArrayLike, confidence: float = 0.95) -> Answer:
    """Calculate the ROC curve of a score and the area under it.

    How well does the score tell subjects with an event from those without?

    ``roc(truth, score)``: ``truth`` is 1 or 0, a higher ``score`` speaks for the
    event. If a low score speaks for it, give ``-score``.

    The estimate is the area under the curve (the c statistic, ties count half), with
    the standard error and interval of DeLong, DeLong and Clarke-Pearson 1988,
    Biometrics 44:837, cut at 0 and 1. The test is that of an area of 0.5.
    SAS: ``PROC LOGISTIC; ROC;`` and ``ROCCONTRAST``.

    ``more`` holds the curve: ``cuts``, ``sensitivity`` and ``specificity``, where the
    test is positive for a score of at least the cut. ``more["best"]`` is the cut
    with the largest sensitivity + specificity - 1 (Youden 1950), as (cut,
    sensitivity, specificity, index); the highest one when several are equal.
    """
    level = confidence_level(confidence)
    (t, s), missing = _pairs((truth, "truth"), (score, "score"))
    yes = _truth(t)
    note = _left_out(missing, "subject")
    out = Answer(
        "area under the ROC curve",
        nan,
        nan,
        nan,
        nan,
        level,
        "DeLong",
        statistic=nan,
        p_value=nan,
        method="DeLong test of an area of 0.5",
        n=len(s),
        note=note,
    )
    if why := _no_groups(yes):
        return out.with_(note=why)
    cuts, place = np.unique(-s, return_inverse=True)
    tp = np.bincount(place, yes).cumsum()
    fp = np.bincount(place, ~yes).cumsum()
    m, n = tp[-1], fp[-1]
    best = int(np.argmax(tp * n - fp * m))
    sens, spec = tp / m, 1 - fp / n
    more = {
        "cuts": np.concatenate([[inf], -cuts]),
        "sensitivity": np.concatenate([[0.0], sens]),
        "specificity": np.concatenate([[1.0], spec]),
        "best": tuple(
            float(v)
            for v in (-cuts[best], sens[best], spec[best], sens[best] + spec[best] - 1)
        ),
        "with_event": int(m),
        "without": int(n),
    }
    areas, cov = _delong(yes, s)
    area, se = float(areas[0]), sqrt(cov[0, 0])
    if area < 0.5:
        note = note or "The area is below 0.5: lower scores indicate the event."
    out = out.with_(estimate=area, more=more, note=note)
    if se != se:
        return out.with_(
            note=note or "Two subjects with and two without the event are required."
        )
    out = _around(out.with_(std_error=se), _z(level))
    if not se:
        return out
    z = (area - 0.5) / se
    return out.with_(
        conf_low=max(area - _z(level) * se, 0.0),
        conf_high=min(area + _z(level) * se, 1.0),
        statistic=z,
        p_value=_two_sided(z),
    )


def compare_roc(
    truth: ArrayLike, score_1: ArrayLike, score_2: ArrayLike, confidence: float = 0.95
) -> Answer:
    """Compare two scores on the same subjects by the area under the ROC curve.

    ``compare_roc(truth, new_marker, old_marker)``: the difference of the two areas
    under the curve, first minus second, with the test and the interval of DeLong,
    DeLong and Clarke-Pearson 1988, Biometrics 44:837. ``more["areas"]`` holds both.
    SAS: ``PROC LOGISTIC; ROCCONTRAST``, whose chi-square is the square of the
    statistic here.
    """
    level = confidence_level(confidence)
    (t, a, b), missing = _pairs(
        (truth, "truth"), (score_1, "score_1"), (score_2, "score_2")
    )
    yes = _truth(t)
    note = _left_out(missing, "subject")
    out = Answer(
        "difference of the areas under the ROC curves",
        nan,
        nan,
        nan,
        nan,
        level,
        "DeLong",
        statistic=nan,
        p_value=nan,
        method="DeLong test",
        n=len(t),
        note=note,
    )
    if why := _no_groups(yes):
        return out.with_(note=why)
    areas, cov = _delong(yes, a, b)
    var = float(cov[0, 0] + cov[1, 1] - 2 * cov[0, 1])
    d = float(areas[0] - areas[1])
    more = {"areas": (float(areas[0]), float(areas[1]))}
    out = out.with_(estimate=d, more=more)
    if var != var:
        return out.with_(
            note=note or "Two subjects with and two without the event are required."
        )
    se = sqrt(max(var, 0.0))
    out = _around(out.with_(std_error=se if se > 1e-9 else 0.0), _z(level))
    if se <= 1e-9:
        return out
    return out.with_(statistic=d / se, p_value=_two_sided(d / se))


# ---- catalogue -----------------------------------------------------------

CATALOGUE: tuple[Entry, ...] = (
    Entry(
        "kappa",
        "How well do two raters agree, beyond chance?",
        "ts.stat.kappa([[10, 4, 1], [5, 10, 12], [2, 4, 12]])",
        "",
        "PROC FREQ; TABLES a*b / AGREE; TEST KAPPA WTKAPPA;",
        "vcd::Kappa",
        ("Cohen", "weighted kappa", "inter-rater", "agreement", "central reader"),
    ),
    Entry(
        "icc",
        "How reliable are several ratings of the same subject?",
        "ts.stat.icc([[9, 2, 5], [6, 1, 3], [8, 4, 6]])",
        "",
        "PROC MIXED (variance components)",
        "irr::icc",
        ("intraclass correlation", "reliability", "Shrout-Fleiss", "raters"),
    ),
    Entry(
        "bland_altman",
        "How well do two methods of measurement agree?",
        "ts.stat.bland_altman(new, old)",
        "",
        "",
        "blandr::blandr.statistics",
        ("limits of agreement", "bias", "method comparison"),
    ),
    Entry(
        "association",
        "How strongly are two ordinal variables associated?",
        "ts.stat.association([[26, 26, 23, 18, 9], [6, 7, 9, 14, 23]])",
        "",
        "PROC FREQ; TABLES r*c / CHISQ MEASURES CL; TEST MEASURES;",
        "DescTools::KendallTauB, DescTools::SomersDelta",
        (
            "gamma",
            "Kendall",
            "tau-b",
            "tau-c",
            "Stuart",
            "Somers D",
            "Cramer V",
            "phi",
            "contingency coefficient",
        ),
    ),
    Entry(
        "diagnostic",
        "How accurate is a diagnostic test with a positive or negative result?",
        "ts.stat.diagnostic(tp=231, fp=32, fn=27, tn=54)",
        "",
        "PROC FREQ; TABLES test / BINOMIAL; BY truth;",
        "epiR::epi.tests",
        (
            "sensitivity",
            "specificity",
            "predictive value",
            "PPV",
            "NPV",
            "likelihood ratio",
            "accuracy",
        ),
    ),
    Entry(
        "roc",
        "How well does a score discriminate between subjects with and without the "
        "event?",
        "ts.stat.roc(truth, score)",
        "",
        "PROC LOGISTIC; ROC;",
        "pROC::roc, pROC::ci.auc",
        ("AUC", "area under the curve", "c statistic", "Youden", "cut-off", "DeLong"),
    ),
    Entry(
        "compare_roc",
        "Does one score discriminate better than another?",
        "ts.stat.compare_roc(truth, new, old)",
        "",
        "PROC LOGISTIC; ROCCONTRAST;",
        "pROC::roc.test",
        ("AUC", "DeLong", "two markers"),
    ),
)
