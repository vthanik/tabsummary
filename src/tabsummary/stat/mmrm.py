"""Repeated measurements: the mixed model of PROC MIXED with REPEATED (MMRM).

Fitted by restricted maximum likelihood with exact first and second derivatives.
The adjusted covariance and the degrees of freedom follow Kenward and Roger
(Biometrics 1997;53:983-997).
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import ArrayLike
from scipy import linalg, stats

from .._errors import InputError, SummaryError, one_of
from ._catalogue import Entry
from ._design import (
    WEIGHTS,
    Design,
    Floats,
    Ints,
    as_list,
    by_column,
    is_missing,
    make_design,
)
from ._fit import (
    LINEAR,
    NAN,
    CovarianceRow,
    Fit,
    FitRow,
    Solution,
    TestRow,
    coefficient_rows,
    level_rows,
    outcome,
    subjects,
    term_tests,
    wald,
    with_means,
)
from ._input import confidence_level

__all__ = ["mmrm"]

COVARIANCES = (
    "unstructured",
    "heterogeneous toeplitz",
    "toeplitz",
    "heterogeneous ar(1)",
    "ar(1)",
    "heterogeneous compound symmetry",
    "compound symmetry",
)
"""From many parameters to few."""

METHODS = ("kenward-roger", "satterthwaite", "between-within")


def mmrm(
    value: ArrayLike,
    data: Mapping[str, Any],
    predictors: Iterable[str],
    *,
    id: ArrayLike,
    time: str,
    covariance: str = "unstructured",
    group: str | None = None,
    df: str = "kenward-roger",
    reference: Mapping[str, Any] | None = None,
    levels: Mapping[str, Sequence[Any]] | None = None,
    per: Mapping[str, float] | None = None,
    means: str | None = None,
    weights: str = "equal",
    confidence: float = 0.95,
) -> Fit:
    """Fit a mixed model for repeated measures (MMRM).

    Estimates the differences at each visit from all visits together.

    ``mmrm(change, data, ["TRT01A*AVISIT", "BASE*AVISIT"], id="USUBJID",
    time="AVISIT", means="TRT01A", reference={"TRT01A": "Placebo"})``. The model holds
    what ``predictors`` names and nothing else. One row is one visit of one subject.

    As PROC MIXED with ``model chg = trt|avisit base|avisit / ddfm=kr;``,
    ``repeated avisit / subject=usubjid type=un;`` and
    ``lsmeans trt*avisit / diff cl;``.

    ``covariance`` says how the k visits of a subject go together, with ``TYPE=`` of
    SAS. From many numbers to estimate to few:

    - ``"unstructured"`` (``UN``): one SD for each visit and any correlation of two
      visits. k (k + 1) / 2 numbers. The default.
    - ``"heterogeneous toeplitz"`` (``TOEPH``): one SD for each visit. The correlation
      depends on the number of steps between two visits. 2k - 1 numbers.
    - ``"toeplitz"`` (``TOEP``): the same with one SD for all visits. k numbers.
    - ``"heterogeneous ar(1)"`` (``ARH(1)``): one SD for each visit. The correlation
      falls by the same factor with each step. k + 1 numbers.
    - ``"ar(1)"`` (``AR(1)``): the same with one SD for all visits. 2 numbers.
    - ``"heterogeneous compound symmetry"`` (``CSH``): one SD for each visit and the
      same correlation for all pairs. k + 1 numbers.
    - ``"compound symmetry"`` (``CS``): one SD and one correlation. 2 numbers.

    The four structures with steps need the order of the visits in ``levels``. If a fit
    fails, the error names the next structure. It never changes by itself.

    ``df`` is the method for the degrees of freedom, ``DDFM=`` of SAS:

    - ``"kenward-roger"``: also corrects the standard errors for small studies. It is
      without second derivatives of the covariance: ``KR`` for unstructured, Toeplitz
      and compound symmetry, which have none, and ``KR(FIRSTORDER)`` for the others. The
      default.
    - ``"satterthwaite"``: does not correct the standard errors.
    - ``"between-within"`` (``BW``): counts subjects and visits.

    Parameters
    ----------
    predictors
        What the model holds, such as ``["TRT01A*AVISIT", "BASE*AVISIT"]``. ``"a*b"`` is
        both and their interaction, ``"a:b"`` the interaction only. Always needed.
    id
        The subject of each row: the name of its variable, or the variable.
    time
        The name of the variable with the visit.
    covariance
        How the visits of a subject go together: one of the structures above.
    group
        A category whose levels each get a covariance of their own (``GROUP=``).
    df
        ``"kenward-roger"``, ``"satterthwaite"`` or ``"between-within"``, as explained
        above.
    means
        The category that gets adjusted means and differences: at each visit, and
        over all visits.
    levels
        All levels of a category in their order. For the visits:
        ``{"AVISIT": ["Week 8", "Week 16", "Week 24"]}``.

    The other words are those of ``linear``.
    """
    confidence = confidence_level(confidence)
    data = by_column(data)
    one_of(covariance, COVARIANCES, "covariance")
    one_of(df, METHODS, "df")
    one_of(weights, WEIGHTS, "weights")
    y = outcome(value, "value")
    complete = ~np.isnan(y)
    for word, name in (("time", time), ("group", group)):
        if name is not None and name not in data:
            raise InputError(
                f"{word}= names {name!r}, which is not a variable of data."
            )
    predictors = [predictors] if isinstance(predictors, str) else list(predictors)
    extra = [c for c in (time, group) if c is not None]
    outside = [c for c in extra if not _is_used(c, predictors)]
    design = make_design(
        data,
        predictors,
        reference=reference,
        levels={k: v for k, v in (levels or {}).items() if k not in outside},
        per=per,
        complete=complete & _present(data, extra, len(y)),
        categories=extra,
    )
    # The visit and the group are read as categories, also outside the model.
    around = make_design(
        data,
        extra,
        levels={k: v for k, v in (levels or {}).items() if k in extra},
        complete=design.used,
        categories=extra,
    )
    notes = [*design.notes, *design.overlap_notes()]
    if time in outside:
        notes.append(
            f"The visit is not in the model. For comparisons at each visit, write "
            f"'treatment*{time}' in predictors=."
        )
    visits = around.levels[time]
    if (
        covariance not in ("unstructured", *COVARIANCES[-2:])
        and time not in (levels or {})
        and len(visits) > 2
        and any(isinstance(v, str) for v in visits)
    ):
        raise InputError(
            f"covariance={covariance!r} needs the order of the visits. Write "
            f"levels={{{time!r}: {list(visits)!r}}} in the right order."
        )
    y = y[design.used]
    who = subjects(id, design, data)
    problem = _Problem(design, around, y, who, time, group, covariance)
    state = problem.solve()
    solution = _solution(problem, state, df)
    estimates, _ = coefficient_rows(design, solution, LINEAR, confidence)
    kept, raw = design.independent()
    size = 2 * float(
        np.log(np.abs(np.diag(linalg.qr(raw[:, kept], mode="r")[0]))).sum()
    )
    # As if the model had been fitted with the columns that SAS takes.
    shift = size - design.rank * math.log(design.n)
    minus2 = state.value + shift
    q, count = len(state.theta), len(problem.names)
    f, df1, df2, p = solution.joint(design.everything())
    null = problem.value_without_covariance() + shift
    chi, more_parameters = max(null - minus2, 0.0), q - 1
    groups = around.levels[group] if group else (None,)
    fit = Fit(
        kind="mmrm",
        method=(
            f"Mixed model for repeated measures (REML), "
            f"{covariance_name(covariance)} covariance"
            f"{f' for each {group}' if group else ''}, "
            f"{_NAMES[df]} degrees of freedom, type 3 F tests"
        ),
        confidence=confidence,
        estimates=estimates,
        ratios=None,
        tests=term_tests(design, solution),
        overall_test=TestRow("all predictors", df1, df2, f, p, "F test of all"),
        fit=FitRow(
            "mmrm",
            design.rows_read,
            design.n,
            count,
            None,
            -minus2 / 2,
            minus2 + 2 * q,
            minus2 + q * math.log(count),
            True,
        ),
        levels=level_rows(design),
        covariance=tuple(
            CovarianceRow(
                g,
                visits[i],
                visits[j],
                float(s[i, j]),
                float(s[i, j] / math.sqrt(s[i, i] * s[j, j])),
            )
            for g, s in zip(groups, state.sigma, strict=True)
            for i in range(len(visits))
            for j in range(i + 1)
        ),
        notes=tuple(notes),
        more={
            "covariance": covariance,
            "covariance_parameters": q,
            "steps": state.steps,
            "test_of_covariance": TestRow(
                "covariance",
                more_parameters,
                None,
                chi if more_parameters else NAN,
                float(stats.chi2.sf(chi, more_parameters)) if more_parameters else NAN,
                "Likelihood ratio test against equal variances without correlation",
            ),
        },
        _design=design,
        _solution=solution,
        _time=time if time not in outside else None,
        _weights=weights,
    )
    return with_means(fit, means)


def covariance_name(covariance: str) -> str:
    """As it stands in a sentence: ``"heterogeneous Toeplitz"``, ``"AR(1)"``."""
    return covariance.replace("toeplitz", "Toeplitz").replace("ar(1)", "AR(1)")


_NAMES = {
    "kenward-roger": "Kenward-Roger",
    "satterthwaite": "Satterthwaite",
    "between-within": "between-within",
}


def _is_used(name: str, predictors: Iterable[str]) -> bool:
    return any(
        name == p or name in (s.strip() for s in p.replace(":", "*").split("*"))
        for p in predictors
    )


def _present(data: Mapping[str, Any], names: list[str], n: int) -> Any:
    ok = np.ones(n, dtype=bool)
    for name in names:
        column = as_list(data[name], name)
        if len(column) != n:
            raise InputError(f"{name} has {len(column)} values, but there are {n}.")
        ok &= ~np.array([is_missing(v) for v in column], dtype=bool)
    return ok


# ---- covariance structures ---------------------------------------------------


class _Structure:
    """From parameters to a matrix, with first and second derivatives.

    Unstructured: the elements themselves. The others: logarithms of standard
    deviations (one, or one for each visit) and correlations.
    """

    def __init__(self, name: str, k: int) -> None:
        self.k = k
        self.linear = name == "unstructured" or k == 1
        if self.linear:
            i, j = np.tril_indices(k)
            self.size = len(i)
            self.elements = np.zeros((self.size, k, k))
            at = np.arange(self.size)
            self.elements[at, i, j] = self.elements[at, j, i] = 1.0
            return
        own = name.startswith("heterogeneous")
        self.loads = np.eye(k) if own else np.ones((1, k))
        self.kind = name.removeprefix("heterogeneous ")
        self.lags = np.abs(np.subtract.outer(np.arange(k), np.arange(k)))
        self.sds = len(self.loads)
        self.size = self.sds + (k - 1 if self.kind == "toeplitz" else 1)

    def start(self, variances: Floats) -> Floats:
        if self.linear:
            return np.asarray(np.einsum("aii,i->a", self.elements, variances))
        if self.sds == 1:
            variances = np.array([variances.mean()])
        return np.concatenate([np.log(variances) / 2, np.zeros(self.size - self.sds)])

    def _correlation(self, rho: Floats) -> tuple[Floats, Floats, Floats]:
        k, m = self.k, len(rho)
        first, second = np.zeros((m, k, k)), np.zeros((k, k))
        if self.kind == "ar(1)":
            d = self.lags
            r = np.where(d == 0, 1.0, rho[0] ** d)
            first[0] = np.where(d > 0, d * rho[0] ** np.maximum(d - 1, 0), 0.0)
            second = np.where(d > 1, d * (d - 1) * rho[0] ** np.maximum(d - 2, 0), 0.0)
            return r, first, second
        r = np.eye(k)
        for a in range(m):
            here = self.lags == a + 1 if self.kind == "toeplitz" else self.lags > 0
            first[a] = here
            r = r + rho[a] * here
        return r, first, second

    def build(self, theta: Floats) -> Floats:
        if self.linear:
            return np.asarray(np.einsum("a,aij->ij", theta, self.elements))
        sd = np.exp(theta[: self.sds] @ self.loads)
        r = self._correlation(theta[self.sds :])[0]
        return np.asarray(np.outer(sd, sd) * r, dtype=np.float64)

    def slopes(self, theta: Floats) -> tuple[Floats, Floats | None]:
        """The derivatives of the matrix, and the second ones if there are any."""
        if self.linear:
            return self.elements, None
        n, k = self.sds, self.k
        sd = np.exp(theta[:n] @ self.loads)
        r, dr, ddr = self._correlation(theta[n:])
        size = np.outer(sd, sd)
        both = self.loads[:, :, None] + self.loads[:, None, :]
        first = np.concatenate([both * (size * r), size * dr])
        second = np.zeros((self.size, self.size, k, k))
        second[:n, :n] = both[:, None] * both[None, :] * (size * r)
        cross = both[:, None] * (size * dr)[None, :]
        second[:n, n:] = cross
        second[n:, :n] = np.swapaxes(cross, 0, 1)
        second[n:, n:] = 0.0
        if self.kind == "ar(1)":
            second[n, n] = size * ddr
        return first, second


# ---- the fit -----------------------------------------------------------------


@dataclass(frozen=True)
class _State:
    """The best point, and what the degrees of freedom need."""

    theta: Floats
    sigma: list[Floats]
    value: float
    steps: int
    beta: Floats
    cov: Floats
    """Without the correction."""
    p: Floats
    """The derivatives of the inverse of ``cov`` by each parameter."""
    w: Floats
    """The covariance of the parameters."""


@dataclass(frozen=True)
class _Block:
    """All subjects of one group who came to the same visits."""

    group: int
    at: Ints
    x: Floats
    y: Floats
    rows: Ints


class _Problem:
    def __init__(
        self,
        design: Design,
        around: Design,
        y: Floats,
        who: list[Any],
        time: str,
        group: str | None,
        covariance: str,
    ) -> None:
        self.design, self.time = design, time
        visits = around.levels[time]
        t = around.codes[time]
        g = around.codes[group] if group else np.zeros(len(y), dtype=np.intp)
        numbers: dict[Any, int] = {}
        s = np.array([numbers.setdefault(w, len(numbers)) for w in who], dtype=np.intp)
        self.names = list(numbers)
        self.n, self.p = design.x.shape
        self.k, self.covariance = len(visits), covariance
        self.x, self.y = design.x, y
        order = np.lexsort((t, s))
        t, g, s = t[order], g[order], s[order]
        same = (s[1:] == s[:-1]) & (t[1:] == t[:-1])
        if same.any():
            first = int(np.flatnonzero(same)[0])
            raise InputError(
                f"Subject {self.names[s[first]]!r} has two rows at "
                f"{visits[t[first]]!r}. "
                "Keep one row for each subject and visit."
            )
        if ((s[1:] == s[:-1]) & (g[1:] != g[:-1])).any():
            first = int(np.flatnonzero((s[1:] == s[:-1]) & (g[1:] != g[:-1]))[0])
            raise InputError(f"Subject {self.names[s[first]]!r} is in two groups.")
        starts = np.flatnonzero(np.r_[True, s[1:] != s[:-1]])
        ends = np.r_[starts[1:], len(s)]
        found: dict[tuple[int, ...], list[Ints]] = {}
        for a, b in zip(starts, ends, strict=True):
            key = (int(g[a]), *(int(v) for v in t[a:b]))
            found.setdefault(key, []).append(order[a:b])
        self.blocks = [
            _Block(
                key[0],
                np.array(key[1:], dtype=np.intp),
                design.x[np.array(rows)],
                y[np.array(rows)],
                np.array(rows),
            )
            for key, rows in found.items()
        ]
        self.groups = len(around.levels[group]) if group else 1
        self.structure = _Structure(covariance, self.k)
        if self.n <= self.p:
            raise InputError(
                f"{self.n} rows and {self.p} coefficients: there is nothing left to "
                "estimate the covariance. Take a predictor out."
            )
        if covariance == "unstructured":
            self._check_pairs(visits, around.levels[group] if group else (None,))
        residual = y - self.x @ (self.x.T @ y) / self.n
        self.rest = float(residual @ residual)
        if self.rest <= 1e-20 * float(y @ y) or not self.rest > 0:
            raise InputError("The model fits every value exactly. Nothing varies.")
        self.variances = np.full((self.groups, self.k), self.rest / self.n)
        for one in range(self.groups):
            for v in range(self.k):
                r = residual[order][(g == one) & (t == v)]
                if len(r) > 1:
                    spread = float(r @ r) / len(r)
                    self.variances[one, v] = max(spread, 1e-3 * self.rest / self.n)

    def _check_pairs(self, visits: Sequence[Any], groups: Sequence[Any]) -> None:
        for g, name in enumerate(groups):
            together = np.zeros((self.k, self.k))
            for b in self.blocks:
                if b.group == g:
                    together[np.ix_(b.at, b.at)] += len(b.y)
            missing: list[list[int]] = np.argwhere(together == 0).tolist()
            if missing:
                a, c = visits[max(missing[0])], visits[min(missing[0])]
                where = f" in {name!r}" if name is not None else ""
                who = (
                    f"No subject{where} has a value at {a!r}"
                    if a == c
                    else f"No subject{where} has values at both {c!r} and {a!r}"
                )
                raise SummaryError(
                    f"{who}, so covariance='unstructured' cannot be estimated. "
                    + _next_simpler("unstructured")
                )

    def matrices(self, theta: Floats) -> list[Floats]:
        return [self.structure.build(part) for part in np.split(theta, self.groups)]

    def _look(
        self, theta: Floats
    ) -> tuple[float, list[Floats], Floats, Floats, list[Any]] | None:
        """The value at ``theta``. ``None`` if a matrix is not valid there."""
        with np.errstate(all="ignore"):
            sigma = self.matrices(theta)
            if any(log_det(s) is None for s in sigma):
                return None
        xx, xy = np.zeros((self.p, self.p)), np.zeros(self.p)
        yy = logs = 0.0
        parts = []
        for b in self.blocks:
            part = sigma[b.group][np.ix_(b.at, b.at)]
            try:
                inverse = np.linalg.inv(part)
            except np.linalg.LinAlgError:
                return None
            ix = np.einsum("ij,sjb->sib", inverse, b.x)
            iy = b.y @ inverse
            flat = b.x.reshape(-1, self.p)
            xx += flat.T @ ix.reshape(-1, self.p)
            xy += flat.T @ iy.ravel()
            yy += float((b.y * iy).sum())
            logs += len(b.y) * (log_det(part) or 0.0)
            parts.append((b, inverse, ix, iy))
        size = log_det(xx)
        if size is None:
            return None
        f = np.linalg.inv(xx)
        beta = f @ xy
        value = (
            logs
            + size
            + yy
            - float(xy @ beta)
            + (self.n - self.p) * math.log(2 * math.pi)
        )
        return value, sigma, (f + f.T) / 2, beta, parts

    def value_without_covariance(self) -> float:
        """The same criterion with one variance and no correlation."""
        df = self.n - self.p
        fixed = self.p * math.log(self.n)
        return float(df * (math.log(2 * math.pi * self.rest / df) + 1) + fixed)

    def _curves(
        self, theta: Floats, f: Floats, beta: Floats, parts: list[Any]
    ) -> tuple[Floats, Floats, Floats, Floats]:
        """Gradient, observed and expected second derivatives, and P."""
        k, p, q = self.k, self.p, self.structure.size
        total = q * self.groups
        gradient = np.zeros(total)
        traces, squares, fixed = (np.zeros((total, total)) for _ in range(3))
        extra = np.zeros((total, total))
        ps, us = np.zeros((total, p, p)), np.zeros((total, p))
        for g, part in enumerate(np.split(theta, self.groups)):
            slot = slice(g * q, (g + 1) * q)
            d1, d2 = self.structure.slopes(part)
            slope = np.zeros((k, k))
            t4, c4, q4 = (np.zeros((k, k, k, k)) for _ in range(3))
            m, u = np.zeros((k, k, p, p)), np.zeros((k, k, p))
            for b, inverse, ix, iy in parts:
                if b.group != g:
                    continue
                at, n = b.at, len(b.y)
                size = len(at)
                r = iy - ix @ beta
                flat = ix.transpose(1, 2, 0).reshape(size * p, n)
                cross = (flat @ flat.T).reshape(size, p, size, p).transpose(0, 2, 1, 3)
                spread = np.einsum("ilab,ab->il", cross, f)
                rr = r.T @ r
                here = np.ix_(at, at)
                four = np.ix_(at, at, at, at)
                slope[here] += n * inverse - rr - spread
                t4[four] += n * np.einsum("jk,li->ijkl", inverse, inverse)
                c4[four] += np.einsum("il,jk->ijkl", rr, inverse)
                q4[four] += np.einsum("il,jk->ijkl", spread, inverse)
                m[here] += cross
                u[here] += np.einsum("sia,sj->ija", ix, r)
            gradient[slot] = np.einsum("aij,ij->a", d1, slope)
            ps[slot] = -np.einsum("aij,ijbc->abc", d1, m)
            us[slot] = np.einsum("aij,ijb->ab", d1, u)
            for out, four_way in ((traces, t4), (squares, c4), (fixed, q4)):
                half = np.einsum("aij,ijkl->akl", d1, four_way)
                out[slot, slot] = np.einsum("akl,bkl->ab", half, d1)
            if d2 is not None:
                extra[slot, slot] = np.einsum("abij,ij->ab", d2, slope)
        fp = np.einsum("ij,ajk->aik", f, ps)
        pp = np.einsum("aij,bji->ab", fp, fp)
        expected = traces - 2 * fixed + pp
        observed = -traces + 2 * squares + 2 * fixed - pp - 2 * us @ f @ us.T + extra
        return gradient, (observed + observed.T) / 2, (expected + expected.T) / 2, ps

    def solve(self) -> _State:
        """Newton's method. Far from the top it uses the expected curvature."""
        theta = np.concatenate([self.structure.start(v) for v in self.variances])
        found = self._look(theta)
        assert found is not None
        for step in range(1, 151):
            value, sigma, f, beta, parts = found
            gradient, observed, expected, ps = self._curves(theta, f, beta, parts)
            good = step > 3 and np.linalg.eigvalsh(observed)[0] > 0
            try:
                move = -np.linalg.solve(observed if good else expected, gradient)
            except np.linalg.LinAlgError:
                break
            gain = -float(gradient @ move)
            if abs(gain) < 1e-16 * (1 + abs(value)) and good:
                w = 2 * np.linalg.inv(observed)
                if np.linalg.cond(_scaled(observed)) > 1e12:
                    break
                return _State(theta, sigma, value, step, beta, f, ps, w)
            if gain <= 0:
                break
            length = 1.0
            while length > 1e-9:
                there = theta + length * move
                new = self._look(there)
                if new is not None and new[0] <= value + 1e-9 * (1 + abs(value)):
                    theta, found = there, new
                    break
                length /= 2
            else:
                break
        raise SummaryError(
            f"The model did not converge with covariance={self.covariance!r}. "
            + _next_simpler(self.covariance)
        )


