"""From columns to a model matrix, and from a question to a contrast.

The matrix has one column for every level (as PROC GLM does), so nothing is
glued to a name and nothing depends on a coding. Every number that is shown is a
contrast ``l`` of these columns. It can be estimated only if ``l`` lies in the row
space of the matrix. If not, the answer is ``nan``. The fits use an orthogonal
basis of the matrix, so a covariate such as the year 2024 does no harm.

Type 3 contrasts follow SAS/STAT, "The Four Types of Estimable Functions".
"""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from functools import cached_property
from itertools import combinations, product
from typing import Any

import numpy as np
from numpy.typing import NDArray

from .._errors import InputError, nearest, one_of
from ._answer import AS_NUMBER
from ._input import without_sas_zeros

Floats = NDArray[np.float64]
Ints = NDArray[np.intp]
Term = tuple[str, ...]

WEIGHTS = ("equal", "observed")
_RANK = 1e-9
_ESTIMABLE = 1e-7


def as_list(values: Any, name: str) -> list[Any]:
    """The values of one variable, whatever kind of variable it is."""
    if hasattr(values, "to_list"):
        out = values.to_list()
    elif hasattr(values, "tolist"):
        out = values.tolist()
    else:
        out = values
    if isinstance(out, str | bytes) or not isinstance(out, Iterable):
        raise InputError(f"{name} needs a variable of values, not {values!r}.")
    return list(out)


def by_column(data: Any) -> dict[str, Any]:
    """The variables by name, from a dict or any kind of data frame."""
    names = data.columns if hasattr(data, "columns") else data
    if not isinstance(data, Mapping) and not hasattr(data, "columns"):
        raise InputError("Give the variables by name: {'age': [...], 'sex': [...]}.")
    return {str(name): data[name] for name in names}


def is_missing(value: Any) -> bool:
    if value is None or type(value).__name__ in ("NAType", "NaTType"):
        return True
    if isinstance(value, str):
        return not value.strip()
    return isinstance(value, float | np.floating | Decimal) and math.isnan(value)


def _is_number(value: Any) -> bool:
    return isinstance(
        value, int | float | np.integer | np.floating | Decimal
    ) and not isinstance(value, bool)


def find_level(value: Any, levels: Sequence[Any], name: str, where: str) -> int:
    """The place of ``value`` in ``levels``; ``701`` and ``"701"`` are the same."""
    for i, level in enumerate(levels):
        if value == level or str(value) == str(level):
            return i
    raise InputError(
        f"{where}: {name} has no level {value!r}. "
        f"{nearest(value, levels, 'Its levels are')}"
    )


def parse_terms(predictors: Iterable[str], known: Iterable[str]) -> tuple[Term, ...]:
    """``"a*b"`` is a, b and their interaction. ``"a:b"`` is the interaction only."""
    if isinstance(predictors, str):
        predictors = [predictors]
    names = list(known)
    terms: list[Term] = []
    for text in predictors:
        parts = [p.strip() for p in str(text).replace(":", "*").split("*")]
        if "*" in text and ":" in text:
            raise InputError(f"Write '*' or ':' in {text!r}, not both.")
        if text in names:
            parts = [text]
        for part in parts:
            if part not in names:
                raise InputError(
                    f"The predictor {part!r} is not among the variables. "
                    f"{nearest(part, names, 'The variables are')}"
                )
        if len(set(parts)) < len(parts):
            raise InputError(
                f"{text!r} names a variable twice. For a curve, make a variable with "
                "the square and add it to predictors=."
            )
        sizes = [len(parts)] if ":" in text and text not in names else None
        for size in sizes or range(1, len(parts) + 1):
            for term in combinations(parts, size):
                if not any(set(term) == set(t) for t in terms):
                    terms.append(term)
    return tuple(terms)


@dataclass(frozen=True)
class Coefficient:
    """What one coefficient of the model means."""

    columns: Term
    levels: tuple[Any, ...]
    """The level, ``"per 10"`` for a number, or ``None`` for a number per 1."""
    references: tuple[Any, ...]
    """What a level is compared with. ``None`` where nothing is compared."""
    at: tuple[tuple[str, Any], ...]
    """Where it holds, if the model has an interaction."""
    contrast: Floats
    differences: int
    """How many of the columns are compared: 2 is a difference of differences."""


