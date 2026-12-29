"""``ts.model(fit)``: a model that the user fitted with another package.

Its numbers are read, nothing is calculated again but the intervals and what follows
from them. Neither ``statsmodels`` nor ``lifelines`` is imported here: who brings a
model has the package.
"""

from __future__ import annotations

import math
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from importlib import import_module
from typing import Any

import numpy as np

from ._ask import Ask, ask
from ._data import Data, same_value
from ._errors import InputError, nearest, one_of
from ._groups import People, levels_of
from ._model import (
    ESTIMATES,
    FIT,
    KINDS,
    Kind,
    Known,
    about_of,
    records,
    table_of,
    tables_of_fit,
)  # fmt: skip
from ._print import Places, places
from ._words import ci

ALLOWED = ("kind", "reference", "per", "show")
"""Words of the call that still mean something for a fitted model."""


@dataclass(frozen=True)
class Raw:
    """The numbers of the other package, coefficient by coefficient."""

    kind: str
    names: tuple[str, ...]
    values: tuple[float, ...]
    errors: tuple[float, ...]
    df: float | None
    method: str
    n: int
    events: int | None = None
    rows_read: int | None = None
    log_likelihood: float | None = None
    aic: float | None = None
    bic: float | None = None
    converged: bool | None = None
    data: Any = None
    """The table that the model was fitted to, if the model still has it."""
    groups: Mapping[str, Any] = field(default_factory=dict)
    """For a coefficient of a category: which rows are in it."""
    y: Any = None
    size: Any = None
    """How many subjects stand behind each row."""
    quality: Callable[[], dict[str, float | None]] = dict
    """How well it fits: other columns of ``.tables["fit"]``, when asked for."""
    categories: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    """All values of a category, if the model knows them and its table is gone."""


def read_fitted(
    fit: Any,
    said: Mapping[str, Any],
    labels: Mapping[str, str] | None,
    confidence: float | None,
) -> Ask:
    """The question that a finished model answers."""
    from .stat._fit import Fit
    from .stat._input import confidence_level

    own = isinstance(fit, Fit)
    if confidence is None:
        confidence = fit.confidence if own else 0.95
    level = confidence_level(confidence)
    for word, value in said.items():
        if value and word not in ALLOWED and not (own and word == "means"):
            raise InputError(
                f"{word}=: this model is fitted already, so only labels=, per=, "
                "reference=, kind=, show= and confidence= can follow. To fit it here, "
                "give the data first: ts.model(df, kind=...)."
            )
    frame: Any = None
    if own:
        known = _own(fit, said, level)
    else:
        raw = _raw(fit, said["kind"])
        known, frame = _known(raw, said, level, labels), raw.data
    table = Data(_some_frame() if frame is None else frame, labels)
    names = {n: table.label(n) for n in table.names} | dict(labels or {})
    options: dict[str, Any] = {**said, "fitted model": known, "labels said": names}
    for word in ("id", "where", "levels"):
        del options[word]
    return ask("model", table, People(table), confidence=level, **options)


def _some_frame() -> Any:
    """An empty table of a library that is there."""
    try:
        return import_module("pandas").DataFrame({"row": []})
    except ImportError:
        return import_module("polars").DataFrame({"row": []})


# ---- a model of ts.stat