def log_det(a: Floats) -> float | None:
    """Of a valid covariance matrix. ``None`` if it is not one."""
    if not np.isfinite(a).all():
        return None
    try:
        root = np.linalg.cholesky(a)
    except np.linalg.LinAlgError:
        return None
    return 2 * float(np.log(np.diag(root)).sum())


def _scaled(a: Floats) -> Floats:
    size = np.sqrt(np.diag(a))
    return np.asarray(a / np.outer(size, size), dtype=np.float64)


def _next_simpler(name: str) -> str:
    place = COVARIANCES.index(name) + 1
    if place == len(COVARIANCES):
        return "It is the simplest one. Look at the data, or take a predictor out."
    return (
        f"The next simpler one is covariance={COVARIANCES[place]!r}. "
        "Write it if your analysis plan allows it."
    )


# ---- errors and degrees of freedom -------------------------------------------


def _solution(problem: _Problem, state: _State, method: str) -> Solution:
    if method == "between-within":
        return _BetweenWithin(problem, state)
    if method == "satterthwaite":
        return _Satterthwaite(state, state.cov)
    return _KenwardRoger(state, _adjusted(problem, state))


def _adjusted(problem: _Problem, state: _State) -> Floats:
    """The covariance of the coefficients, corrected for small samples."""
    f, w, q = state.cov, state.w, problem.structure.size
    middle = -np.einsum("ab,aij,jk,bkl->il", w, state.p, f, state.p, optimize=True)
    for g, part in enumerate(np.split(state.theta, problem.groups)):
        slot = slice(g * q, (g + 1) * q)
        d1, _ = problem.structure.slopes(part)
        w4 = np.einsum("ab,aij,bkl->ijkl", w[slot, slot], d1, d1, optimize=True)
        for b in problem.blocks:
            if b.group != g:
                continue
            inverse = np.linalg.inv(state.sigma[g][np.ix_(b.at, b.at)])
            weight = np.einsum(
                "ijkl,jk->il", w4[np.ix_(b.at, b.at, b.at, b.at)], inverse
            )
            ix = np.einsum("ij,sjb->sib", inverse, b.x)
            right = np.einsum("il,slb->sib", weight, ix)
            middle += ix.reshape(-1, problem.p).T @ right.reshape(-1, problem.p)
    out = f + 2 * f @ middle @ f
    return np.asarray((out + out.T) / 2, dtype=np.float64)