@dataclass(frozen=True)
class Design:
    """The model matrix with its meaning."""

    terms: tuple[Term, ...]
    levels: dict[str, tuple[Any, ...]]
    """The levels of each category, in order."""
    reference: dict[str, int]
    per: dict[str, float]
    codes: dict[str, Ints]
    values: dict[str, Floats]
    """The numbers, divided by ``scale``."""
    scale: dict[str, float]
    rows_read: int
    used: NDArray[np.bool_]
    """Which of the rows that were read are complete."""
    notes: tuple[str, ...] = ()
    keep: NDArray[np.bool_] | None = None
    """Only these of the used rows teach something (see separation)."""
    groups: Ints | None = None
    """Strata with an own level each, which is not estimated (Cox)."""
    lead: int = 0
    """So many coefficients of the fit stand before those of the predictors: the
    cuts of an ordered answer."""
    columns: tuple[int, ...] | None = None
    """Fit these columns of the matrix, not the basis (Cox)."""
    away: Floats | None = None
    """Directions (columns) of the coefficients of the fit in which the likelihood
    rises for ever. A contrast that touches one has no finite value."""
    named: frozenset[str] = frozenset()
    """The categories whose reference the user named."""

    # ---- the matrix ----------------------------------------------------------

    @property
    def n(self) -> int:
        return int(self.used.sum())

    def factors(self, term: Term) -> list[str]:
        return [c for c in term if c in self.levels]

    def numerics(self, term: Term) -> list[str]:
        return [c for c in term if c not in self.levels]

    def shape(self, term: Term) -> tuple[int, ...]:
        return tuple(len(self.levels[f]) for f in self.factors(term))

    @cached_property
    def places(self) -> dict[Term, slice]:
        """The columns of each term. The intercept is column 0."""
        out, start = {}, 1
        for term in self.terms:
            size = math.prod(self.shape(term))
            out[term] = slice(start, start + size)
            start += size
        return out

    @property
    def width(self) -> int:
        return 1 + sum(math.prod(self.shape(t)) for t in self.terms)

    def _matrix(
        self, codes: Mapping[str, Ints], values: Mapping[str, Floats], n: int
    ) -> Floats:
        out = np.zeros((n, self.width))
        out[:, 0] = 1.0
        for term, place in self.places.items():
            x = np.ones(n)
            for name in self.numerics(term):
                x = x * values[name]
            factors = self.factors(term)
            cell = np.zeros(n, dtype=np.intp)
            if factors:
                cell = np.ravel_multi_index(
                    tuple(codes[f] for f in factors), self.shape(term)
                ).astype(np.intp)
            out[np.arange(n), place.start + cell] = x
        return out

    @cached_property
    def full(self) -> Floats:
        return self._matrix(self.codes, self.values, self.n)

    @cached_property
    def _basis(self) -> tuple[Floats, Floats, Floats]:
        full = self.full if self.keep is None else self.full[self.keep]
        size = float(np.sqrt((full**2).sum(0).max())) if len(full) else 1.0
        if self.groups is not None:
            groups = self.groups if self.keep is None else self.groups[self.keep]
            counts = np.bincount(groups)
            sums = np.zeros((len(counts), full.shape[1]))
            np.add.at(sums, groups, full)
            full = full - (sums / np.maximum(counts, 1)[:, None])[groups]
        u, s, vt = np.linalg.svd(full, full_matrices=False)
        rank = int((s > _RANK * size).sum())
        root = math.sqrt(max(len(full), 1))
        return u[:, :rank] * root, s[:rank] / root, vt[:rank]

    def let_go(self) -> None:
        """Give back the memory of the matrices. They are made again if needed."""
        for name in ("full", "_basis"):
            vars(self).pop(name, None)

    @property
    def x(self) -> Floats:
        """The orthogonal basis that the fits use, one row per row that is kept."""
        return self._basis[0]

    @property
    def rank(self) -> int:
        return int(self.x.shape[1])

    def to_basis(self, contrast: Floats) -> Floats | None:
        """The contrast for the coefficients of ``x``. ``None``: not estimable."""
        _, s, vt = self._basis
        inside = vt @ contrast
        rest = contrast - inside @ vt
        if np.linalg.norm(rest) > _ESTIMABLE * max(1.0, np.linalg.norm(contrast)):
            return None
        if self.columns is None:
            out = self._led(inside / s)
        else:
            out = np.asarray(contrast[list(self.columns)], dtype=np.float64)
        return None if self.runs_away(out[None, :])[0] else out

    def runs_away(self, rows: Floats) -> NDArray[np.bool_]:
        """Which contrasts of the coefficients of the fit have no finite value."""
        if self.away is None:
            return np.zeros(len(rows), dtype=bool)
        if self.columns is None:
            size = np.linalg.norm(rows, axis=1)[:, None]
        else:
            # Against the size of each summand, because columns can have any unit.
            # What only rounding put into a contrast is no part of it.
            top = np.abs(rows).max(1, initial=0.0)[:, None]
            rows = np.where(np.abs(rows) > 1e-10 * top, rows, 0.0)
            size = np.abs(rows) @ np.abs(self.away)
        return np.asarray((np.abs(rows @ self.away) > 1e-6 * size).any(axis=1))

    def _led(self, rows: Floats) -> Floats:
        room = np.zeros((*rows.shape[:-1], self.lead))
        return np.concatenate([room, rows], axis=-1)

    def all_to_basis(self, contrasts: Floats) -> Floats:
        """Several contrasts at once. The ones not estimable become ``nan``."""
        _, s, vt = self._basis
        inside = contrasts @ vt.T
        rest = np.linalg.norm(contrasts - inside @ vt, axis=1)
        size = np.maximum(1.0, np.linalg.norm(contrasts, axis=1))
        out = inside / s
        out = self._led(out)
        out[(rest > _ESTIMABLE * size) | self.runs_away(out)] = np.nan
        return out

    def with_(self, **changes: Any) -> Design:
        return replace(self, **changes)

    def independent(self) -> tuple[list[int], Floats]:
        """Columns of the matrix that say everything, and no more.

        As SAS takes them: the reference levels go first. With the matrix in its own
        units.
        """
        size = np.ones(self.width)
        late = np.zeros(self.width, dtype=bool)
        for term, place in self.places.items():
            size[place] = math.prod(self.scale[c] for c in self.numerics(term))
            factors = self.factors(term)
            if factors:
                away = [1.0 - self._unit(f, self.reference[f]) for f in factors]
                late[place] = self._outer(away) == 0
        x = self.full * size
        if self.groups is not None:
            counts = np.bincount(self.groups)
            sums = np.zeros((len(counts), self.width))
            np.add.at(sums, self.groups, x)
            x = x - (sums / np.maximum(counts, 1)[:, None])[self.groups]
        kept: list[int] = []
        basis = np.zeros((len(x), 0))
        norms = np.maximum(np.linalg.norm(self.full * size, axis=0), 1e-300)
        for j in np.argsort(late, kind="stable"):
            rest = x[:, j] / norms[j]
            for _ in range(2):
                rest = rest - basis @ (basis.T @ rest)
            left = float(np.linalg.norm(rest))
            if left > _RANK * 10:
                kept.append(int(j))
                basis = np.column_stack([basis, rest / left])
        return kept, x

    # ---- contrasts -----------------------------------------------------------

    def _outer(self, vectors: Sequence[Floats]) -> Floats:
        out = np.ones(1)
        for v in vectors:
            out = np.multiply.outer(out, v).ravel()
        return out

    def _unit(self, name: str, level: int) -> Floats:
        out = np.zeros(len(self.levels[name]))
        out[level] = 1.0
        return out

    def intercept(self) -> Floats:
        """The value where every category is at its reference and every number 0."""
        out = np.zeros(self.width)
        out[0] = 1.0
        for term, place in self.places.items():
            if not self.numerics(term):
                parts = [self._unit(f, self.reference[f]) for f in term]
                out[place] = self._outer(parts)
        return out

    def coefficients(self) -> list[Coefficient]:
        """Every coefficient, each level against the reference."""
        return [c for term in self.terms for c in self._of_term(term)]

    def _of_term(self, term: Term) -> list[Coefficient]:
        factors, numerics = self.factors(term), self.numerics(term)
        have = [set(t) for t in self.terms]
        # A column is compared with its reference if the model also has the term
        # without it. If not, each of its levels has a number of its own.
        compared = {f: (rest := set(term) - {f}) in have or not rest for f in factors}
        alone = bool(factors) and not numerics and not any(compared.values())
        choices: list[list[int | None]] = []
        for name in term:
            if name in numerics:
                choices.append([None])
                continue
            every: list[int | None] = list(range(len(self.levels[name])))
            if compared[name]:
                every.remove(self.reference[name])
            choices.append(every)
        around = sorted(
            {f for t in self.terms if set(term) < set(t) for f in self.factors(t)}
            - set(term),
            key=list(self.levels).index,
        )
        # A number that takes part in a larger term is at 0 there.
        zeros = sorted(
            {c for t in self.terms if set(term) < set(t) for c in self.numerics(t)}
            - set(term)
        )
        at = tuple((f, self.levels[f][self.reference[f]]) for f in around) + tuple(
            (c, 0) for c in zeros
        )
        out = []
        for cell in product(*choices):
            chosen = dict(zip(term, cell, strict=True))
            if alone and all(chosen[f] == self.reference[f] for f in factors):
                continue
            contrast = self._contrast(term, chosen, compared)
            if alone:
                home: dict[str, int | None] = {f: self.reference[f] for f in factors}
                contrast = contrast - self._contrast(term, home, compared)
            levels: list[Any] = []
            references: list[Any] = []
            for name in term:
                level = chosen[name]
                if level is None:
                    per = self.per.get(name, 1.0)
                    levels.append(None if per == 1 else f"per {per:g}")
                    references.append(None)
                else:
                    levels.append(self.levels[name][level])
                    against = compared[name] or alone
                    references.append(
                        self.levels[name][self.reference[name]] if against else None
                    )
            count = 1 if alone else sum(compared.values())
            out.append(
                Coefficient(term, tuple(levels), tuple(references), at, contrast, count)
            )
        return out

    def _contrast(
        self,
        term: Term,
        chosen: Mapping[str, int | None],
        compared: Mapping[str, bool],
    ) -> Floats:
        """Differences for the columns of ``term``, the rest at the reference."""
        vectors: dict[str, Floats] = {}
        for name in self.factors(term):
            level = chosen[name]
            assert level is not None
            vector = self._unit(name, level)
            if compared[name]:
                vector = vector - self._unit(name, self.reference[name])
            vectors[name] = vector
        steps = {c: self.per.get(c, 1.0) / self.scale[c] for c in self.numerics(term)}
        out = np.zeros(self.width)
        places: list[tuple[Term, slice]] = [((), slice(0, 1)), *self.places.items()]
        for other, place in places:
            if set(self.numerics(other)) != set(steps):
                continue
            size = math.prod(steps.values())
            for name, vector in vectors.items():
                if name not in other:
                    size *= vector.sum()
            parts = [
                vectors[f] if f in vectors else self._unit(f, self.reference[f])
                for f in self.factors(other)
            ]
            out[place] = size * self._outer(parts)
        return out

    def mean(self, at: Mapping[str, int], weights: str = "equal") -> Floats:
        """The adjusted mean of a group: LSMEANS of SAS.

        The other categories weigh the same (``"equal"``) or as in the data
        (``"observed"``, the OM option). Numbers are at their mean, and a product
        of two numbers at the mean of the product, as SAS does.
        """
        one_of(weights, WEIGHTS, "weights")
        out = np.zeros(self.width)
        out[0] = 1.0
        for term, place in self.places.items():
            factors = self.factors(term)
            numerics = self.numerics(term)
            size = 1.0
            if numerics:
                size = float(np.prod([self.values[c] for c in numerics], axis=0).mean())
            free = [f for f in factors if f not in at]
            shape = tuple(len(self.levels[f]) for f in free)
            if not free:
                share = np.ones(())
            elif weights == "equal":
                share = np.full(shape, 1 / math.prod(shape))
            else:
                cell = np.ravel_multi_index(tuple(self.codes[f] for f in free), shape)
                counts = np.bincount(cell, minlength=math.prod(shape))
                share = counts.reshape(shape) / self.n
            block = np.zeros(self.shape(term) or (1,))
            where = tuple(at.get(f, slice(None)) for f in factors) or (0,)
            block[where] = size * share
            out[place] = block.ravel()
        return out

    def rows(self, data: Mapping[str, Any]) -> tuple[Floats, NDArray[np.bool_]]:
        """The matrix for new rows, and which of them are complete."""
        data = by_column(data)
        needed = [c for t in self.terms for c in t]
        for name in needed:
            if name not in data:
                raise InputError(f"The new data need the variable {name!r}.")
        columns = {c: as_list(data[c], c) for c in dict.fromkeys(needed)}
        n = max((len(v) for v in columns.values()), default=1)
        ok = np.ones(n, dtype=bool)
        codes: dict[str, Ints] = {}
        values: dict[str, Floats] = {}
        for name, column in columns.items():
            if len(column) != n:
                raise InputError("The variables of the new data differ in length.")
            gone = np.array([is_missing(v) for v in column], dtype=bool)
            ok &= ~gone
            if name in self.levels:
                codes[name] = np.array(
                    [
                        0
                        if g
                        else find_level(v, self.levels[name], name, "The new data")
                        for v, g in zip(column, gone, strict=True)
                    ],
                    dtype=np.intp,
                )
            else:
                filled = [0.0 if g else v for v, g in zip(column, gone, strict=True)]
                values[name] = np.array(filled, dtype=np.float64) / self.scale[name]
        return self._matrix(codes, values, n), ok

    def overlap_notes(self) -> list[str]:
        """Predictors that cannot be told apart from the others, in words."""
        flat = {c for c, v in self.values.items() if np.ptp(v) == 0}
        flat |= {c for c, v in self.levels.items() if len(v) == 1}
        gone = set(_with_empty_cells(self))
        lost = []
        for term in self.terms:
            if set(term) & flat or any(set(term) <= set(t) for t in gone):
                continue
            if any(self.to_basis(c.contrast) is None for c in self._of_term(term)):
                lost.append("*".join(term))
        if not lost:
            return []
        inside = " or constant within each stratum" if self.groups is not None else ""
        return [
            f"Not estimable: {', '.join(lost)}. These predictors are linear "
            f"combinations of the others{inside}. Leave one out."
        ]

    # ---- type 3 --------------------------------------------------------------

    def contains(self, large: Term, small: Term) -> bool:
        """As SAS: the same numbers, and more categories."""
        return set(self.numerics(large)) == set(self.numerics(small)) and set(
            self.factors(small)
        ) < set(self.factors(large))

    def type3(self, term: Term) -> Floats:
        """The type 3 hypothesis of a term, for the coefficients of ``x``.

        Among all estimable contrasts take those that touch only the term and
        the terms that contain it. Of these, take the ones at a right angle to
        every contrast that touches only the containing terms.
        """
        _, s, vt = self._basis
        own = np.zeros(self.width, dtype=bool)
        own[self.places[term]] = True
        larger = np.zeros(self.width, dtype=bool)
        for other in self.terms:
            if self.contains(other, term):
                larger[self.places[other]] = True
        allowed = null_space(vt[:, ~(own | larger)].T)
        inner = allowed @ null_space((allowed.T @ vt[:, own]).T)
        # ``allowed`` and ``inner`` have right angles, because ``vt`` has.
        inside = allowed.T @ inner
        hypothesis = allowed @ null_space(inside.T)
        rows = self._natural_rows(hypothesis.T, term)
        if self.columns is not None:
            full = rows @ vt
            return np.asarray(full[:, list(self.columns)], dtype=np.float64)
        return self._led(rows / s)

    def _natural_rows(self, rows: Floats, term: Term) -> Floats:
        """The same hypothesis, written as each level minus the reference.

        Only Satterthwaite's degrees of freedom depend on how it is written. As SAS, a
        category without a named reference takes its last level.
        """
        if len(rows) < 2:
            return rows
        full = rows @ self._basis[2]
        factors = self.factors(term)
        base = [self.reference[f] if f in self.named else -1 for f in factors]
        away = self._outer(
            [1.0 - self._unit(f, b) for f, b in zip(factors, base, strict=True)]
        )
        block = full[:, self.places[term]]
        order = np.argsort(away == 0, kind="stable")
        chosen: list[int] = []
        for j in order:
            if np.linalg.matrix_rank(block[:, [*chosen, j]], tol=1e-8) > len(chosen):
                chosen.append(int(j))
            if len(chosen) == len(rows):
                return np.asarray(np.linalg.solve(block[:, chosen], rows))
        return rows

    def from_basis(self, row: Floats) -> Floats:
        """The contrast of the levels, from one for the coefficients of ``x``."""
        _, s, vt = self._basis
        return np.asarray((row[self.lead :] * s) @ vt, dtype=np.float64)

    def everything(self) -> Floats:
        """The hypothesis that no predictor matters."""
        _, s, vt = self._basis
        flat = null_space(vt[:, :1].T) if self.groups is None else np.eye(len(s))
        # Contrasts are the row space without the intercept column.
        return self._led(flat.T / s)