def _own(fit: Any, said: Mapping[str, Any], confidence: float) -> Known:
    if said["per"] or said["reference"]:
        raise InputError(
            "per= and reference= belong into the call of ts.stat that made this model."
        )
    if fit.kind not in KINDS:
        raise InputError(
            f"A model of kind {fit.kind!r} has no predictors to show. "
            "Its numbers are in .estimates."
        )
    if confidence != fit.confidence:
        raise InputError(
            f"confidence=: this model has {fit.confidence * 100:g}% intervals. Write "
            "confidence= in the call of ts.stat that made it."
        )
    means = fit.means or ()
    if said["means"] and not KINDS[fit.kind].has_means:
        raise InputError(
            f"means=: a model of kind {fit.kind!r} has no adjusted means, only "
            f"{KINDS[fit.kind].measure}s. For those of every pair write "
            f"fit.compare_means({said['means']!r})."
        )
    if said["means"]:
        means = fit.adjusted_means(said["means"])
    design = fit._design
    levels = {k: tuple(map(str, v)) for k, v in design.levels.items()}
    rows = fit.ratios or fit.estimates

    def tests(how: str) -> dict[str, tuple[Any, ...]]:
        """Only the tests that the model was made with."""
        kinds = {t.method for t in fit.tests}
        if how != "as fitted" and not all(how in k.casefold() for k in kinds):
            raise InputError(
                f".p_values(): this model has {' and '.join(sorted(kinds))}, not "
                f"{how!r}. Write test={how!r} in the call of ts.stat that made it."
            )
        return {"": fit.tests}

    centres = [r.estimate for r in fit.estimates if r.columns != ("intercept",)]
    return Known(
        fit.kind, about_of(fit.kind, bool(fit.ratios)).measure, fit.confidence,
        design.terms, levels,
        {k: levels[k][i] for k, i in design.reference.items()}, (("", rows),),
        fit.fit.rows_used, fit.fit.events,
        {(r.column, str(r.level)): (r.rows, r.events) for r in fit.levels},
        means, (*fit.notes, f"{fit.method}."), _enough(centres),
        _enough([r.estimate for r in means]), fit,
        tables=tables_of_fit(fit, fit.confidence),
        tests=tests,
    )  # fmt: skip


def _enough(values: Sequence[float]) -> Places:
    """Decimals, when the outcome itself is not there to look at."""
    good = [v for v in values if math.isfinite(v) and v]
    own = places([float(f"{v:.3g}") for v in good] or [0.1])
    return Places(own.centre, own.centre)


# ---- statsmodels and lifelines


def _raw(fit: Any, kind: Any) -> Raw:
    wanted = kind.name if isinstance(kind, Kind) else kind
    if wanted is not None:
        one_of(wanted, KINDS, "kind")
    package = type(fit).__module__.partition(".")[0]
    if package == "lifelines":
        return _lifelines(fit)
    if package == "statsmodels" and hasattr(fit, "params"):
        return _statsmodels(fit, wanted)
    if package == "statsmodels" and hasattr(fit, "fit"):
        raise InputError("The model is not fitted yet. Write .fit() behind it.")
    raise InputError(
        "ts.model(): give a table of pandas or Polars, or a fitted model of "
        f"statsmodels, lifelines or ts.stat, not {type(fit).__name__!r}."
    )


def _get(thing: Any, *names: str) -> Any:
    """The first of these that is there. Some of them only raise an error."""
    for name in names:
        try:
            value = getattr(thing, name)
        except Exception:
            continue
        if value is not None:
            return value
    return None


def _number(value: Any) -> float | None:
    if value is None or np.ndim(value):
        return None
    out = float(value)
    return out if math.isfinite(out) else None


_CLASSES = {
    "Logit": "logistic", "OLS": "linear", "WLS": "linear", "GLS": "linear",
    "PHReg": "cox", "Poisson": "poisson", "NegativeBinomial": "negative binomial",
    "OrderedModel": "ordinal", "MixedLM": "linear",
}  # fmt: skip
_FAMILIES = {
    ("Binomial", "Logit"): "logistic", ("Poisson", "Log"): "poisson",
    ("NegativeBinomial", "Log"): "negative binomial",
    ("Gaussian", "Identity"): "linear",
}  # fmt: skip

_LINKS = {
    "logistic": "Logit", "ordinal": "Logit", "poisson": "Log",
    "negative binomial": "Log", "linear": "Identity",
}  # fmt: skip