class _Satterthwaite(Solution):
    test_name = "F test, type 3"

    def __init__(self, state: _State, cov: Floats) -> None:
        super().__init__(state.beta, cov, NAN)
        self.plain, self.ps, self.w = state.cov, state.p, state.w

    def error(self, c: Floats) -> tuple[float, float | None]:
        z = self.plain @ c
        slope = -np.einsum("i,aij,j->a", z, self.ps, z)
        below = float(slope @ self.w @ slope)
        df = 2 * float(c @ z) ** 2 / below if below > 0 else math.inf
        return math.sqrt(max(float(c @ self.cov @ c), 0.0)), df

    def joint(self, rows: Floats) -> tuple[float, float, float | None, float]:
        """Fai and Cornelius (1996), as SAS."""
        chi, rank = wald(rows, self.beta, self.cov)
        if rank == 0:
            return NAN, 0, NAN, NAN
        values, vectors = np.linalg.eigh(rows @ self.plain @ rows.T)
        keep = vectors[:, values > 1e-10 * values[-1]].T @ rows
        dfs = np.array([self.error(c)[1] for c in keep])
        if rank == 1:
            df = float(dfs[0])
        else:
            e = float((dfs[dfs > 2] / (dfs[dfs > 2] - 2)).sum())
            df = 2 * e / (e - rank) if e > rank else 0.0
        f = chi / rank
        return f, rank, df, float(stats.f.sf(f, rank, df)) if df > 0 else NAN


