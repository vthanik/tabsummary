"""What every model gives back: one shape for all kinds."""

from __future__ import annotations

import math
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, fields, replace
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy import linalg, optimize, stats

from .._errors import InputError, nearest
from ._design import (
    Coefficient,
    Design,
    Floats,
    Term,
    as_list,
    find_level,
    is_missing,
    null_space,
)
from ._input import numbers
from ._show import Rows, Several, Shown

NAN = math.nan
TESTS = ("wald", "likelihood ratio")


def _joined(parts: Sequence[Any]) -> Any:
    if len(parts) == 1:
        return parts[0]
    shown = [str(p) for p in parts if p is not None]
    return " * ".join(shown) if shown else None


class _Record(Shown):
    __slots__ = ()

    def as_dict(self) -> dict[str, Any]:
        """Every field by name, for a table."""
        return {f.name: getattr(self, f.name) for f in fields(self)}  # type: ignore[arg-type]


@dataclass(frozen=True, slots=True, repr=False)
class Row(_Record):
    """One number of a model with its error, interval and p-value.

    What does not apply is ``None``. What cannot be estimated is ``nan``.
    """

    columns: Term
    """``("SEX",)``, or both names of an interaction."""
    levels: tuple[Any, ...]
    """The level of each column. ``None`` for a number, ``"per 10"`` if asked."""
    references: tuple[Any, ...]
    """What it is compared with, or ``None``."""
    measure: str
    estimate: float
    std_error: float | None = None
    statistic: float | None = None
    df: float | None = None
    p_value: float | None = None
    conf_low: float | None = None
    conf_high: float | None = None
    conf_method: str | None = None
    at: tuple[tuple[str, Any], ...] = ()
    """Where it holds: ``(("AVISIT", "Week 8"),)``. Empty: everywhere, or over all."""

    @property
    def column(self) -> str:
        return "*".join(self.columns)

    @property
    def level(self) -> Any:
        return _joined(self.levels)

    @property
    def reference(self) -> Any:
        return _joined(self.references)

    def as_dict(self) -> dict[str, Any]:
        """Every field, with ``column``, ``level`` and ``reference`` as one value."""
        out = {f.name: getattr(self, f.name) for f in fields(self)}
        for name in ("columns", "levels", "references"):
            del out[name]
        head = {"column": self.column, "level": self.level, "reference": self.reference}
        return head | out


@dataclass(frozen=True, slots=True, repr=False)
class TestRow(_Record):
    """One test of a predictor (type 3), or of all together."""

    __test__ = False  # not for pytest

    column: str
    df: float
    df2: float | None
    """The second one, for an F test."""
    statistic: float
    p_value: float
    method: str


@dataclass(frozen=True, slots=True, repr=False)
class FitRow(_Record):
    """The model in one line. The same columns for each kind."""

    kind: str
    rows_read: int
    rows_used: int
    subjects: int
    events: int | None
    log_likelihood: float | None
    aic: float | None
    bic: float | None
    converged: bool


@dataclass(frozen=True, slots=True, repr=False)
class LevelRow(_Record):
    """One level of a category: how often it stands in the rows that were used."""

    column: str
    level: Any
    is_reference: bool
    rows: int
    events: int | None


@dataclass(frozen=True, slots=True, repr=False)
class CovarianceRow(_Record):
    """One cell of the covariance matrix between two visits."""

    group: Any
    time: Any
    time2: Any
    covariance: float
    correlation: float