def null_space(a: Floats) -> Floats:
    """The vectors ``v`` with ``a @ v = 0``, as columns with right angles."""
    if a.shape[0] == 0 or a.shape[1] == 0:
        return np.eye(a.shape[1])
    _, s, vt = np.linalg.svd(a)
    rank = int((s > 1e-8).sum())
    return np.asarray(vt[rank:].T, dtype=np.float64)


# ---- reading the columns -----------------------------------------------------


def make_design(
    data: Mapping[str, Any],
    predictors: Iterable[str] | None = None,
    *,
    reference: Mapping[str, Any] | None = None,
    levels: Mapping[str, Sequence[Any]] | None = None,
    per: Mapping[str, float] | None = None,
    complete: NDArray[np.bool_] | None = None,
    categories: Iterable[str] = (),
) -> Design:
    """The design of a model.

    data
        The variables by name.
    predictors
        ``["TRT01A", "AGE", "TRT01A*SEX"]``. Without it, every variable of ``data``.
    reference
        The level that the others are compared with. A number that is named here
        is a category. Without it: the first level.
    levels
        The levels in their order. Without it: sorted, so that the order of the
        rows does not matter.
    per
        ``{"AGE": 10}`` gives the effect of 10 years.
    complete
        Rows that are complete in the outcome. The others are left out.
    categories
        More variables that are categories, for example the visit.
    """
    data = by_column(data)
    names = list(data)
    reference, levels, per = dict(reference or {}), dict(levels or {}), dict(per or {})
    terms = parse_terms(names if predictors is None else predictors, names)
    needed = list(dict.fromkeys(c for t in terms for c in t))
    for word, given in (("reference", reference), ("levels", levels), ("per", per)):
        for name in given:
            if name not in needed:
                raise InputError(
                    f"{word}= names {name!r}, which is not a predictor. "
                    f"{nearest(name, needed, 'The predictors are')}"
                )
    columns = {c: as_list(data[c], c) for c in needed}
    n = len(complete) if complete is not None else len(next(iter(columns.values()), []))
    used = np.ones(n, dtype=bool) if complete is None else complete.copy()
    for name, column in columns.items():
        if len(column) != n:
            raise InputError(f"{name} has {len(column)} values, but there are {n}.")
        used &= ~np.array([is_missing(v) for v in column], dtype=bool)
    if not used.any():
        raise InputError("No row is complete. Look at the missing values.")

    notes: list[str] = []
    codes: dict[str, Ints] = {}
    values: dict[str, Floats] = {}
    scale: dict[str, float] = {}
    found: dict[str, tuple[Any, ...]] = {}
    base: dict[str, int] = {}
    named = {*reference, *levels, *categories}
    for name in needed:
        column = [v for v, u in zip(columns[name], used, strict=True) if u]
        if name in named or not all(_is_number(v) for v in column):
            if name in per:
                raise InputError(f"per= is for numbers, and {name} is a category.")
            order = _levels_of(name, column, data[name], levels.get(name), notes)
            found[name] = order
            place = {_key(v): i for i, v in enumerate(order)}
            codes[name] = np.array([place[_key(v)] for v in column], dtype=np.intp)
            base[name] = 0
            if name in reference:
                if all(str(reference[name]) != str(v) for v in order) and any(
                    str(reference[name]) == str(v)
                    for v in columns[name]
                    if not is_missing(v)
                ):
                    raise InputError(
                        f"reference={{{name!r}: {reference[name]!r}}} has no "
                        "complete row: each has an empty cell in another variable. "
                        "Write another reference, or leave that variable out."
                    )
                base[name] = find_level(reference[name], order, name, "reference=")
            if len(order) == 1:
                notes.append(
                    f"{name} has only one level, {order[0]!r}. No comparison is "
                    "possible."
                )
        else:
            x = np.array([float(v) for v in column])
            if not np.isfinite(x).all():
                raise InputError(f"{name} holds a number that is not finite.")
            x = without_sas_zeros(x)
            size = float(np.abs(x).max()) or 1.0
            scale[name], values[name] = size, x / size
            distinct = len(np.unique(x))
            if distinct == 1:
                notes.append(
                    f"{name} is {x[0]:g} in every row, so its effect is not estimable."
                )
            elif 3 <= distinct <= 5 and name not in per:
                notes.append(
                    f"{name} has only {distinct} distinct values and {AS_NUMBER} "
                    "Name it in reference= to make it a category."
                )
    for name, step in per.items():
        if not _is_number(step) or step == 0 or not math.isfinite(step):
            more = " Write the number without quotes." if isinstance(step, str) else ""
            raise InputError(
                f"per= needs a number such as 10 for {name}, not {step!r}.{more}"
            )
    design = Design(
        terms=terms,
        levels=found,
        reference=base,
        per={k: float(v) for k, v in per.items()},
        codes=codes,
        values=values,
        scale=scale,
        rows_read=n,
        used=used,
        notes=tuple(notes),
        named=frozenset(reference),
    )
    return design.with_(notes=(*notes, *_empty_cells(design)))