def _statsmodels(fit: Any, wanted: str | None) -> Raw:
    model = fit.model
    family = getattr(model, "family", None)
    kind = _CLASSES.get(type(model).__name__)
    if family is not None and hasattr(family, "link"):
        pair = (type(family).__name__, type(family.link).__name__)
        kind = _FAMILIES.get(pair)
        need = _LINKS.get(wanted or "")
        if need and pair[1] != need:
            raise InputError(
                f"kind={wanted!r}: this model has the link {pair[1]}, not {need}, so "
                "its numbers are not those of that kind. Fit it with the other link."
            )
    if type(model).__name__ == "Probit":
        raise InputError(
            "ts.model(): a probit model has no odds ratios. Fit a logistic model, or "
            "show its numbers with ts.from_numbers()."
        )
    kind = wanted or kind
    if kind is None:
        raise InputError(
            f"ts.model() does not know this model, {type(model).__name__}. Say what "
            'its numbers are: kind="logistic" if they are logarithms of odds ratios.'
        )
    values = _get(fit, "fe_params", "params")
    errors = _get(fit, "bse_fe", "bse")
    names = [str(n) for n in getattr(values, "index", model.exog_names)]
    values, errors = np.asarray(values, float), np.asarray(errors, float)
    if values.ndim != 1:
        raise InputError("ts.model() shows models with one outcome, not several.")
    cuts = {str(n) for n in names if re.fullmatch(r"-?[\w. ]+/[\w. ]+", n)}
    keep = [
        i
        for i, n in enumerate(names[: len(values)])
        if n not in ("Intercept", "const", "alpha", "lnalpha") and n not in cuts
    ]
    y = np.asarray(model.endog, float)
    size = _sizes(model, len(y))
    n, events = round(float(size.sum())), None
    if kind in ("logistic", "poisson", "negative binomial") and y.ndim == 1:
        events = round(float((y * size).sum()))
    if kind == "cox":
        events = round(float(np.asarray(model.status).sum()))
    frame = _get(_get(model, "data"), "frame")
    df = _number(_get(fit, "df_resid")) if _get(fit, "use_t") else None
    version = _version("statsmodels")
    return Raw(
        kind, tuple(names[i] for i in keep), tuple(values[keep]), tuple(errors[keep]),
        df, f"{type(model).__name__} of statsmodels{version}", n, events,
        None if frame is None or n != len(y) else len(frame),
        _number(_get(fit, "llf")), _number(_get(fit, "aic")),
        _number(_get(fit, "bic_llf", "bic")),
        _converged(fit), frame,
        _groups(model, names, keep),
        np.asarray(model.status if kind == "cox" else y, float), size,
        lambda: _quality(fit, kind, n),
    )  # fmt: skip


def _quality(fit: Any, kind: str, n: int) -> dict[str, float | None]:
    """R squared and what belongs to it, as ``ts.model(df, ...)`` has them."""
    if kind == "linear" and _get(fit, "rsquared") is not None:
        spread = _number(_get(fit, "mse_resid"))
        return {
            "r_squared": _number(fit.rsquared),
            "adjusted_r_squared": _number(_get(fit, "rsquared_adj")),
            "residual_sd": None if spread is None else math.sqrt(spread),
        }
    if kind == "logistic":
        own, none = _number(_get(fit, "llf")), _number(_get(fit, "llnull"))
        if own is not None and none is not None:
            return {"r_squared": -math.expm1(2 * (none - own) / n)}
    return {}


def _sizes(model: Any, rows: int) -> Any:
    """How many subjects stand behind each row: more than one in grouped data."""
    size = np.ones(rows)
    for name in ("n_trials", "freq_weights"):
        many = _get(model, name)
        if many is not None and np.shape(many) in ((), (rows,)):
            size = size * np.asarray(many, float)
    return size


def _converged(fit: Any) -> Any:
    said = _get(fit, "mle_retvals")
    return (
        said["converged"] if isinstance(said, dict) else _get(said or fit, "converged")
    )


def _groups(model: Any, names: list[str], keep: list[int]) -> dict[str, Any]:
    """The rows of each category: where its column of zeros and ones is one."""
    x = np.asarray(model.exog, float)
    if x.ndim != 2 or x.shape[1] < len(names):
        return {}
    here = {names[i]: x[:, i] for i in keep if i < x.shape[1]}
    return {n: v == 1 for n, v in here.items() if np.isin(v, (0, 1)).all()}


def _version(package: str) -> str:
    from importlib.metadata import PackageNotFoundError, version

    try:
        return f" {version(package)}"
    except PackageNotFoundError:
        return ""