class Solution:
    """The coefficients of the basis, and how to test a contrast of them."""

    test_name = "Wald chi-square, type 3"

    def __init__(self, beta: Floats, cov: Floats, df: float | None = None) -> None:
        self.beta, self.cov, self.df = beta, cov, df

    def estimate(self, c: Floats) -> float:
        return float(c @ self.beta)

    def error(self, c: Floats) -> tuple[float, float | None]:
        """Standard error and degrees of freedom of one contrast."""
        return math.sqrt(max(float(c @ self.cov @ c), 0.0)), self.df

    def joint(self, rows: Floats) -> tuple[float, float, float | None, float]:
        """Statistic, both degrees of freedom and p for several contrasts."""
        chi, rank = wald(rows, self.beta, self.cov)
        if rank == 0:
            return NAN, 0, self.df, NAN
        if self.df is None:
            return chi, rank, None, float(stats.chi2.sf(chi, rank))
        f = chi / rank
        return f, rank, self.df, float(stats.f.sf(f, rank, self.df))

    def interval(self, c: Floats, confidence: float) -> tuple[float, float]:
        """Limits of one contrast."""
        estimate = float(c @ self.beta)
        error, df = self.error(c)
        q = quantile(confidence, df)
        return estimate - q * error, estimate + q * error


Maximise = Callable[[Floats, Floats], tuple[Floats, float]]
"""From a start and allowed directions (columns) to the best point: the
coefficients and the log likelihood."""


class Likelihood(Solution):
    """A model fitted by maximum likelihood.

    It can be fitted again under a hypothesis, for likelihood ratio tests and profile
    limits.
    """

    def __init__(
        self,
        beta: Floats,
        cov: Floats,
        loglik: float,
        maximise: Maximise,
        scale: float = 1.0,
    ) -> None:
        super().__init__(beta, cov)
        self.loglik, self.maximise, self.scale = loglik, maximise, scale

    def ratio_test(self, rows: Floats) -> tuple[float, float, float]:
        """Chi-square, degrees of freedom and p of the hypothesis ``rows @ b = 0``."""
        rank = int(np.linalg.matrix_rank(rows)) if rows.size else 0
        if rank == 0:
            return NAN, 0, NAN
        free = null_space(rows)
        _, below = self.maximise(np.zeros(len(self.beta)), free)
        chi = max(2 * (self.loglik - below) / self.scale, 0.0)
        return chi, rank, float(stats.chi2.sf(chi, rank))

    def profile(self, c: Floats, confidence: float) -> tuple[float, float]:
        """Limits where the likelihood, best over all others, has fallen enough."""
        q = float(stats.chi2.ppf(confidence, 1))
        error, _ = self.error(c)
        estimate = float(c @ self.beta)
        direction = c / float(c @ c)
        free = null_space(c[None, :])

        def drop(x: float) -> float:
            _, below = self.maximise(x * direction, free)
            return 2 * (self.loglik - below) / self.scale - q

        out = []
        for sign in (-1.0, 1.0):
            near, far = estimate, estimate + sign * quantile(confidence, None) * error
            step = abs(far - near)
            for _ in range(25):
                if drop(far) > 0:
                    out.append(float(optimize.brentq(drop, near, far, xtol=1e-10)))
                    break
                near, far, step = far, far + sign * step, 2 * step
            else:
                out.append(sign * math.inf)
        return out[0], out[1]


def newton(
    start: Floats,
    free: Floats,
    value: Callable[[Floats], float],
    slopes: Callable[[Floats], tuple[Floats, Floats]],
    steps: int = 60,
    longest: float = 20.0,
) -> tuple[Floats, float, bool]:
    """The highest point of a smooth curve, along the columns of ``free``.

    ``slopes`` gives the gradient and the information (minus the curvature).
    Returns the point, the value there, and whether it converged.
    """
    b, best = start, value(start)
    if free.shape[1] == 0:
        return b, best, True
    gradient, information = slopes(b)
    for _ in range(steps):
        g = free.T @ gradient
        h = free.T @ information @ free
        move = np.linalg.lstsq(h, g, rcond=1e-14)[0]
        size = float(np.linalg.norm(move))
        if size > longest:
            move = move * longest / size
        gain = float(g @ move)
        step = 1.0
        while True:
            there = b + step * (free @ move)
            now = value(there)
            if step < 1e-6 or now >= best - 1e-10 * (1 + abs(best)):
                gradient, information = slopes(there)
                # As steep on the other side: the next step would only go back.
                if step < 1e-6 or gradient @ (free @ move) >= -0.5 * gain:
                    break
            step /= 2
        b, best = there, now
        if abs(gain) < 1e-16 * (1 + abs(best)) or size < 1e-11 * (
            1 + float(np.linalg.norm(b))
        ):
            return b, best, True
    return b, best, abs(gain) < 1e-8


