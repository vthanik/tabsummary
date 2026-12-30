"""Surveys: weighted numbers, with errors that know how the sample was drawn.

Say once how the sample was drawn, then ask::

    design = ts.stat.survey_design(df["wt"], strata=df["stratum"], clusters=df["psu"])
    ts.stat.survey_mean(df["age"], design)
    ts.stat.survey_mean(df["age"], design, where=df["sex"] == "F")

``where=`` is a subgroup. Its other rows stay in the calculation of the error, as with
the ``DOMAIN`` statement of SAS and ``subset()`` of a design in R. Never cut the data
before you make the design: the errors would be wrong.

Errors come from Taylor linearization with the first stage of the sample (strata and
clusters). Formulas: SAS/STAT 15.1, "The SURVEYMEANS Procedure" and "The SURVEYFREQ
Procedure", Details, and the papers named at each function.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property
from math import exp, log, nan, sqrt
from typing import Any

import numpy as np
from numpy.typing import ArrayLike, NDArray
from scipy import stats

from .._errors import InputError, one_of
from ._answer import Answer
from ._catalogue import Entry
from ._input import Floats, confidence_level, numbers
from ._show import Shown
from .shares import _clopper_pearson, _wilson
from .survival import labels, two_groups

__all__ = [
    "SurveyDesign",
    "survey_anova",
    "survey_chi_square",
    "survey_design",
    "survey_mean",
    "survey_proportion",
    "survey_quantile",
    "survey_rank_test",
    "survey_risk_difference",
    "survey_sd",
    "survey_t_test",
    "survey_total",
]

Mask = NDArray[np.bool_]
Ints = NDArray[np.int64]


# ---- the design


@dataclass(frozen=True, eq=False, repr=False)
class SurveyDesign(Shown):
    """How the sample was drawn. Make one with `survey_design`."""

    weights: Floats
    """0 for a row that is left out."""
    stratum: Ints
    cluster: Ints | None
    """``None``: every row is a cluster of its own."""
    total: Floats | None
    """For each row, how many clusters its stratum has in the population."""
    names: tuple[Any, ...]
    """The names of the strata."""
    missing: str
    one_cluster: str
    df: float | None

    def __len__(self) -> int:
        """Return the number of rows."""
        return len(self.weights)

    @cached_property
    def _all(self) -> _Rows:
        return _Rows(self, self.weights > 0)

    def _rows(self, known: Mask) -> _Rows:
        """The rows that count.

        Without a value a row is left out, or it stays as a row outside of the subgroup.
        """
        whole = self._all
        if self.missing == "stay" or known[whole.at].all():
            return whole
        return _Rows(self, (self.weights > 0) & known)


class _Rows:
    """The rows of one calculation, with their strata and clusters counted."""

    def __init__(self, design: SurveyDesign, use: Mask) -> None:
        self.design = design
        self.at = np.flatnonzero(use)
        self.w = design.weights[self.at]
        found, self.stratum = np.unique(design.stratum[self.at], return_inverse=True)
        if design.cluster is None:
            self.cluster = np.arange(len(self.at))
            self.of = self.stratum
        else:
            size = int(design.cluster.max(initial=0)) + 1
            key = self.stratum * size + design.cluster[self.at]
            both, self.cluster = np.unique(key, return_inverse=True)
            self.of = both // size
        self.many = np.bincount(self.of, minlength=len(found)).astype(float)
        self.part = np.zeros(len(found))
        """Which part of the clusters of a stratum was drawn."""
        self.overall = 0.0
        if design.total is not None and len(self.at):
            whole = np.zeros(len(found))
            whole[self.stratum] = design.total[self.at]
            self.part = self.many / whole
            self.overall = float(self.many.sum() / whole.sum())
        self.no_error = len(found) == 0 or bool((self.many < 2).all())
        single = (self.many == 1) & (self.part < 1)
        if single.any() and len(design.names) > 1 and design.one_cluster == "stop":
            name = design.names[int(found[np.flatnonzero(single)[0]])]
            raise InputError(
                f"Stratum {name!r} has only one cluster, so its part of the error "
                "cannot be calculated. Join it with a similar stratum, or write "
                'one_cluster="zero" in survey_design() to count its part as 0, as '
                "SAS does."
            )

    def covariance(self, z: Floats) -> Floats:
        """Of the sums of the columns of ``z``. There is one row for each row."""
        z = z if z.ndim == 2 else z[:, None]
        many = self.many
        if self.no_error:
            return np.full((z.shape[1], z.shape[1]), nan)
        sums = np.column_stack(
            [np.bincount(self.cluster, column, len(self.of)) for column in z.T]
        )
        middle = np.column_stack(
            [np.bincount(self.of, column, len(many)) / many for column in sums.T]
        )
        with np.errstate(divide="ignore", invalid="ignore"):
            factor = np.where(many > 1, many / (many - 1) * (1 - self.part), 0.0)
        away = (sums - middle[self.of]) * np.sqrt(factor[self.of])[:, None]
        out: Floats = away.T @ away
        return out

    def error(self, z: Floats) -> float:
        return sqrt(float(self.covariance(z)[0, 0]))

    def df(self, inside: Mask) -> float:
        """Clusters minus strata, in the strata where the subgroup has rows."""
        if self.design.df is not None:
            return self.design.df
        here = np.zeros(len(self.many), bool)
        here[self.stratum[inside]] = True
        return float((self.many[here] - 1).sum())


def survey_design(
    weights: ArrayLike,
    strata: ArrayLike | None = None,
    clusters: ArrayLike | None = None,
    total: ArrayLike | None = None,
    missing: str = "left out",
    one_cluster: str = "stop",
    df: float | None = None,
) -> SurveyDesign:
    """Define how the sample of a survey was drawn.

    The result is needed by all functions that start with ``survey_``.

    Args:
        weights: How many people each row stands for. Rows with a weight of 0, or
            without one, are left out, as in SAS.
        strata: The groups from which the sample was drawn separately.
        clusters: What was drawn first, such as schools or counties (PSU). A number
            that is used again in another stratum is another cluster.
        total: Only if a large part of the population was drawn: how many clusters it
            has in each stratum (without clusters: how many people). One number, or a
            column that says it for the stratum of the row. The standard error gets
            smaller. SAS: ``TOTAL=``.
        missing: ``"left out"``: rows without a value do not count at all, the default
            of SAS. ``"stay"``: they stay for the standard error, as in R and with
            ``NOMCAR``.
        one_cluster: What to do if a stratum has a single cluster: ``"stop"`` gives an
            error as soon as you calculate a statistic. ``"zero"``: the stratum adds
            nothing to the standard error (SAS; R: ``"certainty"``).
        df: Your own degrees of freedom. If you write nothing: clusters minus strata.
            For the p-value of ``svyttest`` in R, write one less.
    """
    w = numbers(weights, "weights", keep_missing=True)
    if (w < 0).any() or np.isinf(w).any():
        raise InputError("weights must be 0 or more.")
    w = np.nan_to_num(w, nan=0.0)
    use = w > 0
    one_of(missing, ("left out", "stay"), "missing")
    one_of(one_cluster, ("stop", "zero"), "one_cluster")
    if df is not None and (isinstance(df, bool) or not df > 0):
        raise InputError(f"df= is a number above 0, not {df!r}.")
    stratum, names = np.zeros(len(w), np.int64), [None]
    if strata is not None:
        stratum, names = _column(strata, "strata", use)
    cluster = None if clusters is None else _column(clusters, "clusters", use)[0]
    whole = None
    if total is not None:
        whole = numbers(
            [total] * len(w) if np.isscalar(total) else total, "total", True
        )
        _same_length(len(w), total=whole)
        for i in range(len(names)):
            here = whole[use & (stratum == i)]
            if len(here) and not (here == here[0]).all():
                raise InputError(
                    "total= must hold one number for each stratum, the same in all "
                    f"of its rows. Stratum {names[i]!r} has several, or a row without."
                )
    out = SurveyDesign(
        w, stratum, cluster, whole, tuple(names), missing, one_cluster,
        None if df is None else float(df),
    )  # fmt: skip
    if whole is not None and (out._all.part > 1).any():
        i = int(np.argmax(out._all.part))
        raise InputError(
            "total= is how many clusters the population has, so it cannot be less "
            f"than the {out._all.many[i]:.0f} clusters of the sample."
        )
    return out


def _column(values: Any, name: str, use: Mask) -> tuple[Ints, list[Any]]:
    codes, names = labels(values)
    _same_length(len(use), **{name: codes})
    if gone := int((codes[use] < 0).sum()):
        raise InputError(f"{name}= has no value in {gone} rows with a weight.")
    return codes, names


def _same_length(rows: int, /, **columns: Any) -> None:
    for name, column in columns.items():
        if len(column) != rows:
            raise InputError(
                f"{name} has {len(column)} rows and the weights have {rows}. "
                "All columns must come from the same table."
            )


def _read(
    x: Any, design: SurveyDesign, where: Any, also: Mask | None = None
) -> tuple[_Rows, Floats, Mask]:
    """The rows that count, their values, and which of them are in the subgroup."""
    if not isinstance(design, SurveyDesign):
        raise InputError(
            "Say first how the sample was drawn: "
            "design = ts.stat.survey_design(weights, strata=..., clusters=...)."
        )
    values = numbers(x, "x", keep_missing=True)
    _same_length(len(design), x=values)
    known = ~np.isnan(values)
    inside = known if also is None else known & also
    if where is not None:
        chosen = numbers(where, "where", keep_missing=True)
        _same_length(len(design), where=chosen)
        inside = inside & (np.nan_to_num(chosen) != 0)
    rows = design._rows(known)
    return rows, np.nan_to_num(values[rows.at]), inside[rows.at]


def _t(confidence: float, df: float) -> float:
    return float(stats.t.ppf((1 + confidence) / 2, df)) if df > 0 else nan


def _interval(
    measure: str, value: float, se: float, df: float, level: float, n: int, **more: Any
) -> Answer:
    t = _t(level, df)
    return Answer(
        measure, value, se, value - t * se, value + t * se, level, "t interval",
        df=df, n=n, more=more,
    )  # fmt: skip


def _ratio(w: Floats, x: Floats, inside: Mask) -> tuple[float, Floats]:
    """The weighted mean of a subgroup, and what each row does to it."""
    v = np.where(inside, w, 0.0)
    size = float(v.sum())
    if not size:
        return nan, np.full(len(w), nan)
    mean = float(v @ x) / size
    return mean, v * (x - mean) / size


# ---- numbers


def survey_mean(
    x: ArrayLike,
    design: SurveyDesign,
    where: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Answer:
    """Estimate a weighted mean with its confidence interval.

    SAS: ``PROC SURVEYMEANS``, ``MEAN STDERR CLM``. R: ``svymean``; its ``confint``
    needs ``df=degf(design)`` for the same interval.
    """
    level = confidence_level(confidence)
    rows, values, inside = _read(x, design, where)
    mean, z = _ratio(rows.w, values, inside)
    return _interval(
        "mean", mean, rows.error(z), rows.df(inside), level, int(inside.sum()),
        weighted_n=float(rows.w[inside].sum()),
    )  # fmt: skip


def survey_total(
    x: ArrayLike,
    design: SurveyDesign,
    where: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Answer:
    """Estimate the sum of a column in the whole population.

    With yes or no in ``x``, it is the number of people.

    SAS: ``PROC SURVEYMEANS``, ``SUM STD CLSUM``, and the weighted frequency of ``PROC
    SURVEYFREQ``. R: ``svytotal``.
    """
    level = confidence_level(confidence)
    rows, values, inside = _read(x, design, where)
    z = np.where(inside, rows.w * values, 0.0)
    return _interval(
        "total", float(z.sum()), rows.error(z), rows.df(inside), level,
        int(inside.sum()),
    )  # fmt: skip


def survey_sd(
    x: ArrayLike, design: SurveyDesign, where: ArrayLike | None = None
) -> float:
    """Calculate the weighted standard deviation.

    The weighted mean of the squared distances, times ``n / (n - 1)`` with the
    unweighted n. R: ``sqrt(svyvar(x, design))``. SAS has no such word in ``PROC
    SURVEYMEANS``; its ``STD`` is the error of the sum.
    """
    rows, values, inside = _read(x, design, where)
    n = int(inside.sum())
    if n < 2:
        return nan
    v = np.where(inside, rows.w, 0.0)
    mean = float(v @ values / v.sum())
    return sqrt(float(v @ (values - mean) ** 2 / v.sum()) * n / (n - 1))


_QUANTILE = {
    "interpolated": "Woodruff interval, symmetric",
    "step": "Woodruff interval",
}


def survey_quantile(
    x: ArrayLike,
    design: SurveyDesign,
    share: float = 0.5,
    where: ArrayLike | None = None,
    method: str = "interpolated",
    confidence: float = 0.95,
) -> Answer:
    """Estimate a weighted median or another weighted quantile.

    ``share=0.25`` is the first quartile.

    SAS and R differ here:

    - ``"interpolated"`` is SAS (``PROC SURVEYMEANS``, ``QUANTILE=``): a straight line
      between two values, and a symmetric interval. The default.
    - ``"step"`` is R (``svyquantile``): the smallest value that reaches the share, and
      an interval between two values. The result is always a value of the data.

    Both find the error with Woodruff (1952), J Am Stat Assoc 47:635.
    """
    one_of(method, _QUANTILE, "method")
    level = confidence_level(confidence)
    if isinstance(share, bool) or not 0 < share < 1:
        raise InputError(
            f"share= is between 0 and 1, 0.5 is the median, not {share!r}."
        )
    rows, values, inside = _read(x, design, where)
    n, df = int(inside.sum()), rows.df(inside)
    out = Answer(
        "median" if share == 0.5 else f"quantile {share:g}", nan, nan, nan, nan, level,
        _QUANTILE[method], df=df, n=n,
    )  # fmt: skip
    if not n:
        return out
    points, at = np.unique(values[inside], return_inverse=True)
    reached = np.cumsum(np.bincount(at, rows.w[inside]))
    reached = reached / reached[-1]
    find = _between if method == "interpolated" else _step
    value = find(points, reached, share)
    below, z = _ratio(rows.w, (values <= value).astype(float), inside)
    t = _t(level, df)
    width = t * rows.error(z)
    low, high = below - width, below + width
    if not (low >= 0 and high <= 1):  # also when there is no error
        return out.with_(
            estimate=value, note="Too few values for a confidence interval."
        )
    ends = find(points, reached, low), find(points, reached, high)
    se = (ends[1] - ends[0]) / (2 * t)
    if method == "interpolated":
        ends = value - t * se, value + t * se
    return out.with_(estimate=value, std_error=se, conf_low=ends[0], conf_high=ends[1])


def _between(points: Floats, reached: Floats, p: float) -> float:
    return float(np.interp(p, reached, points))


def _step(points: Floats, reached: Floats, p: float) -> float:
    # A share that was reached but for the last digit counts as reached.
    i = int(np.searchsorted(reached, p - 1e-12))
    return float(points[min(i, len(points) - 1)])


# ---- percents


def _events(event: Any) -> Floats:
    x = numbers(event, "event", keep_missing=True)
    if not np.isin(x[~np.isnan(x)], (0, 1)).all():
        raise InputError(
            "event must hold yes or no, True or 1 for yes. Write for example "
            'df["smoker"] == "Yes".'
        )
    return x


_SHARE = {
    "wald": "Wald",
    "logit": "Logit",
    "wilson": "Wilson, with the effective sample size",
    "exact": "Clopper-Pearson, with the effective sample size",
}


def survey_proportion(
    event: ArrayLike,
    design: SurveyDesign,
    where: ArrayLike | None = None,
    method: str = "wald",
    confidence: float = 0.95,
) -> Answer:
    """Estimate a weighted proportion with its confidence interval.

    The proportion of rows with the event, between 0 and 1.

    ``event`` is a column of yes or no: ``df["smoker"] == "Yes"``.

    ``method`` is the way to the interval:

    - ``"wald"``: the default of SAS (``PROC SURVEYFREQ``, ``CL``). It can leave 0 to 1
      for a rare event.
    - ``"logit"``: on the logit scale (``CL(TYPE=LOGIT)``, and the default of
      ``svyciprop`` in R). Always between 0 and 1.
    - ``"exact"`` and ``"wilson"``: put the effective sample size into the formulas of
      ``proportion``, as Korn and Graubard (1998), Surv Methodol 24:193
      (``TYPE=CLOPPERPEARSON``, ``TYPE=WILSON``). Always between 0 and 1.
    """
    one_of(method, _SHARE, "method")
    level = confidence_level(confidence)
    rows, values, inside = _read(_events(event), design, where)
    p, z = _ratio(rows.w, values, inside)
    n, df = int(inside.sum()), rows.df(inside)
    se = rows.error(z)
    out = _interval(
        "proportion", p, se, df, level, n,
        weighted_events=float(rows.w[inside] @ values[inside]),
        weighted_n=float(rows.w[inside].sum()),
    ).with_(conf_method=_SHARE[method])  # fmt: skip
    if not n or np.isnan(se) or (method == "wald" and se > 0):
        return out
    if not 0 < p < 1 or not se:
        who = "None" if not values[inside].any() else "All"
        who = f"{who} of the subjects have it"
        who = "All clusters have the same percentage" if 0 < p < 1 else who
        return out.with_(
            conf_low=nan,
            conf_high=nan,
            note=f"{who}, so the interval is not estimable.",
        )
    t = _t(level, df)
    if method == "logit":
        middle, width = log(p / (1 - p)), t * se / (p * (1 - p))
        low, high = (1 / (1 + exp(-v)) for v in (middle - width, middle + width))
        return out.with_(conf_low=low, conf_high=high)
    effect = se**2 * (n - 1) / ((1 - rows.overall) * p * (1 - p))
    size = min(n / effect * (_t(level, n - 1) / t) ** 2, n)
    limits = _wilson if method == "wilson" else _clopper_pearson
    low, high = limits(size * p, size, float(stats.norm.ppf((1 + level) / 2)))
    return out.with_(
        conf_low=low, conf_high=high,
        more=out.more | {"design_effect": effect, "effective_n": size},
    )  # fmt: skip


# ---- two groups


def _difference(
    measure: str,
    method: str,
    x: Floats,
    group: Any,
    design: SurveyDesign,
    reference: Any,
    where: Any,
    confidence: float,
) -> Answer:
    level = confidence_level(confidence)
    side, _ = two_groups(group, reference)
    _same_length(len(design), group=side)
    rows, values, inside = _read(x, design, where, also=side >= 0)
    side = side[rows.at]
    first, z1 = _ratio(rows.w, values, inside & (side == 1))
    second, z2 = _ratio(rows.w, values, inside & (side == 0))
    se, df = rows.error(z1 - z2), rows.df(inside)
    gap = first - second
    t = gap / se if se > 0 else nan
    out = _interval(
        measure, gap, se, df, level, int(inside.sum()), first=first, second=second
    )
    return out.with_(
        conf_method="t interval", statistic=t, method=method,
        p_value=float(2 * stats.t.sf(abs(t), df)) if df > 0 else nan,
    )  # fmt: skip


def survey_t_test(
    x: ArrayLike,
    group: ArrayLike,
    design: SurveyDesign,
    reference: Any = None,
    where: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Answer:
    """Compare two weighted means with a t test.

    The difference is the other group minus ``reference``.

    ``survey_t_test(df["bp"], df["sex"], design, reference="M")`` is women minus men.

    SAS: ``PROC SURVEYMEANS``, ``DOMAIN sex / DIFFMEANS CLDIFF``. R: ``svyttest`` gives
    the same difference, error and t, but takes one degree of freedom less.
    """
    return _difference(
        "mean difference", "Design-based t test", numbers(x, "x", True), group, design,
        reference, where, confidence,
    )  # fmt: skip


def survey_risk_difference(
    event: ArrayLike,
    group: ArrayLike,
    design: SurveyDesign,
    reference: Any = None,
    where: ArrayLike | None = None,
    confidence: float = 0.95,
) -> Answer:
    """Calculate the difference of two weighted proportions.

    The other group minus ``reference``.

    A Wald interval with the t distribution. SAS: ``PROC SURVEYFREQ``, ``RISK``. R:
    ``svyby`` with ``covmat=TRUE``, then ``svycontrast``.
    """
    return _difference(
        "risk difference", "Design-based t test", _events(event), group, design,
        reference, where, confidence,
    ).with_(conf_method="Wald")  # fmt: skip


def survey_rank_test(
    x: ArrayLike, group: ArrayLike, design: SurveyDesign, where: ArrayLike | None = None
) -> Answer:
    """Compare the distributions of groups of a survey with a rank test.

    Each value gets its place in the population, between 0 and 1, and the mean places
    are compared: Lumley and Scott (2013), Biometrika 100:831. Two groups are the
    Wilcoxon test, more are the Kruskal-Wallis test. The estimate for two groups is the
    mean place of the first minus the second, in the order of the names.

    R: ``svyranktest`` gives the same statistic, but takes one degree of freedom less
    for each further group. SAS has no such test.
    """
    codes, names = labels(group)
    values = numbers(x, "x", True)
    _same_length(len(design), group=codes)
    rows, known, inside = _read(values, design, where, also=codes >= 0)
    place = np.zeros(len(known))
    if inside.any():
        _, at = np.unique(known[inside], return_inverse=True)
        size = np.bincount(at, rows.w[inside])
        place[inside] = ((np.cumsum(size) - size / 2) / size.sum())[at]
    here = np.unique(codes[rows.at][inside])
    out = _wald(rows, place, codes[rows.at], here, inside, "Kruskal-Wallis test")
    if len(here) != 2:
        return out
    first, second = (
        _ratio(rows.w, place, inside & (codes[rows.at] == c)) for c in here
    )
    se = rows.error(first[1] - second[1])
    t = (first[0] - second[0]) / se if se > 0 else nan
    df = rows.df(inside)
    return Answer(
        "difference of mean places", first[0] - second[0], se,
        statistic=t, df=df,
        p_value=float(2 * stats.t.sf(abs(t), df)) if df > 0 else nan,
        method="Design-based Wilcoxon test", n=out.n,
        more={"first": names[here[0]], "second": names[here[1]]},
    )  # fmt: skip


def survey_anova(
    x: ArrayLike, group: ArrayLike, design: SurveyDesign, where: ArrayLike | None = None
) -> Answer:
    """Compare the weighted means of several groups of a survey.

    A Wald F test. SAS: ``PROC SURVEYREG`` with the group as ``CLASS``. R:
    ``regTermTest`` of a ``svyglm``; it takes one degree of freedom less for each
    further group.
    """
    codes, _ = labels(group)
    values = numbers(x, "x", True)
    _same_length(len(design), group=codes)
    rows, known, inside = _read(values, design, where, also=codes >= 0)
    here = np.unique(codes[rows.at][inside])
    return _wald(rows, known, codes[rows.at], here, inside, "analysis of variance")


def _wald(
    rows: _Rows, x: Floats, codes: Ints, here: Ints, inside: Mask, name: str
) -> Answer:
    """All means against the last one."""
    k, df = len(here) - 1, rows.df(inside)
    out = Answer(
        "test", statistic=nan, df=float(max(k, 0)), df2=df, p_value=nan,
        method=f"Design-based {name}", n=int(inside.sum()),
    )  # fmt: skip
    if k < 1:
        return out.with_(note="Not estimable: only one group has values.")
    parts = [_ratio(rows.w, x, inside & (codes == c)) for c in here]
    gaps = np.array([p[0] - parts[-1][0] for p in parts[:-1]])
    v = rows.covariance(np.column_stack([p[1] - parts[-1][1] for p in parts[:-1]]))
    if np.isnan(v).any() or np.linalg.matrix_rank(v) < k or df <= 0:
        return out.with_(note="Not estimable: too few clusters.")
    f = float(gaps @ np.linalg.solve(v, gaps)) / k
    return out.with_(statistic=f, p_value=float(stats.f.sf(f, k, df)))


# ---- tables

_CHI: dict[str, str] = {
    "first order": "Rao-Scott chi-square test",
    "second order": "Rao-Scott chi-square test, second order",
}


def survey_chi_square(
    rows: ArrayLike,
    columns: ArrayLike,
    design: SurveyDesign,
    where: ArrayLike | None = None,
    method: str = "first order",
) -> Answer:
    """Test whether two categories of a survey are related (Rao-Scott).

    ``survey_chi_square(df["sex"], df["smoker"], design)``. The Rao-Scott test: the
    usual chi-square, divided by how much the design changes it. The p-value is that
    of the F distribution; the one of the chi-square distribution is in ``.more``.

    - ``"first order"``: divides by the mean effect of the design. The default of SAS
      (``PROC SURVEYFREQ``, ``CHISQ``).
    - ``"second order"``: allows also for effects that differ between the cells, Rao and
      Scott (1984), Ann Stat 12:46. The default of ``svychisq`` in R.
      ``CHISQ(SECONDORDER)`` in SAS is close to it, but not equal.
    """
    one_of(method, _CHI, "method")
    a, row_names = labels(rows)
    b, column_names = labels(columns)
    _same_length(len(design), rows=a, columns=b)
    shape = max(len(row_names), 1), max(len(column_names), 1)
    cell = np.where((a >= 0) & (b >= 0), a * shape[1] + b, -1)
    kept, at, inside = _read(np.where(cell < 0, nan, cell), design, where)
    hits = (at[:, None] == np.arange(shape[0] * shape[1])) & inside[:, None]
    v = np.where(inside, kept.w, 0.0)
    n, size = int(inside.sum()), float(v.sum())
    out = Answer(
        "test", statistic=nan, df=nan, df2=nan, p_value=nan, method=_CHI[method], n=n
    )
    if not n:
        return out.with_(note="There are no values.")
    p = (v @ hits / size).reshape(shape)
    use = np.ix_(p.sum(1) > 0, p.sum(0) > 0)
    p, hits = p[use], hits.reshape(len(v), *shape)[:, use[0][:, 0]][:, :, use[1][0]]
    k = (p.shape[0] - 1) * (p.shape[1] - 1)
    if not k:
        return out.with_(note="The test requires two rows and two columns with values.")
    z = v[:, None] * (hits.reshape(len(v), -1) - p.ravel()) / size
    cov = kept.covariance(np.where(inside[:, None], z, 0.0))
    df = kept.df(inside)
    if np.isnan(cov).any() or df <= 0:
        return out.with_(note="Not estimable: too few clusters.")
    expected = np.outer(p.sum(1), p.sum(0))
    pearson = n * float(((p - expected) ** 2 / expected).sum())
    if method == "first order":
        effect = _first_order(p, cov, n) / (1 - kept.overall)
        f, top = pearson / effect / k, float(k)
    else:
        effects = _generalized_effects(p, cov) * n
        effect = float(effects.mean())
        f = pearson / float(effects.sum())
        top = float(effects.sum() ** 2 / (effects**2).sum())
    chi = pearson / effect
    return out.with_(
        statistic=f, df=top, df2=top * df, p_value=float(stats.f.sf(f, top, top * df)),
        more={
            "pearson": pearson, "design_correction": effect, "chi_square": chi,
            "chi_square_df": k, "chi_square_p": float(stats.chi2.sf(chi, k)),
        },
    )  # fmt: skip


def _first_order(p: Floats, cov: Floats, n: int) -> float:
    """The mean design effect of the table: cells, less rows, less columns."""
    r, c = p.shape
    by_row, by_column = np.kron(np.eye(r), np.ones(c)), np.kron(np.ones(r), np.eye(c))
    total = 0.0
    for sign, part in ((1, np.eye(r * c)), (-1, by_row), (-1, by_column)):
        share, spread = part @ p.ravel(), np.einsum("ij,jk,ik->i", part, cov, part)
        some = share > 0
        total += sign * float((spread[some] / share[some]).sum())
    return float(total * (n - 1) / ((r - 1) * (c - 1)))


def _generalized_effects(p: Floats, cov: Floats) -> Floats:
    """Eigenvalues of ``(C' D^-1 C)^-1 (C' D^-1 V D^-1 C)``, Rao and Scott (1984).

    ``D`` holds the shares and ``C`` the contrasts that are no row and no column
    effect.
    """

    def contrasts(size: int) -> Floats:
        return np.vstack([np.eye(size - 1), -np.ones(size - 1)])

    c = np.kron(contrasts(p.shape[0]), contrasts(p.shape[1]))
    flat = p.ravel()
    scaled = np.divide(1.0, flat, out=np.zeros(len(flat)), where=flat > 0)[:, None] * c
    found = np.linalg.eigvals(np.linalg.solve(c.T @ scaled, scaled.T @ cov @ scaled))
    out: Floats = np.real(found)
    return out


CATALOGUE: tuple[Entry, ...] = (
    Entry(
        "Survey design",
        "How do I use survey weights, strata and clusters?",
        "ts.stat.survey_design(weights, strata=stratum, clusters=psu)",
        'ts.summary(df, by="sex", weights="wt", strata="stratum", clusters="psu")',
        "PROC SURVEYMEANS, WEIGHT, STRATA, CLUSTER",
        "survey::svydesign(ids = ~psu, strata = ~stratum, weights = ~wt, nest = TRUE)",
        ("sampling weights", "complex survey", "NHANES", "PSU", "tbl_svysummary"),
    ),
    Entry(
        "Weighted mean",
        "What is the mean in the population of the survey?",
        "ts.stat.survey_mean(x, design)",
        '.stats("mean (ci)")',
        "PROC SURVEYMEANS, MEAN CLM",
        "survey::svymean",
        ("domain", "subpopulation", "Taylor linearization"),
    ),
    Entry(
        "Weighted total",
        "What is the total in the population of the survey?",
        "ts.stat.survey_total(x, design)",
        '.stats("sum")',
        "PROC SURVEYMEANS, SUM; PROC SURVEYFREQ, weighted frequency",
        "survey::svytotal",
        ("weighted count",),
    ),
    Entry(
        "Weighted standard deviation",
        "What is the SD in the population of the survey?",
        "ts.stat.survey_sd(x, design)",
        '.stats("mean (sd)")',
        "",
        "sqrt(survey::svyvar(x, design))",
        ("weighted SD",),
    ),
    Entry(
        "Weighted median and quantiles",
        "What is the median in the population of the survey?",
        "ts.stat.survey_quantile(x, design, 0.5)",
        '.stats("median (q1, q3)")',
        "PROC SURVEYMEANS, MEDIAN QUARTILES",
        "survey::svyquantile",
        ("Woodruff", "weighted quartiles"),
    ),
    Entry(
        "Weighted percent",
        "What is the percentage in the population of the survey?",
        'ts.stat.survey_proportion(df["smoker"] == "Yes", design)',
        '.stats(categories="% (ci)")',
        "PROC SURVEYFREQ, CL",
        "survey::svyciprop",
        ("weighted proportion", "prevalence", "Korn-Graubard", "logit"),
    ),
    Entry(
        "Weighted t test",
        "Do two groups of a survey have the same mean?",
        'ts.stat.survey_t_test(x, sex, design, reference="M")',
        '.compare("M") or .p_values()',
        "PROC SURVEYMEANS, DOMAIN / DIFFMEANS",
        "survey::svyttest",
        ("design-based t test", "difference of means"),
    ),
    Entry(
        "Weighted difference of percents",
        "What is the difference between two percentages of a survey?",
        'ts.stat.survey_risk_difference(smoker, sex, design, reference="M")',
        '.compare("M")',
        "PROC SURVEYFREQ, RISK",
        "survey::svycontrast",
        ("prevalence difference",),
    ),
    Entry(
        "Weighted analysis of variance",
        "Do several groups of a survey have the same mean?",
        "ts.stat.survey_anova(x, group, design)",
        ".p_values()",
        "PROC SURVEYREG, CLASS",
        "survey::regTermTest",
        ("Wald F test",),
    ),
    Entry(
        "Rank test for surveys",
        "Do groups of a survey have the same distribution?",
        "ts.stat.survey_rank_test(x, group, design)",
        '.p_values("wilcoxon")',
        "",
        "survey::svyranktest",
        ("weighted Wilcoxon", "weighted Kruskal-Wallis", "Lumley and Scott"),
    ),
    Entry(
        "Rao-Scott chi-square test",
        "Are two categorical variables of a survey associated?",
        "ts.stat.survey_chi_square(sex, smoker, design)",
        ".p_values()",
        "PROC SURVEYFREQ, CHISQ",
        "survey::svychisq",
        ("weighted chi-square", "design-adjusted"),
    ),
)