def _lifelines(fit: Any) -> Raw:
    if type(fit).__name__ not in ("CoxPHFitter", "CoxTimeVaryingFitter"):
        raise InputError(
            f"ts.model() reads a CoxPHFitter of lifelines, not {type(fit).__name__!r}."
        )
    if _get(fit, "params_") is None:
        raise InputError("The model is not fitted yet. Write fitter.fit(...) first.")
    happened = np.asarray(_get(fit, "event_observed", "events"), float)
    return Raw(
        "cox", tuple(map(str, fit.params_.index)), tuple(map(float, fit.params_)),
        tuple(map(float, fit.standard_errors_)), None,
        f"Cox model of lifelines{_version('lifelines')}, Efron method for ties",
        len(happened), int(happened.sum()), None,
        _number(_get(fit, "log_likelihood_")), _number(_get(fit, "AIC_partial_")),
        converged=True, categories=_categories(fit),
    )  # fmt: skip


def _categories(fit: Any) -> dict[str, tuple[str, ...]]:
    """The values of each category of ``fit(..., formula="age + sex")``."""
    out = {}
    for one in (_get(_get(fit, "regressors"), "mappings") or {}).values():
        for name, (_, state) in (_get(one, "encoder_state") or {}).items():
            if "categories" in state:
                out[_named(name).column] = tuple(map(str, state["categories"]))
    return out


# ---- what a name of a coefficient means

_LEVEL = re.compile(r"(?P<what>.*)\[(?:T\.)?(?P<level>.*)\]", re.DOTALL)
_CATEGORY = re.compile(r"C\(\s*(?P<name>[^,()]+?)\s*(?:,(?P<how>.*))?\)", re.DOTALL)
_QUOTED = re.compile(r"""(['"])(.*?)\1""")


@dataclass(frozen=True)
class Named:
    """``C(ARM, Treatment('Placebo'))[T.High]``, taken apart."""

    column: str
    level: str | None = None
    reference: str | None = None


def _pieces(name: str) -> list[str]:
    """Split an interaction at its colons, not at those inside brackets."""
    out, depth = [""], 0
    for sign in name:
        depth += (sign in "([") - (sign in ")]")
        if sign == ":" and depth == 0:
            out.append("")
        else:
            out[-1] += sign
    return out


def _named(text: str) -> Named:
    level = None
    if found := _LEVEL.fullmatch(text):
        text, level = found["what"], found["level"]
    if category := _CATEGORY.fullmatch(text):
        quoted = _QUOTED.search(category["how"] or "")
        return Named(category["name"], level, quoted[2] if quoted else None)
    return Named(text, level)


def _known(
    raw: Raw,
    said: Mapping[str, Any],
    confidence: float,
    labels: Mapping[str, str] | None,
) -> Known:
    from .stat._fit import Row, as_ratio, quantile, two_sided

    about = KINDS[raw.kind]
    parsed = [[_named(p) for p in _pieces(name)] for name in raw.names]
    columns = list(dict.fromkeys(one.column for many in parsed for one in many))
    per = dict(said["per"] or {})
    for word, names in (("per", per), ("reference", said["reference"] or {})):
        for name in names:
            if name not in columns:
                raise InputError(
                    f"{word}=: {name!r} is not one of the predictors. "
                    + nearest(name, columns, "They are")
                )
    table = None if raw.data is None else Data(raw.data, labels)
    levels, home = _levels(parsed, table, said["reference"] or {}, raw.categories)
    for name in per:
        if name in levels:
            raise InputError(f"per= is for numbers, and {name} is a category.")
    counts = _counts(parsed, raw, home)
    q = quantile(confidence, raw.df)
    rows, ratios = [], []
    for many, value, error in zip(parsed, raw.values, raw.errors, strict=True):
        size = math.prod(per.get(one.column, 1) for one in many)
        estimate, se = size * value, abs(size) * error
        t = estimate / se if se else math.nan
        row = Row(
            tuple(one.column for one in many), tuple(one.level for one in many),
            tuple(home.get(one.column) for one in many),
            f"log {about.measure}" if raw.kind != "linear" else "difference",
            estimate, se, t, raw.df, two_sided(t, raw.df), estimate - q * se,
            estimate + q * se, "Wald" if raw.df is None else "t",
            at=_at(many, parsed, home),
        )  # fmt: skip
        rows.append(row)
        ratios.append(as_ratio(row, about.measure))
    terms = tuple(dict.fromkeys(row.columns for row in rows))
    shown = tuple(rows if raw.kind == "linear" else ratios)
    made = {
        "estimates": table_of(
            raw.kind, "estimates", "Coefficients, standard errors, p",
            records(rows, confidence), ESTIMATES,
        )
    }  # fmt: skip
    if raw.kind != "linear":
        name = f"{about.measure}s"
        what = f"{name.capitalize()} with {ci(confidence)}"
        made[name] = table_of(raw.kind, name, what, records(ratios, confidence), None)
    line = {
        "kind": raw.kind, "rows_read": raw.rows_read or raw.n, "rows_used": raw.n,
        "subjects": None, "events": raw.events, "log_likelihood": raw.log_likelihood,
        "aic": raw.aic, "bic": raw.bic,
        "converged": None if raw.converged is None else bool(raw.converged),
    }  # fmt: skip
    made["fit"] = table_of(
        raw.kind, "fit", "Rows, AIC, BIC", lambda: [line | raw.quality()], FIT
    )
    notes = [f"{raw.method}, {'Wald' if raw.df is None else 't'} confidence limits."]
    if raw.converged is not None and not raw.converged:
        notes.insert(0, "The model did not converge. Do not use these estimates.")
    return Known(
        raw.kind, about.measure, confidence, terms, levels, home, (("", shown),),
        raw.n, raw.events, counts, notes=tuple(notes),
        places=_enough([r.estimate for r in rows]), tables=made,
    )  # fmt: skip