class _KenwardRoger(_Satterthwaite):
    def joint(self, rows: Floats) -> tuple[float, float, float | None, float]:
        """The scaled F test of Kenward and Roger, row group 3 of the paper."""
        chi, size = wald(rows, self.beta, self.cov)
        if size == 0:
            return NAN, 0, NAN, NAN
        values, vectors = np.linalg.eigh(rows @ self.plain @ rows.T)
        good = values > 1e-10 * values[-1]
        white = (vectors[:, good] / np.sqrt(values[good])).T @ rows
        if size == 1:
            df = self.error(white[0])[1]
            assert df is not None
            return chi, 1, df, float(stats.f.sf(chi, 1, df))
        z = white @ self.plain
        g = np.einsum("ri,aij,sj->ars", z, self.ps, z, optimize=True)
        trace = np.einsum("arr->a", g)
        a1 = float(trace @ self.w @ trace)
        a2 = float((self.w * np.einsum("ars,bsr->ab", g, g)).sum())
        m = size
        b = (a1 + 6 * a2) / (2 * m)
        share = ((m + 1) * a1 - (m + 4) * a2) / ((m + 2) * a2)
        below = 3 * m + 2 * (1 - share)
        c1, c2, c3 = share / below, (m - share) / below, (m + 2 - share) / below
        mean = 1 / (1 - a2 / m)
        variance = 2 / m * (1 + c1 * b) / ((1 - c2 * b) ** 2 * (1 - c3 * b))
        ratio = variance / (2 * mean**2)
        df = 4 + (m + 2) / (m * ratio - 1)
        f = df / (mean * (df - 2)) * chi / m
        return f, m, df, float(stats.f.sf(f, m, df)) if df > 0 else NAN