def _key(value: Any) -> Any:
    return str(value) if isinstance(value, bool) else value


def _natural(value: Any) -> tuple[Any, ...]:
    """Sort numbers as numbers, also inside words: Week 8 before Week 16."""
    if _is_number(value):
        return (0, float(value), ())
    parts = re.split(r"(\d+)", str(value))
    mixed = tuple((0, int(p), "") if p.isdigit() else (1, 0, p) for p in parts if p)
    return (1, 0.0, mixed)


def _levels_of(
    name: str,
    column: list[Any],
    raw: Any,
    given: Sequence[Any] | None,
    notes: list[str],
) -> tuple[Any, ...]:
    seen = list(dict.fromkeys(_key(v) for v in column))
    first = {_key(v): v for v in reversed(column)}
    if given is None:
        categories = getattr(getattr(raw, "cat", None), "categories", None)
        if categories is not None:
            order = [c for c in as_list(categories, name) if _key(c) in first]
            return tuple(order)
        return tuple(first[k] for k in sorted(seen, key=_natural))
    order, gone = [], []
    for level in given:
        match = [k for k in seen if k == _key(level) or str(k) == str(level)]
        if match:
            order.append(first[match[0]])
        else:
            gone.append(level)
    left = [v for v in seen if all(_key(v) != _key(o) for o in order)]
    if left:
        raise InputError(
            f"levels= does not name {left[0]!r}, which stands in {name}. "
            "Name it, or take these rows out."
        )
    if gone:
        listed = ", ".join(repr(g) for g in gone)
        notes.append(f"{name}: {listed} not present in any complete row.")
    return tuple(order)