def quantile(confidence: float, df: float | None) -> float:
    if df is None:
        return float(stats.norm.ppf((1 + confidence) / 2))
    return float(stats.t.ppf((1 + confidence) / 2, df))


def two_sided(statistic: float, df: float | None) -> float:
    if df is None:
        return float(2 * stats.norm.sf(abs(statistic)))
    return float(2 * stats.t.sf(abs(statistic), df))


def wald(rows: Floats, beta: Floats, cov: Floats) -> tuple[float, int]:
    """The quadratic form of several contrasts, and how many are independent."""
    if rows.size == 0:
        return NAN, 0
    if not np.isfinite(cov).all():
        return NAN, int(np.linalg.matrix_rank(rows))
    value = rows @ beta
    middle = rows @ cov @ rows.T
    size = np.sqrt(np.clip(np.diag(middle), 1e-300, None))
    w, v = linalg.eigh(middle / np.outer(size, size))
    good = w > 1e-10 * max(float(w[-1]), 1e-300)
    z = (v.T @ (value / size))[good]
    if not np.isfinite(size).all() or float(np.diag(middle).max()) <= 0:
        return NAN, int(np.linalg.matrix_rank(rows))
    return float((z**2 / w[good]).sum()), int(good.sum())


class More(Mapping[str, Any]):
    """Numbers by name, read as a dictionary.

    Those in ``later`` take time. Each is calculated when somebody first asks for it.
    """

    def __init__(
        self, known: Mapping[str, Any], later: Mapping[str, Callable[[], Any]]
    ) -> None:
        self._known, self._later = {**known}, {**later}

    def __getitem__(self, name: str) -> Any:
        if name not in self._known and name in self._later:
            self._known[name] = self._later[name]()
        return self._known[name]

    def __iter__(self) -> Iterator[str]:
        return iter({**self._known, **self._later})

    def __len__(self) -> int:
        return len({**self._known, **self._later})

    def __repr__(self) -> str:
        return repr(dict(self))


@dataclass(frozen=True)
class Scale:
    """How the numbers of a kind of model are called, and shown."""

    difference: str
    """``"difference"``, ``"log odds ratio"``."""
    slope: str
    mean: str
    ratio: str | None = None
    """``"odds ratio"``, or ``None`` if there is no ratio."""
    back: Callable[[float], float] | None = None
    """From the scale of the model to a percent or a rate."""
    slope_of_back: Callable[[float], float] | None = None
    sign: float = 1.0

    def measure(self, c: Coefficient, numbers: int) -> str:
        name = self.difference if len(c.columns) > numbers else self.slope
        if numbers > 1 and self.ratio is None:
            name = "slope of the product"
        if c.differences > 1 or (c.differences == 1 and numbers):
            if self.ratio:
                return f"difference of {_plural(name)}"
            return f"difference of {_plural(self.slope if numbers else name)}"
        return self.slope if numbers and self.ratio is None else name

    def ratio_measure(self, c: Coefficient, numbers: int) -> str:
        assert self.ratio is not None
        if c.differences > 1 or (c.differences == 1 and numbers):
            return f"ratio of {_plural(self.ratio)}"
        return self.ratio


def _plural(name: str) -> str:
    return name if name.endswith("s") else name + "s"


LINEAR = Scale("difference", "slope", "adjusted mean")
LOGARITHMS = Scale(
    "difference of logarithms", "slope of the logarithms", "adjusted geometric mean",
    "mean ratio", math.exp, math.exp,
)  # fmt: skip
"""A linear model of the logarithms, shown as ratios of geometric means."""