class _BetweenWithin(Solution):
    """Degrees of freedom between and within subjects.

    What compares subjects gets those of subjects, what changes within them those of the
    visits. Unstructured always takes the first, as SAS.
    """

    test_name = "F test, type 3"

    def __init__(self, problem: _Problem, state: _State) -> None:
        super().__init__(state.beta, state.cov, NAN)
        self.design, self.time = problem.design, problem.time
        inside = np.zeros((problem.p, problem.p))
        steady = np.ones(self.design.width, dtype=bool)
        full = self._over_time(self.design.full.T).T
        for b in problem.blocks:
            x = (b.x - b.x.mean(1, keepdims=True)).reshape(-1, problem.p)
            inside += x.T @ x
            z = full[b.rows]
            steady &= (np.abs(z - z[:, :1]) < 1e-10).all((0, 1))
        self.steady = steady
        between = int((np.linalg.eigvalsh(inside / problem.n) < 1e-10).sum())
        self.between = len(problem.names) - between
        self.within = problem.n - len(problem.names) - (problem.p - between)
        self.always = problem.covariance == "unstructured"

    def _over_time(self, rows: Floats, mean: bool = False) -> Floats:
        """Rows of the matrix, summed over the visits (or their mean)."""
        out = rows.copy()
        for term, place in self.design.places.items():
            factors = self.design.factors(term)
            if self.time not in factors:
                continue
            shape = (*self.design.shape(term), rows.shape[1])
            axis = factors.index(self.time)
            block = rows[place].reshape(shape)
            total = block.sum(axis, keepdims=True) / (shape[axis] if mean else 1)
            out[place] = np.broadcast_to(total, shape).reshape(-1, rows.shape[1])
        return out

    def _df(self, rows: Floats) -> float:
        if self.always:
            return float(self.between)
        for row in rows:
            contrast = self.design.from_basis(row)
            flat = self._over_time(contrast[:, None], mean=True)[:, 0]
            size = 1e-8 * max(float(np.abs(contrast).max()), 1.0)
            if (np.abs(contrast - flat) > size).any() or (
                np.abs(contrast[~self.steady]) > size
            ).any():
                return float(self.within)
        return float(self.between)

    def error(self, c: Floats) -> tuple[float, float | None]:
        return super().error(c)[0], self._df(c[None, :])

    def joint(self, rows: Floats) -> tuple[float, float, float | None, float]:
        chi, rank = wald(rows, self.beta, self.cov)
        if rank == 0:
            return NAN, 0, NAN, NAN
        f, df = chi / rank, self._df(rows)
        return f, rank, df, float(stats.f.sf(f, rank, df)) if df > 0 else NAN


CATALOGUE = (
    Entry(
        name="Mixed model for repeated measures (MMRM)",
        question="How do the groups differ at each visit, using the data of all "
        "visits?",
        direct=(
            'ts.stat.mmrm(change, data, ["group*visit", "baseline*visit"], '
            'id="subject", time="visit", means="group")'
        ),
        in_table='.add_model("mmrm", value="change", time="visit", '
        'predictors=["group*visit", "baseline*visit"], classes=["group", "visit"], '
        'reference={"group": "Placebo"}, stats=["mean (ci)", "estimate (ci)"])',
        sas="PROC MIXED; REPEATED / TYPE=UN; MODEL / DDFM=KR; LSMEANS / DIFF CL",
        r="mmrm::mmrm(), emmeans()",
        words=(
            "repeated measures",
            "mixed model",
            "REML",
            "Kenward-Roger",
            "Satterthwaite",
            "unstructured",
            "longitudinal",
        ),
    ),
)