def _with_empty_cells(design: Design) -> list[Term]:
    out = []
    for term in design.terms:
        factors = design.factors(term)
        if len(factors) > 1:
            shape = design.shape(term)
            cell = np.ravel_multi_index(tuple(design.codes[f] for f in factors), shape)
            if len(np.unique(cell)) < math.prod(shape):
                out.append(term)
    return out


def _empty_cells(design: Design) -> list[str]:
    """Combinations of an interaction that nobody has, in words."""
    out = []
    for term in design.terms:
        factors = design.factors(term)
        if len(factors) < 2:
            continue
        shape = design.shape(term)
        cell = np.ravel_multi_index(tuple(design.codes[f] for f in factors), shape)
        empty = np.flatnonzero(np.bincount(cell, minlength=math.prod(shape)) == 0)
        if not len(empty):
            continue
        shown = []
        for i in empty[:3]:
            place = np.unravel_index(i, shape)
            pairs = zip(factors, place, strict=True)
            shown.append(" and ".join(f"{f} {design.levels[f][j]!r}" for f, j in pairs))
        more = f", and {len(empty) - 3} more" if len(empty) > 3 else ""
        out.append(
            f"No row has {'; or '.join(shown)}{more}. Effects that depend on this are "
            "not estimable."
        )
    return out