@dataclass(frozen=True, repr=False)
class Fit(Shown):
    """A fitted model. Every kind of model has the same parts."""

    kind: str
    method: str
    """One sentence for the note under a table."""
    confidence: float
    estimates: tuple[Row, ...]
    ratios: tuple[Row, ...] | None
    """The estimates as odds ratios, rate ratios or hazard ratios."""
    tests: tuple[TestRow, ...]
    """One test for each predictor, type 3 as in SAS."""
    overall_test: TestRow | None
    """All predictors together."""
    fit: FitRow
    levels: tuple[LevelRow, ...] = ()
    covariance: tuple[CovarianceRow, ...] | None = None
    means: tuple[Row, ...] | None = None
    """Adjusted means, if asked with ``means=``."""
    differences: tuple[Row, ...] | None = None
    """Differences of the adjusted means (or ratios), each pair of levels."""
    notes: tuple[str, ...] = ()
    """What the reader should know, in sentences."""
    more: Mapping[str, Any] = field(default_factory=dict, repr=False)
    """Other numbers of this kind, by name."""
    _design: Design | None = field(default=None, repr=False, compare=False)
    _solution: Solution | None = field(default=None, repr=False, compare=False)
    _scale: Scale = field(default=LINEAR, repr=False, compare=False)
    _time: str | None = field(default=None, repr=False, compare=False)
    _weights: str = field(default="equal", repr=False, compare=False)
    _predict: Callable[[Mapping[str, Any]], list[Row]] | None = field(
        default=None, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        for part in fields(self):
            value = getattr(self, part.name)
            if type(value) is tuple and part.name != "notes":
                object.__setattr__(self, part.name, Rows(value))  # frozen

    # ---- numbers that you ask for later ---------------------------------------

    def adjusted_means(self, of: str, *, weights: str | None = None) -> tuple[Row, ...]:
        """The adjusted mean of each level (LSMEANS).

        ``of="TRT01A"``, or ``"TRT01A*SEX"`` for each combination. Of an MMRM you
        get them at each visit, and over all visits. ``weights="observed"`` is the
        OM option of SAS.
        """
        design, solution = self._parts("adjusted means")
        self._need_means()
        names = self._categories(of)
        rows = []
        for at in self._times(names):
            for cell in self._cells(names):
                c = design.to_basis(self._mean(names, cell, at, weights))
                levels = tuple(
                    design.levels[f][i] for f, i in zip(names, cell, strict=True)
                )
                none = (None,) * len(names)
                row = estimate_row(
                    solution,
                    c,
                    names,
                    levels,
                    none,
                    self._scale.mean,
                    self.confidence,
                    self._at(at),
                )
                rows.append(self._shown_mean(row))
        return Rows(rows)

    def compare_means(
        self,
        of: str,
        *,
        reference: Any = None,
        weights: str | None = None,
    ) -> tuple[Row, ...]:
        """Differences between adjusted means, the level minus the reference.

        Without ``reference=`` every pair: the later level minus the earlier one,
        and each level minus the reference of the model.
        """
        design, solution = self._parts("adjusted means")
        names = self._categories(of)
        cells = self._cells(names)
        if reference is None:
            home = tuple(design.reference[f] for f in names)
            order = [home, *[c for c in cells if c != home]]
            pairs = [(b, a) for i, a in enumerate(order) for b in order[i + 1 :]]
        else:
            wanted = reference if isinstance(reference, tuple) else (reference,)
            if len(wanted) != len(names):
                raise InputError(
                    f"reference= needs one level for each of {', '.join(names)}."
                )
            home = tuple(
                find_level(v, design.levels[f], f, "reference=")
                for f, v in zip(names, wanted, strict=True)
            )
            pairs = [(c, home) for c in cells if c != home]
        rows = []
        for at in self._times(names):
            mean = {c: self._mean(names, c, at, weights) for c in cells}
            for one, other in pairs:
                c = design.to_basis(mean[one] - mean[other])
                row = estimate_row(
                    solution,
                    c,
                    names,
                    tuple(design.levels[f][i] for f, i in zip(names, one, strict=True)),
                    tuple(
                        design.levels[f][i] for f, i in zip(names, other, strict=True)
                    ),
                    self._scale.difference,
                    self.confidence,
                    self._at(at),
                )
                rows.append(self._shown_ratio(row))
        return Rows(rows)

    def contrast(
        self,
        weights: Mapping[Any, float],
        of: str,
        *,
        label: str = "contrast",
        average: str | None = None,
    ) -> tuple[Row, ...]:
        """Your own sum of adjusted means (ESTIMATE, LSMESTIMATE).

        ``fit.contrast({"High": 0.5, "Low": 0.5, "Placebo": -1}, of="TRT01A")`` is
        both doses together minus placebo. For two columns the key is a pair:
        ``{("High", "Week 24"): 1, ("High", "Week 8"): -1}`` with
        ``of="TRT01A*AVISIT"``. ``average=`` is ``weights=`` of the means.
        """
        design, solution = self._parts("contrasts")
        names = self._categories(of)
        chosen = {}
        for key, w in weights.items():
            parts = key if isinstance(key, tuple) and len(names) > 1 else (key,)
            if len(parts) != len(names):
                raise InputError(f"{key!r} needs one level for each of {names}.")
            cell = tuple(
                find_level(v, design.levels[f], f, "contrast")
                for f, v in zip(names, parts, strict=True)
            )
            chosen[cell] = float(w)
        if not chosen:
            raise InputError("A contrast needs weights: {'High': 1, 'Placebo': -1}.")
        if abs(sum(chosen.values())) > 1e-12:
            self._need_means()
        rows = []
        for at in self._times(names):
            total = np.zeros(design.width)
            for cell, w in chosen.items():
                total = total + w * self._mean(names, cell, at, average)
            c = design.to_basis(total)
            rows.append(
                self._shown_ratio(
                    estimate_row(
                        solution,
                        c,
                        names,
                        (label, *[None] * (len(names) - 1)),
                        (None,) * len(names),
                        self._scale.difference,
                        self.confidence,
                        self._at(at),
                    ),
                    ratio=abs(sum(chosen.values())) < 1e-12,
                )
            )
        return Rows(rows)

    def predict(self, data: Mapping[str, Any]) -> list[Row]:
        """What the model expects for new rows, with its interval.

        ``fit.predict({"TRT01A": ["High"], "AGE": [70]})``. Percents, rates and
        means are on the scale of the outcome. A row with a missing value gives
        ``nan``.
        """
        if self._predict is not None:
            return Several(self._predict(data))
        design, solution = self._parts("predictions")
        if design.groups is not None:
            raise InputError(
                "This model has no level of its own to predict, only ratios. "
                "Use ts.stat.kaplan_meier for the proportion without the event."
            )
        full, ok = design.rows(data)
        inside = design.all_to_basis(full)
        rows = []
        for c, fine in zip(inside, ok, strict=True):
            good = fine and len(c) > 0 and not np.isnan(c).any()
            row = estimate_row(
                solution,
                c if good else None,
                (),
                (),
                (),
                self._scale.mean.replace("adjusted ", "expected "),
                self.confidence,
                (),
            )
            rows.append(self._shown_mean(row))
        return Several(rows)

    # ---- helpers --------------------------------------------------------------

    def _parts(self, what: str) -> tuple[Design, Solution]:
        if self._design is None or self._solution is None:
            raise InputError(f"A model of kind {self.kind!r} has no {what}.")
        return self._design, self._solution

    def _need_means(self) -> None:
        if not self._scale.mean:
            raise InputError(
                f"A model of kind {self.kind!r} has no adjusted means, only "
                "ratios. Use compare_means()."
            )

    def _categories(self, of: str) -> Term:
        design, _ = self._parts("adjusted means")
        names = tuple(p.strip() for p in str(of).split("*"))
        used = {c for t in design.terms for c in t}
        for name in names:
            if name in design.levels and name in used:
                continue
            if name in used:
                raise InputError(
                    f"{name} is a number. Adjusted means are for categories. If it "
                    "is a category, name it in reference=."
                )
            raise InputError(
                f"means= names {name!r}, which is not in the model. "
                f"{nearest(name, design.levels, 'The categories are')}"
            )
        return names

    def _cells(self, names: Term) -> list[tuple[int, ...]]:
        design, _ = self._parts("adjusted means")
        return [
            tuple(int(i) for i in cell)
            for cell in np.ndindex(*(len(design.levels[f]) for f in names))
        ]

    def _times(self, names: Term) -> list[int | None]:
        design, _ = self._parts("adjusted means")
        time = self._time
        if time is None or time in names or time not in design.levels:
            return [None]
        if not any(time in t for t in design.terms) or len(design.levels[time]) == 1:
            return [None]
        return [*range(len(design.levels[time])), None]

    def _at(self, at: int | None) -> tuple[tuple[str, Any], ...]:
        if at is None:
            return ()
        assert self._design is not None and self._time is not None
        return ((self._time, self._design.levels[self._time][at]),)

    def _mean(
        self, names: Term, cell: tuple[int, ...], at: int | None, weights: str | None
    ) -> Floats:
        assert self._design is not None
        fixed = dict(zip(names, cell, strict=True))
        if at is not None:
            assert self._time is not None
            fixed[self._time] = at
        return self._design.mean(fixed, weights or self._weights)

    def _shown_mean(self, row: Row) -> Row:
        back, slope = self._scale.back, self._scale.slope_of_back
        if back is None or slope is None:
            return row
        x = row.estimate
        assert row.std_error is not None and row.conf_low is not None
        assert row.conf_high is not None
        return Row(
            row.columns,
            row.levels,
            row.references,
            row.measure,
            back(x),
            abs(slope(x)) * row.std_error,
            conf_low=back(row.conf_low),
            conf_high=back(row.conf_high),
            conf_method=row.conf_method,
            at=row.at,
        )

    def _shown_ratio(self, row: Row, ratio: bool = True) -> Row:
        if self._scale.ratio is None or not ratio:
            return row
        return as_ratio(row, self._scale.ratio)


def as_ratio(row: Row, measure: str) -> Row:
    """The same row, as a ratio. It has no standard error of its own."""
    assert row.conf_low is not None and row.conf_high is not None
    return Row(
        row.columns,
        row.levels,
        row.references,
        measure,
        _exp(row.estimate),
        None,
        row.statistic,
        row.df,
        row.p_value,
        _exp(row.conf_low),
        _exp(row.conf_high),
        row.conf_method,
        row.at,
    )


def _exp(x: float) -> float:
    return math.exp(x) if x < 700 else math.inf if x == x else NAN


def estimate_row(
    solution: Solution,
    c: Floats | None,
    columns: Term,
    levels: tuple[Any, ...],
    references: tuple[Any, ...],
    measure: str,
    confidence: float,
    at: tuple[tuple[str, Any], ...],
    limits: tuple[float, float] | None = None,
    conf_method: str | None = None,
) -> Row:
    """One contrast as a row. ``c=None``: it cannot be estimated."""
    estimate = error = low = high = statistic = p = NAN
    df: float | None = solution.df
    if c is not None:
        estimate = solution.estimate(c)
        error, df = solution.error(c)
        if df is not None and not df > 0:
            error = NAN
        if error > 0:
            statistic = estimate / error
            p = two_sided(statistic, df)
            low, high = limits or solution.interval(c, confidence)
        else:
            error = NAN
    return Row(
        columns,
        levels,
        references,
        measure,
        estimate,
        error,
        statistic,
        df,
        p,
        low,
        high,
        conf_method or ("Wald" if solution.df is None else "t"),
        at,
    )


def coefficient_rows(
    design: Design,
    solution: Solution,
    scale: Scale,
    confidence: float,
    *,
    intercept: bool = True,
    limits: Callable[[Floats], tuple[float, float]] | None = None,
    conf_method: str | None = None,
) -> tuple[tuple[Row, ...], tuple[Row, ...] | None]:
    """The estimates, and the same as ratios."""
    rows: list[Row] = []
    ratios: list[Row] = []
    if intercept:
        c = design.to_basis(design.intercept())
        rows.append(
            estimate_row(
                solution,
                c,
                ("intercept",),
                (None,),
                (None,),
                "intercept",
                confidence,
                (),
                limits(c) if limits and c is not None else None,
                conf_method,
            )
        )
    for item in design.coefficients():
        c = design.to_basis(item.contrast)
        numbers = len(design.numerics(item.columns))
        row = estimate_row(
            solution,
            c,
            item.columns,
            item.levels,
            item.references,
            scale.measure(item, numbers),
            confidence,
            item.at,
            limits(c) if limits and c is not None else None,
            conf_method,
        )
        rows.append(row)
        if scale.ratio is not None:
            ratios.append(as_ratio(row, scale.ratio_measure(item, numbers)))
    return tuple(rows), tuple(ratios) if scale.ratio is not None else None


def term_tests(
    design: Design, solution: Solution, test: str = "wald"
) -> tuple[TestRow, ...]:
    """The type 3 test of each term."""
    out = []
    for term in design.terms:
        if test == "likelihood ratio":
            assert isinstance(solution, Likelihood)
            chi, rank, p = solution.ratio_test(design.type3(term))
            name = "Likelihood ratio chi-square, type 3"
            out.append(TestRow("*".join(term), rank, None, chi, p, name))
            continue
        statistic, df, df2, p = solution.joint(design.type3(term))
        out.append(TestRow("*".join(term), df, df2, statistic, p, solution.test_name))
    return tuple(out)


def level_rows(design: Design, events: Floats | None = None) -> tuple[LevelRow, ...]:
    """How many rows, and events, each level has."""
    out = []
    for name, levels in design.levels.items():
        rows = np.bincount(design.codes[name], minlength=len(levels))
        with_event = (
            None
            if events is None
            else np.bincount(design.codes[name], events, minlength=len(levels))
        )
        for i, level in enumerate(levels):
            out.append(
                LevelRow(
                    name,
                    level,
                    i == design.reference[name],
                    int(rows[i]),
                    None if with_event is None else round(float(with_event[i])),
                )
            )
    return tuple(out)


def limits_name(ci: str) -> str:
    """For the middle of a sentence."""
    how = "profile likelihood" if ci == "profile" else "Wald"
    return f"{how} confidence limits"


def no_reference(row: LevelRow) -> str:
    """What follows if this level has no event, or only events."""
    if not row.is_reference:
        return ""
    return (
        f" It is the reference, so no effect of {row.column} is estimable. "
        "Name another one in reference=."
    )


def subject_count(id_: Any, design: Design, data: Mapping[str, Any]) -> int:
    """Different subjects in the rows that were used."""
    return design.n if id_ is None else len(set(subjects(id_, design, data)))


def subjects(id_: Any, design: Design, data: Mapping[str, Any]) -> list[Any]:
    """The subject of each row that was used. ``id_`` is a variable, or its name."""
    if isinstance(id_, str):
        if id_ not in data:
            raise InputError(
                f"id= names {id_!r}, which is not a variable. "
                f"{nearest(id_, data, 'The variables are')}"
            )
        id_ = data[id_]
    values = as_list(id_, "id")
    if len(values) != len(design.used):
        raise InputError(f"id= has {len(values)} values, not {len(design.used)}.")
    kept = [v for v, u in zip(values, design.used, strict=True) if u]
    if any(is_missing(v) for v in kept):
        raise InputError("id= has a missing value. Every row needs its subject.")
    return kept


def outcome(value: Any, name: str = "the outcome") -> Floats:
    """The outcome as numbers, missing ones as ``nan``."""
    out = numbers(value, name, keep_missing=True)
    if np.isinf(out).any():
        raise InputError(f"{name} holds a number that is not finite.")
    return out


# ---- when a number has no finite value ----------------------------------------


def flat_direction(design: Design) -> Floats:
    """The direction of the intercept, in the basis: a model without predictors."""
    ones = design.x.T @ np.ones(len(design.x)) / max(len(design.x), 1)
    return np.asarray(ones[:, None], dtype=np.float64)


def undecided(sides: Floats, fixed: NDArray[np.bool_] | None = None) -> Any:
    """Rows whose outcome no combination of the predictors tells exactly.

    A linear program looks for a direction with ``sides @ direction >= 0`` for all
    rows (and ``= 0`` for the ``fixed`` ones), as far from 0 as possible (Albert and
    Anderson 1984; Konis 2007). Along it the likelihood rises for ever. Rows on the
    line stay, and what they say about the other coefficients is finite.
    """
    flag = np.zeros(len(sides), dtype=bool) if fixed is None else fixed
    rows, back = np.unique(
        np.column_stack([sides.round(12), flag]), axis=0, return_inverse=True
    )
    rows, flag = rows[:, :-1], rows[:, -1] > 0
    keep = np.ones(len(rows), dtype=bool)
    while (keep & ~flag).any():
        a, still = rows[keep & ~flag], rows[flag]
        found = optimize.linprog(
            -a.sum(0),
            A_ub=-a,
            b_ub=np.zeros(len(a)),
            A_eq=still if len(still) else None,
            b_eq=np.zeros(len(still)) if len(still) else None,
            bounds=(-1, 1),
            method="highs",
        )
        if found.x is None:
            break
        decided = a @ found.x > 1e-6
        if not decided.any():
            break
        keep[np.flatnonzero(keep & ~flag)[decided]] = False
    return keep[np.asarray(back).ravel()]


def not_estimable(design: Design, shown: Design) -> str:
    """The coefficients that only the whole data could name, as text."""
    lost = []
    for item in design.coefficients():
        if (
            design.to_basis(item.contrast) is not None
            and shown.to_basis(item.contrast) is None
        ):
            parts = [
                c if v is None or str(v).startswith("per ") else f"{c} {v!r}"
                for c, v in zip(item.columns, item.levels, strict=True)
            ]
            lost.append(" and ".join(parts))
    return "; ".join(lost[:4]) + ("; ..." if len(lost) > 4 else "")


def wald_tests_on_part(
    design: Design,
    shown: Design,
    solution: Likelihood,
    maximise: Maximise,
    loglik: float,
    tests: tuple[TestRow, ...],
    test: str,
) -> tuple[TestRow, ...]:
    """Tests of the terms if some coefficients could not be estimated.

    A Wald test asks the question of all rows, and has no value where a coefficient in
    it has none. The likelihood ratio test has one, from all rows.
    """
    if test == "likelihood ratio":
        start, free = np.zeros(design.rank), np.eye(design.rank)
        whole = Likelihood(start, free, loglik, maximise, solution.scale)
        return term_tests(design, whole, test)
    out = []
    for term, row in zip(design.terms, tests, strict=True):
        asked = design.type3(term)
        df = len(asked)
        if design.columns is None and df:
            full = np.array([design.from_basis(r) for r in asked])
            asked = shown.all_to_basis(full)
            lost = not asked.size or bool(np.isnan(asked).any())
        else:
            lost = bool(shown.runs_away(asked).any())
        if df and not lost:
            chi, _, _, p = solution.joint(asked)
            row = replace(row, df=df, statistic=chi, p_value=p)
        out.append(TestRow(row.column, df, None, NAN, NAN, row.method) if lost else row)
    return tuple(out)


def with_means(fit: Fit, means: str | None) -> Fit:
    """The same fit with its adjusted means and all differences."""
    if means is None:
        return fit
    return replace(
        fit,
        means=fit.adjusted_means(means) if fit._scale.mean else None,
        differences=fit.compare_means(means),
    )