def _levels(
    parsed: list[list[Named]],
    table: Data | None,
    reference: Mapping[str, Any],
    categories: Mapping[str, tuple[str, ...]],
) -> tuple[dict[str, tuple[str, ...]], dict[str, str]]:
    """The categories: those of the coefficients, and the one that has none."""
    seen: dict[str, list[str]] = {}
    home: dict[str, str] = {}
    for one in (one for many in parsed for one in many):
        if one.level is None:
            continue
        own = seen.setdefault(one.column, [])
        own += [] if one.level in own else [one.level]
        if one.reference is not None:
            home[one.column] = one.reference
    for name, value in reference.items():
        if name not in seen:
            raise InputError(f"reference=: {name} is a number in this model.")
        if str(value) in seen[name]:
            raise InputError(
                f"reference=: {value!r} has a coefficient of its own in this model, so "
                f"{name} was compared with another category. Fit it again."
            )
        home[name] = str(value)
    out = {}
    for name, own in seen.items():
        order = [*categories.get(name, own)]
        if table is not None and name in table.names:
            order = [one.label for one in levels_of(table, name)]
        if order != own:
            rest = [one for one in order if not any(same_value(one, v) for v in own)]
            if len(rest) == 1:
                home.setdefault(name, rest[0])
        if name in home and home[name] not in order:
            order = [home[name], *order]
        out[name] = tuple(o for o in order if o in own or o == home.get(name))
        out[name] = out[name] or tuple(own)
    return out, home


def _counts(
    parsed: list[list[Named]], raw: Raw, home: Mapping[str, str]
) -> dict[tuple[str, str], tuple[int, int | None]]:
    """Rows and events of each category, also of the one without a coefficient."""
    rows: dict[str, dict[str, Any]] = {}
    for many, name in zip(parsed, raw.names, strict=True):
        if len(many) == 1 and many[0].level is not None and name in raw.groups:
            rows.setdefault(many[0].column, {})[many[0].level] = raw.groups[name]
    out: dict[tuple[str, str], tuple[int, int | None]] = {}
    for column, own in rows.items():
        if column in home:
            own[home[column]] = ~np.any([*own.values()], axis=0)
        for level, mask in own.items():
            size = np.ones(len(mask)) if raw.size is None else raw.size
            events = None
            if raw.events is not None:
                events = round(float((raw.y * size)[mask].sum()))
            out[column, level] = round(float(size[mask].sum())), events
    return out


def _at(many: list[Named], parsed: list[list[Named]], home: Mapping[str, str]) -> Any:
    """With an interaction, an effect alone stands where the others are at zero."""
    own = {one.column for one in many}
    others = [
        one
        for more in parsed
        if own < {o.column for o in more}
        for one in more
        if one.column not in own
    ]
    return tuple(
        dict.fromkeys((o.column, "0" if o.level is None else home.get(o.column, "?"))
        for o in others)
    )  # fmt: skip
